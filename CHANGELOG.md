# Changelog

改動規範時提高版本，並寫明改了什麼、依據哪次實測。共享圖譜中的舊節點由舊版規則產出，沒有版本對照就無法判斷該用哪套規則解讀。

## v13 — 2026-12-09

新增查證規範，並依當日出庫端實測修正多處欄位假設。

**新增**
- `references/verification.md`：五個查證對象、存在性證據階梯、空結果四成因、時間語意與核對路徑、同一性與合併判定、雙向追溯、述語不可靠時的查證方式、報告等級四級、跨端對表、能力探測清單。
- `tools/probe_census.py`：唯讀的能力探測與全圖彙整，輸出填充率、述語基數、四元組重複測試。
- `README.md`。

**修正**
- `tools.md`：`list_node_relationships` 只回 text content、無 structuredContent，判別要看 `status`（`ok` / `group_not_found` / `node_not_found`），`isError` 恆為 false。
- `tools.md`：`search_nodes.max_nodes` 由底層封頂 10（實測 9/10/11/20/100 → 9/10/10/10/10）；`entity_types` 是標籤篩選，回 0 筆代表篩選生效而非失效。
- `tools.md`：`get_episodes` 可能只回 7 個欄位、不含時間欄位。
- 新增 `edit_summary` 章節（讀／改／樂觀並行／邊界／失敗）。該工具於當日實測中出現，工具數由 15 變 16。
- `tools.md`：撤回「標準工具沒有改摘要介面」的說法。
- `fact-review.md`：段尾時間改由 MENTIONS 鄰接或 `edit_summary get` 核對；寫明 `valid_at` 與 `reference_time` 語意不同、不可互換；只有 `created_at` 時標未查證。
- `fact-review.md`：查重改為比對 (source UUID, target UUID, relation name, fact text) 四元組，明文「fact 文字相同不構成重複」。
- `fact-review.md`：原地摘要修正優先用 `edit_summary`，避免刪除重建觸發重新抽取。
- `SKILL.md`：加入查證規範入口與首次連線的能力探測要求。

**依據（qlab_memory，2026-12-09，MCP 端抽樣 211–214 條邊）**
- 時間欄位：`reference_time` 全有值、`valid_at` 210/211、`invalid_at` 與 `expired_at` 各 8/211、`valid_at != reference_time` 125–126 條。
- 述語基數：160–162 種述語用於 211–214 條邊，其中 131–133 種只出現一次。
- 重複：四元組完全重複 0 組；2 組共 6 條邊共用同一句描述、各自指向三個不同受詞。
- 實體標籤：抽樣 94–104 個實體全為 `Entity`，無自訂型別；episode 節點為 `Episodic`。
- 後端計數由伺服器端以圖資料庫唯讀查詢核對：32 episodes / 193 entities / 221 fact edges。

## v1–v12 — 2026-12-06 至 2026-12-08（由圖譜紀錄重建，非完整史）

以下條目取自圖譜中的 `DOCUMENTED_VERSION` 與交付事件，僅供對照，細節未逐項核對原文：

- v5：加入 `expired_at` 欄位說明與 `list_node_relationships` 章節。
- v6：加入 `archive_source` 章節。
- v7：對齊 `archive_source` 分頁上限措辭與實際 schema 預設值；將單一 forbidden 狀態拆為 `archive_key_required`、`archive_key_invalid`、`archive_access_denied`。
- v8–v11：經兩次全圖健檢的修訂。
- v12：2026-12-08T00:06:04+08:00 交付。
