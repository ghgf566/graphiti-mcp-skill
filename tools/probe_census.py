#!/usr/bin/env python3
"""Graphiti MCP 能力探測與全圖彙整。

只使用唯讀呼叫，不寫入圖譜。兩段輸出：
  1. 能力探測（verification.md §11）：回傳形狀、status 值、各工具實際欄位、
     search_nodes 上限、entity_types 篩選語意、episode 時間的替代路徑。
  2. 聚合彙整：時間欄位填充率、述語基數、四元組重複測試、實體標籤。

用法:
  python3 probe_census.py <group_id> [--queries file.txt] [--config servers.json]

聚合筆數來自語意搜尋彙整，屬抽樣；查詢組數會一併輸出。述語基數與邊數會隨
查詢集變動，不可當全圖計數，也不可拿某次的數字當固定基準去判定「變多了」。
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


def capability_probes(c, group):
    """§11 要求的能力探測。這些探測決定後續查證該走哪條路，
    缺了它們，聚合數字會建立在未驗證的欄位假設上。"""
    print("\n== 能力探測 ==")

    # 回傳形狀：只有 text 而無 structuredContent 的工具，解析路徑不同
    lr = c.call("list_node_relationships", {"group_id": group, "node_uuid": "0" * 8 + "-0000-0000-0000-000000000000"})
    print("  list_node_relationships: has_structuredContent=%s isError=%s status=%s"
          % (lr["has_sc"], lr["isError"], (lr["json"] or {}).get("status", "?")))
    print("    -> 判別要看 text 內的 status，不能看 isError，也不能讀 structuredContent")

    # 四種定位的 status 差異
    for label, args in (
        ("名稱片段", {"group_id": group, "node_name": "a"}),
        ("不存在名稱", {"group_id": group, "node_name": "probe nonexistent node name"}),
        ("不存在群組", {"group_id": "probe_no_such_group", "node_uuid": "0" * 8 + "-0000-0000-0000-000000000000"}),
    ):
        o = c.call("list_node_relationships", args)
        print("  %-14s -> status=%s" % (label, (o["json"] or {}).get("status", "?")))

    # get_episodes 的欄位清單與「完整清單」語意
    ge = c.call("get_episodes", {"group_ids": [group], "max_episodes": 40})
    eps = (ge["sc"].get("result") or {}).get("episodes") or []
    if eps:
        print("  get_episodes 欄位: %s" % sorted(eps[0].keys()))
        print("  有無時間欄位: %s" % [k for k in ("valid_at", "reference_time", "expired_at") if k in eps[0]] or "無")
        print("  回傳 %d 筆；筆數 < max_episodes 代表已取得該群組完整清單" % len(eps))
        loc = sum(1 for e in eps if e.get("source_description"))
        print("  帶 source_description 的筆數: %d（這是定位清單，不需要先有節點 UUID）" % loc)

    # edit_summary 是否可用、是否回 episode 時間
    es = c.call("edit_summary", {"operation": "get", "group_id": group,
                                 "target_type": "episode",
                                 "target_uuid": eps[0]["uuid"]}) if eps else None
    if es:
        j = es["json"] or {}
        print("  edit_summary get: status=%s 欄位=%s" % (j.get("status"), sorted(j.keys())))
        print("    -> 這是 episode 參考時間的替代讀取路徑；forbidden 也可能是群組不存在")

    # search_nodes 上限與標籤篩選語意
    for n in (5, 10, 11, 20, 100):
        o = c.call("search_nodes", {"query": "a", "group_ids": [group], "max_nodes": n})
        print("  search_nodes max_nodes=%-3d -> %d 筆" % (n, len((o["sc"].get("result") or {}).get("nodes") or [])))
    for label in ("Entity", "ProbeNonexistentType"):
        o = c.call("search_nodes", {"query": "a", "group_ids": [group],
                                    "entity_types": [label], "max_nodes": 10})
        print("  entity_types=%-22s -> %d 筆" % (label, len((o["sc"].get("result") or {}).get("nodes") or [])))
    print("    -> 回 0 筆代表篩選生效；有無自訂型別取決於部署端 ontology 設定")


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
    capability_probes(c, args.group_id)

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

    # 欄位可能為 null：§11 已記錄 valid_at 會缺失，name 與 fact 也沒有保證。
    # 未正規化時下面的 Counter 會整段崩掉，讓人以為腳本壞了而不是圖譜有缺陷。
    for e in E:
        e["name"] = e.get("name") or "<null>"
        e["fact"] = e.get("fact") or ""
        e["source_node_uuid"] = e.get("source_node_uuid") or "<null>"
        e["target_node_uuid"] = e.get("target_node_uuid") or "<null>"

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
        body = e.read()[:200].decode("utf-8", "replace")
        if e.code == 401:
            sys.exit("HTTP 401: %s\n"
                     "先確認設定檔裡的憑證本身有效（直接 POST 同一 URL）。若有效，"
                     "通常是長駐 MCP daemon 快取了舊憑證：掃描 /proc/*/cmdline 找出 "
                     "minis-mcp 的 python 程序並 kill，下次呼叫會重生並讀新設定。"
                     "不要用 pkill -f，它會自我匹配把整個 shell 一起殺掉。" % body)
        sys.exit("HTTP %s: %s" % (e.code, body))
