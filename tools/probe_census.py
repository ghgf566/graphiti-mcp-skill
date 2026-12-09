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
import datetime
import json
import ssl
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
        body = json.dumps(payload).encode()
        for attempt in range(4):
            req = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
            try:
                resp = urllib.request.urlopen(req, timeout=60, context=self.ctx)
                break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                # 長駐連線偶發 SSL EOF；不重試會讓整份彙整作廢。
                if attempt == 3:
                    raise
                print("  retry %d (%s)" % (attempt, type(exc).__name__), file=sys.stderr)
                self.sid = None
                time.sleep(2 ** attempt)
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
    print("  核對時間 (UTC): %s" % datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))

    st = c.call("get_status", {})
    print("  get_status: %s" % json.dumps(st["sc"], ensure_ascii=False)[:160])
    print("    -> 只證明可達與後端類型，不證明群組或物件存在")

    # 正向對照：先拿到一個確實存在的節點，否則下面全部 node_not_found
    # 無法區分「工具壞了」與「探測對象不存在」。
    cand = c.call("search_nodes", {"query": "a", "group_ids": [group], "max_nodes": 5})
    nodes0 = (cand["sc"].get("result") or {}).get("nodes") or []
    real_uuid = nodes0[0]["uuid"] if nodes0 else None
    real_name = nodes0[0]["name"] if nodes0 else None
    if not real_uuid:
        print("  找不到可用節點做正向對照，下面的 status 探測解讀受限")

    # 回傳形狀逐工具記錄：有 outputSchema 的會回 structuredContent，
    # 只有 text 的必須讀 text 內的 status。這是每工具屬性，不是全域規則。
    no_sc = [t["name"] for t in c.tools() if not t.get("outputSchema")]
    print("  無 outputSchema（只有 text content）的工具: %s" % (no_sc or "無"))

    for label, args in (
        ("完整名稱(正向)", {"group_id": group, "node_name": real_name}),
        ("有效 UUID(正向)", {"group_id": group, "node_uuid": real_uuid}),
        ("名稱片段", {"group_id": group, "node_name": "a"}),
        ("不存在名稱", {"group_id": group, "node_name": "probe nonexistent node name"}),
        ("有效 UUID+錯群組", {"group_id": "probe_no_such_group", "node_uuid": real_uuid}),
    ):
        if args.get("node_name") is None and args.get("node_uuid") is None:
            continue
        o = c.call("list_node_relationships", args)
        j = o["json"] or {}
        print("  %-18s -> status=%s has_sc=%s isError=%s%s"
              % (label, j.get("status", "?"), o["has_sc"], o["isError"],
                 "" if "status" in j else "  [無 status，只有 error: %s]" % str(j.get("error"))[:60]))
    print("    -> 判別看 text 內的 status；部分失敗只回 error 沒有 status。"
          "group_not_found 與 node_not_found 的邊界可能隨群組字串而變，別把單發結果當定論")

    # get_episodes 的欄位清單與「完整清單」語意。完整與否要對照兩個 max 值，
    # 不能只看一次回傳筆數。
    counts = {}
    for mx in (40, 200):
        ge = c.call("get_episodes", {"group_ids": [group], "max_episodes": mx})
        counts[mx] = ((ge["sc"].get("result") or {}).get("episodes") or [])
    eps = counts[200] or counts[40]
    print("  get_episodes max 40/200 -> %d / %d 筆%s"
          % (len(counts[40]), len(counts[200]),
             "（兩個 max 相同 ⇒ 已取到該群組完整清單）" if len(counts[40]) == len(counts[200])
             else "（兩個 max 不同 ⇒ 40 已被截斷）"))
    if eps:
        print("  get_episodes 欄位: %s" % sorted(eps[0].keys()))
        print("  有無時間欄位: %s" % ([k for k in ("valid_at", "reference_time", "expired_at") if k in eps[0]] or "無"))
        loc = sum(1 for e in eps if e.get("source_description"))
        print("  帶 source_description 的筆數: %d（這是定位清單，不需要先有節點 UUID）" % loc)
    else:
        print("  get_episodes 回 0 筆：可能是空群組，也可能是群組不存在——兩者都回空且無錯誤")

    # edit_summary 是否可用、是否回 episode 時間
    es = c.call("edit_summary", {"operation": "get", "group_id": group,
                                 "target_type": "episode",
                                 "target_uuid": eps[0]["uuid"]}) if eps else None
    if es:
        j = es["json"] or {}
        print("  edit_summary get: status=%s 欄位=%s" % (j.get("status"), sorted(j.keys())))
        print("    -> 這是 episode 參考時間的替代讀取路徑；forbidden 也可能是群組不存在")

    # search_nodes 上限與標籤篩選語意。上限結論需要正向對照：群組內確實
    # 有超過上限的節點，否則「封頂」與「資料本來就少」無法區分。
    got = []
    for n in (5, 10, 11, 20, 100):
        o = c.call("search_nodes", {"query": "a", "group_ids": [group], "max_nodes": n})
        got.append((n, len((o["sc"].get("result") or {}).get("nodes") or [])))
    print("  search_nodes max_nodes: %s" % ", ".join("%d->%d" % t for t in got))
    for label in ("Entity", "entity", "ProbeNonexistentType", "Entity+ProbeNonexistentType"):
        et = ["Entity", "ProbeNonexistentType"] if label == "Entity+ProbeNonexistentType" else [label]
        o = c.call("search_nodes", {"query": "a", "group_ids": [group],
                                    "entity_types": et, "max_nodes": 10})
        print("  entity_types=%-26s -> %d 筆" % (et, len((o["sc"].get("result") or {}).get("nodes") or [])))
    print("    -> 標籤比對大小寫敏感；清單混入不存在的型別會回 0，不代表篩選失效。"
          "有無自訂型別取決於部署端 ontology 設定")

    # get_entity_edge：邊層欄位與 episodes 回鏈。注意各工具的邊形狀不一定相同。
    sf = c.call("search_memory_facts", {"query": "a", "group_ids": [group], "max_facts": 5})
    facts = (sf["sc"].get("result") or {}).get("facts") or []
    if facts:
        ee = c.call("get_entity_edge", {"group_id": group, "uuid": facts[0]["uuid"]})
        j = ee["sc"].get("result") or ee["sc"]
        print("  get_entity_edge 欄位: %s" % sorted(j.keys()))
        print("    -> 與 search_memory_facts 的欄位不一定相同；get_episode_entities 的邊通常缺少"
              " reference_time、expired_at、episodes，別假設同一形狀")

    # max_facts 是否封頂，以及是否已達全圖邊計數
    sat = {}
    for mf in (100, 500, 1000):
        o = c.call("search_memory_facts", {"query": "a", "group_ids": [group], "max_facts": mf})
        sat[mf] = len((o["sc"].get("result") or {}).get("facts") or [])
    print("  search_memory_facts max_facts: %s" % ", ".join("%d->%d" % t for sat_i, t in enumerate(sat.items())))
    if sat[500] == sat[1000] and sat[500] < 500:
        print("    -> 未見截斷，%d 筆應為該群組邊總數（仍需與後端計數對表）" % sat[500])
    else:
        print("    -> 有截斷，聚合數字是樣本而非全圖")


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
    ap.add_argument("--max-facts", type=int, default=1000,
                    help="單次查詢上限；過小會截斷聚合結果（實測本部署不封頂 10）")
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
    per_query = []
    for q in queries:
        f = c.call("search_memory_facts", {"query": q, "group_ids": [args.group_id],
                                           "max_facts": args.max_facts})
        got = (f["sc"].get("result") or {}).get("facts") or []
        per_query.append(got)
        for e in got:
            edges[e["uuid"]] = e
        n = c.call("search_nodes", {"query": q, "group_ids": [args.group_id], "max_nodes": 10})
        for x in (n["sc"].get("result") or {}).get("nodes") or []:
            nodes[x["uuid"]] = x

    E = list(edges.values())
    print("\n查詢組數: %d | max_facts=%d" % (len(queries), args.max_facts))
    truncated = any(len(q) >= args.max_facts for q in per_query)
    print("edges: %d | nodes: %d  %s" % (
        len(E), len(nodes),
        "（單筆查詢已達 max_facts，結果被截斷，屬樣本）" if truncated
        else "（各查詢回傳皆未達 max_facts；若不同查詢詞回傳同一組 UUID，此數即全圖計數）"))

    print("\n-- 時間欄位填充率 --")
    for k in ("valid_at", "invalid_at", "expired_at", "reference_time", "created_at"):
        print("  %-14s non-null %3d/%d" % (k, sum(1 for e in E if e.get(k)), len(E)))
    print("  valid_at != reference_time : %d" % sum(1 for e in E if e.get("valid_at") != e.get("reference_time")))
    noep = [e for e in E if not e.get("episodes")]
    print("  edges with empty episodes  : %d/%d (%.1f%%)" % (
        len(noep), len(E), 100.0 * len(noep) / len(E) if E else 0))
    if noep:
        # add_triplet 手寫的邊沒有來源連結：edge→episode 與 node→episode 兩向直接斷裂。
        # 這些事實只能靠 fact 文字自帶定位，否則無法追溯。
        nc = collections.Counter(e["name"] for e in noep)
        print("    無來源的述語:", dict(nc.most_common()))
        print("    這些邊由 add_triplet 建立，無 MENTIONS、episodes 為空；"
              "fact 文字未含定位者視為無法追溯")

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
