#!/usr/bin/env python3
"""Graphiti MCP 能力探測與全圖彙整。

只使用唯讀呼叫，不寫入圖譜。兩段輸出：
  1. 能力探測（verification.md §11）：回傳形狀、status 值、各工具實際欄位、
     search_nodes 上限、entity_types 篩選語意、episode 時間的替代路徑。
  2. 聚合彙整：時間欄位填充率、述語基數、四元組重複測試、實體標籤。

用法:
  python3 probe_census.py <group_id> [--queries file.txt] [--config servers.json]

聚合筆數是指定查詢集的 UUID 聯集。全圖覆蓋須與同範圍的後端清單對表。
"""
import argparse
import collections
import datetime
import json
import ssl
from pathlib import Path
from urllib.parse import urlsplit
import sys
import time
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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("MCP URL 回傳重新導向；請核對設定中的最終 URL")


class ToolError(ValueError):
    """工具已收到要求並回報失敗。"""


class McpClient:
    def __init__(self, url, auth, insecure=False):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError("MCP URL 需要 http 或 https")
        if auth and parts.scheme == "http" and parts.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("攜帶憑證的遠端連線需要 HTTPS")
        self.url, self.auth, self.sid = url, auth, None
        self.protocol = None
        self.next_id = 0
        ctx = ssl.create_default_context()
        if insecure:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ctx))

    def request(self, method, params, notify=False):
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            self.next_id += 1
            payload["id"] = self.next_id
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.auth:
            headers["Authorization"] = self.auth
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
        if self.protocol:
            headers["MCP-Protocol-Version"] = self.protocol
        for attempt in range(4):
            req = urllib.request.Request(self.url, data=json.dumps(payload).encode(), headers=headers)
            try:
                with self.opener.open(req, timeout=60) as response:
                    self.sid = response.headers.get("mcp-session-id", self.sid)
                    if notify:
                        return
                    if response.headers.get_content_type() == "text/event-stream":
                        reply = self.sse_reply(response, payload["id"])
                    else:
                        reply = json.load(response)
                break
            except urllib.error.HTTPError:
                raise
            except (urllib.error.URLError, TimeoutError, OSError):
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        if reply.get("id") != payload["id"] or "error" in reply or "result" not in reply:
            raise ValueError(f"{method} 的 JSON-RPC 回應失敗或識別碼不符")
        return reply["result"]

    @staticmethod
    def sse_reply(response, request_id):
        data = []
        for raw in response:
            line = raw.decode("utf-8").rstrip("\r\n")
            if line.startswith("data:"):
                data.append(line[5:].lstrip(" "))
            elif not line and data:
                event = json.loads("\n".join(data))
                if isinstance(event, dict) and event.get("id") == request_id:
                    return event
                data.clear()
        raise ValueError("SSE 結束前未收到對應的 JSON-RPC 回應")

    def connect(self):
        result = self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                            "clientInfo": {"name": "probe_census", "version": "2"}})
        self.protocol = result["protocolVersion"]
        self.request("notifications/initialized", {}, notify=True)

    def tools(self):
        result = self.request("tools/list", {})
        tools = list(result["tools"])
        seen = set()
        while cursor := result.get("nextCursor"):
            if cursor in seen:
                raise ValueError("tools/list 回傳重複游標")
            seen.add(cursor)
            result = self.request("tools/list", {"cursor": cursor})
            tools.extend(result["tools"])
        return tools

    def call(self, tool, args):
        result = self.request("tools/call", {"name": tool, "arguments": args})
        if result.get("isError"):
            raise ToolError(f"{tool} 回報工具錯誤")
        value = result.get("structuredContent")
        if value is None:
            parts = [c["text"] for c in result.get("content", []) if c.get("type") == "text"]
            value = json.loads("".join(parts))
        if not isinstance(value, dict):
            raise ValueError(f"{tool} 回傳的資料格式未支援")
        value = value.get("result", value)
        if not isinstance(value, dict):
            raise ValueError(f"{tool} 結果格式未支援")
        if "error" in value and "status" not in value:
            raise ToolError(f"{tool} 回傳 error")
        return value

    def rows(self, tool, args, field):
        value = self.call(tool, args).get(field)
        if not isinstance(value, list) or any(not isinstance(r, dict) or not r.get("uuid") for r in value):
            raise ValueError(f"{tool} 缺少有效的 {field} 清單或 UUID")
        return value


def capability_probes(c, group, tools):
    print("核對時間 (UTC):", datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    print("未宣告 outputSchema:", [t["name"] for t in tools if not t.get("outputSchema")])
    names = {t["name"] for t in tools}
    if "get_status" in names:
        print("get_status:", c.call("get_status", {}).get("status"))
    scope = {"group_ids": [group]}
    nodes = c.rows("search_nodes", {**scope, "query": "a", "max_nodes": 5}, "nodes")
    if nodes and "list_node_relationships" in names:
        node = nodes[0]
        for field, value in [("node_uuid", node["uuid"]), ("node_name", node["name"]),
                             ("node_name", node["name"][:1]), ("node_name", "probe nonexistent node name")]:
            result = c.call("list_node_relationships", {"group_id": group, field: value, "limit": 1})
            print("list_node_relationships", field, "status:", result.get("status", "未提供"))
    if "get_episodes" in names:
        for limit in (3, 5):
            episodes = c.rows("get_episodes", {**scope, "max_episodes": limit}, "episodes")
            print("get_episodes 上限／回傳:", limit, len(episodes))
        if episodes:
            print("episode 欄位:", sorted(episodes[0]))
            if "edit_summary" in names:
                result = c.call("edit_summary", {"operation": "get", "group_id": group,
                                "target_type": "episode", "target_uuid": episodes[0]["uuid"]})
                print("edit_summary:", result.get("status"), sorted(result))
    for limit in (5, 10, 11, 20, 100):
        rows = c.rows("search_nodes", {**scope, "query": "a", "max_nodes": limit}, "nodes")
        print("search_nodes 上限／回傳:", limit, len(rows))
    for labels in (["Entity"], ["entity"], ["ProbeNonexistentType"], ["Entity", "ProbeNonexistentType"]):
        try:
            rows = c.rows("search_nodes", {**scope, "query": "a", "max_nodes": 10, "entity_types": labels}, "nodes")
        except ToolError as exc:
            print("entity_types:", labels, str(exc))
        else:
            print("entity_types:", labels, len(rows))
    for limit in (100, 500, 1000):
        facts = c.rows("search_memory_facts", {**scope, "query": "a", "max_facts": limit}, "facts")
        print("search_memory_facts 上限／回傳:", limit, len(facts))
    if facts and "get_entity_edge" in names:
        edge = c.call("get_entity_edge", {"group_id": group, "uuid": facts[0]["uuid"]})
        print("get_entity_edge 欄位:", sorted(edge))


def load_config(path, server):
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    entry = cfg.get("mcpServers", cfg)[server]
    return entry["url"], (entry.get("headers") or {}).get("Authorization", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("group_id")
    ap.add_argument("--server", default="graphiti")
    ap.add_argument("--config", default="/var/minis/mcp-servers/servers.json")
    ap.add_argument("--queries", help="file with one query per line")
    ap.add_argument("--max-facts", type=int, default=1000,
                    help="單次查詢上限；過小會截斷聚合結果（實測本部署不封頂 10）")
    ap.add_argument("--insecure", action="store_true", help="略過 TLS 憑證驗證，僅用於可信測試環境")
    args = ap.parse_args()
    if args.max_facts < 1:
        ap.error("--max-facts 必須大於零")

    url, auth = load_config(args.config, args.server)
    c = McpClient(url, auth, args.insecure)
    c.connect()

    tools = c.tools()
    names = sorted(t["name"] for t in tools)
    print("tools (%d): %s" % (len(names), ", ".join(names)))
    capability_probes(c, args.group_id, tools)

    queries = Path(args.queries).read_text(encoding="utf-8-sig").splitlines() if args.queries \
        else [q for q in DEFAULT_QUERIES.splitlines() if q.strip()]

    queries = [q.strip() for q in queries if q.strip()]
    if not queries:
        ap.error("查詢清單是空的")
    edges, nodes = {}, {}
    query_sets = []
    hit_limit = False
    for query in queries:
        args_query = {"query": query, "group_ids": [args.group_id]}
        facts = c.rows("search_memory_facts", {**args_query, "max_facts": args.max_facts}, "facts")
        query_sets.append({row["uuid"] for row in facts})
        hit_limit |= len(facts) >= args.max_facts
        edges.update((row["uuid"], row) for row in facts)
        for row in c.rows("search_nodes", {**args_query, "max_nodes": 10}, "nodes"):
            nodes[row["uuid"]] = row

    E = list(edges.values())
    print("查詢組數:", len(queries), "樣本 facts:", len(E), "nodes:", len(nodes))
    print("至少一組觸及 max_facts:", hit_limit)
    if len(query_sets) > 1:
        print("各次事實 UUID 集合相同:", all(ids == query_sets[0] for ids in query_sets[1:]))
    print("全圖覆蓋須與同群組後端清單對表。")
    print("\n-- 時間欄位填充率 --")
    for k in ("valid_at", "invalid_at", "expired_at", "reference_time", "created_at"):
        print(k, "有值／有回傳欄位／樣本:", sum(e.get(k) is not None for e in E),
              sum(k in e for e in E), len(E))
    times = [e for e in E if e.get("valid_at") and e.get("reference_time")]
    print("有效時間與來源時間字串不同／兩欄皆有值:", sum(e["valid_at"] != e["reference_time"] for e in times), len(times))
    known = [e for e in E if isinstance(e.get("episodes"), list)]
    empty = [e for e in known if not e["episodes"]]
    print("episodes 空陣列／可判讀／樣本:", len(empty), len(known), len(E))
    print("空陣列述語分布:", dict(collections.Counter(e.get("name") for e in empty)))
    print("\n-- 述語基數 --")
    cnt = collections.Counter(e["name"] for e in E if e.get("name"))
    print("  distinct relation names: %d over %d edges | used once: %d"
          % (len(cnt), len(E), sum(1 for v in cnt.values() if v == 1)))
    print("  top:", cnt.most_common(8))

    print("\n-- 重複測試 --")
    complete = [e for e in E if all(isinstance(e.get(k), str) and e[k].strip()
                                   for k in ("source_node_uuid", "target_node_uuid", "name", "fact"))]
    print("可比對四元組／樣本:", len(complete), len(E))
    q4 = collections.Counter((e["source_node_uuid"], e["target_node_uuid"], e["name"],
                              e["fact"]) for e in complete)
    print("  exact dup (src,tgt,name,text): %d" % sum(1 for v in q4.values() if v > 1))
    txt = collections.Counter(e["fact"] for e in complete)
    shared = [k for k, v in txt.items() if v > 1]
    print("  fact texts shared by >1 edge : %d (edges involved: %d)"
          % (len(shared), sum(txt[k] for k in shared)))
    for k in shared:
        grp = [e for e in complete if e["fact"] == k]
        print("    x%d  distinct targets=%d distinct relation names=%d"
              % (len(grp), len({e["target_node_uuid"] for e in grp}),
                 len({e["name"] for e in grp})))
    print("  self loops (src==tgt)        : %d" % sum(1 for e in E if e.get("source_node_uuid") and e["source_node_uuid"] == e.get("target_node_uuid")))

    print("\n-- 實體標籤 --")
    labels = collections.Counter(tuple(x.get("labels") or []) for x in nodes.values())
    print("  ", dict(labels))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}。請核對端點、授權與 HTTP 狀態。")
    except (ValueError, OSError) as e:
        sys.exit(f"探測未完成：{e}")
