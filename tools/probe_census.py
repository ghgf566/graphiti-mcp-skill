#!/usr/bin/env python3
"""Graphiti MCP 能力探測與全圖彙整。

只使用唯讀呼叫，不寫入圖譜。輸出供與後端唯讀查詢交叉核對的計數、
欄位填充率、述語基數與四元組重複測試。

用法:
  python3 probe_census.py <group_id> [--queries file.txt] [--config servers.json]

筆數來自語意搜尋彙整，屬抽樣；覆蓋率要一併回報，不可當全圖計數。
"""
import argparse
import collections
import json
import ssl
import sys
import urllib.error
import urllib.request

DEFAULT_QUERIES = """skill version specification delivery review
archive source locator authorization key forbidden
gateway health check outage restart deploy
segment conversation archive turns
graph database backend query
entity edge relationship mentions
time valid_at invalid_at expired_at reference
duplicate cleanup delete graph
tool schema tools/list max_nodes limit
server connection status
token api key authorization bearer
host port tls
installation path agent host
memory knowledge graph ontology type
episode provenance source_description
error timeout queued ingest batch
compression sha256 integrity
conversation segment split threshold
chat history turn id
"""


class McpClient:
    def __init__(self, url, auth, insecure=True):
        self.url, self.auth, self.sid = url, auth, None
        self.ctx = ssl.create_default_context()
        if insecure:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE

    def _post(self, payload, expect=True):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": self.auth,
        }
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode(),
                                     headers=headers, method="POST")
        resp = urllib.request.urlopen(req, timeout=60, context=self.ctx)
        sid = resp.headers.get("mcp-session-id")
        if sid:
            self.sid = sid
        raw = resp.read().decode("utf-8", "replace")
        if not expect:
            return None
        for line in raw.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        return json.loads(raw) if raw.strip() else None

    def connect(self):
        self._post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "probe_census", "version": "1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                   expect=False)

    def tools(self):
        return self._post({"jsonrpc": "2.0", "id": 2, "method": "tools/list",
                           "params": {}})["result"]["tools"]

    def call(self, tool, args):
        r = self._post({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                        "params": {"name": tool, "arguments": args}}).get("result", {})
        sc = r.get("structuredContent") or {}
        text = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        parsed = None
        try:
            parsed = json.loads(text)
        except (ValueError, TypeError):
            pass
        return {"isError": r.get("isError"), "has_sc": bool(sc), "sc": sc, "json": parsed}


def load_config(path, server):
    cfg = json.load(open(path))
    entry = cfg.get("mcpServers", cfg)[server]
    return entry["url"], (entry.get("headers") or {}).get("Authorization", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("group_id")
    ap.add_argument("--server", default="graphiti")
    ap.add_argument("--config", default="/var/minis/mcp-servers/servers.json")
    ap.add_argument("--queries", help="file with one query per line")
    ap.add_argument("--max-facts", type=int, default=100)
    args = ap.parse_args()

    url, auth = load_config(args.config, args.server)
    c = McpClient(url, auth)
    c.connect()

    names = sorted(t["name"] for t in c.tools())
    print("tools (%d): %s" % (len(names), ", ".join(names)))

    queries = open(args.queries).read().splitlines() if args.queries \
        else [q for q in DEFAULT_QUERIES.splitlines() if q.strip()]

    edges, nodes = {}, {}
    for q in queries:
        f = c.call("search_memory_facts", {"query": q, "group_ids": [args.group_id],
                                           "max_facts": args.max_facts})
        for e in (f["sc"].get("result") or {}).get("facts") or []:
            edges[e["uuid"]] = e
        n = c.call("search_nodes", {"query": q, "group_ids": [args.group_id], "max_nodes": 10})
        for x in (n["sc"].get("result") or {}).get("nodes") or []:
            nodes[x["uuid"]] = x

    E = list(edges.values())
    print("\nsampled edges: %d | sampled nodes: %d  (語意搜尋彙整，非全圖計數)" % (len(E), len(nodes)))

    print("\n-- 時間欄位填充率 --")
    for k in ("valid_at", "invalid_at", "expired_at", "reference_time", "created_at"):
        print("  %-14s non-null %3d/%d" % (k, sum(1 for e in E if e.get(k)), len(E)))
    print("  valid_at != reference_time : %d" % sum(1 for e in E if e.get("valid_at") != e.get("reference_time")))
    print("  edges with empty episodes  : %d" % sum(1 for e in E if not e.get("episodes")))

    print("\n-- 述語基數 --")
    cnt = collections.Counter(e["name"] for e in E)
    print("  distinct relation names: %d over %d edges | used once: %d"
          % (len(cnt), len(E), sum(1 for v in cnt.values() if v == 1)))
    print("  top:", cnt.most_common(8))

    print("\n-- 重複測試 --")
    q4 = collections.Counter((e["source_node_uuid"], e["target_node_uuid"], e["name"],
                              e["fact"].strip()) for e in E)
    print("  exact dup (src,tgt,name,text): %d" % sum(1 for v in q4.values() if v > 1))
    txt = collections.Counter(e["fact"].strip() for e in E)
    shared = [k for k, v in txt.items() if v > 1]
    print("  fact texts shared by >1 edge : %d (edges involved: %d)"
          % (len(shared), sum(txt[k] for k in shared)))
    for k in shared:
        grp = [e for e in E if e["fact"].strip() == k]
        print("    x%d  distinct targets=%d distinct relation names=%d | %s"
              % (len(grp), len({e["target_node_uuid"] for e in grp}),
                 len({e["name"] for e in grp}), k[:70]))
    print("  self loops (src==tgt)        : %d" % sum(1 for e in E if e["source_node_uuid"] == e["target_node_uuid"]))

    print("\n-- 實體標籤 --")
    labels = collections.Counter(tuple(x.get("labels") or []) for x in nodes.values())
    print("  ", dict(labels))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        sys.exit("HTTP %s: %s" % (e.code, e.read()[:200].decode("utf-8", "replace")))
