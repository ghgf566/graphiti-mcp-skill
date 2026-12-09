# Changelog

改動規範時提高版本，並寫明改了什麼、依據哪次實測。共享圖譜中的舊節點由舊版規則產出，沒有版本對照就無法判斷該用哪套規則解讀。

## v15 — 2026-12-09

**新增**
- `fact-review.md`：本機現況與知識庫不一致時的判定規則。知識庫是帶時間的紀錄而非現況權威；比對兩者的時間，本機較新以本機為準並補入庫，知識庫較新以知識庫為準。兩邊時間上都成立但內容不同時按**分支**處理：兩支都入庫、各帶時間與來源、命名成可辨識的兩版，不預設合併也不覆蓋其中一支；後續合併或捨棄要記錄保留部分、原因與時間，捨棄用帶時間的新事實標記取代而非永久刪除。
- `SKILL.md`：更正步驟加入上述判定與分支處理。

## v14 — 2026-12-09

由一次**冷啟動技能測試**驅動：一個沒有背景知識的子 agent 只照 v13 執行查證，避開了先前觀測到的三類誤判（把空結果當查無、把文字相同當邊重複、把工具沒回欄位講成圖譜沒資料），但回報 12 項技能缺陷。逐條複核後 12 項全部成立，本版全數修正。

**修正**
- `verification.md` §11 原寫「`probe_census.py` 會彙整後九項」，但該腳本當時只呼叫 `tools/list`、`search_memory_facts`、`search_nodes`，`max_nodes` 寫死 10，永遠探不出上限。**改為在腳本內實作能力探測**：回傳形狀、四種 `status`、各工具欄位清單、`max_nodes` 上限、`entity_types` 語意、episode 時間替代路徑。文件與程式現一致。
- `verification.md` §2：宣稱「查無」前必須先確認該主題的涵蓋截止點；晚於截止點只能寫「未記錄／待補入庫」，不能寫「不存在」。
- `verification.md` §6：追溯由三向改為**四向**，新增「定位→原文」：`archive_source get` 讀到 `next_offset=null`、重算 UTF-8 SHA-256 與回傳雜湊比對。§8 的「已驗證」等級隨之要求這一向，讀不回原文一律降為部分驗證。
- `verification.md` §7、§12：兩處引用的實測數字原本互相矛盾（204/159 與 214/162）且未附採樣方式。改附查詢組數、日期與漂移說明。
- `verification.md` §4：補第三條路徑——`get_episodes` 雖不回時間，但回 `source_description`，是不需要節點 UUID 的定位清單。
- `verification.md` §11：合併重複的 `tools/list` 探測列。
- `tools.md`：`archive_source` 補 `source_id` 與 locator 的關係（`sha256-<64 hex>`；`｜` 之後的段標不屬於 ID）。
- `tools.md`：`list_node_relationships` 的 `ambiguous` 分支標為**schema 宣稱、未經實測**，避免把推定寫成觀察。
- `tools.md`：`get_episodes` 補「回傳筆數小於 `max_episodes` 即為完整清單」的計數語意。
- `SKILL.md`：安裝體必須有一條指向規範節點的邊；寫入有版本的物件時記錄規則版本與檔案雜湊。
- `SKILL.md`：客戶端指定 UUID 改為離線重播的冪等鍵用法，並禁止重用既有 UUID。
- `CHANGELOG.md`：v1–v12 標題高估覆蓋範圍，改為 v5–v12，並註明 v1–v3 僅見於 S-B、v4 無紀錄。

**測試方法與侷限**：冷啟動 agent 的報告中有一條引用不可重現——它宣稱圖譜某處出現 `delivered skill v13`，但回讀其指名的封存檔（5,260 字元／7,903 位元組）與全部 32 筆 episode 的 name＋content，找不到 `v13` 字樣。該錯誤恰好印證 §6 第四向的必要性。第二個測試 agent（探測與腳本批評）逾時未交卷，其唯一可用的中間結果為：全部 32 筆 episode 的兩條時間路徑皆可讀且一致。

**補充（同日）**
- `tools.md`：章節名改為「部署擴充工具」，註明原生為 13 個工具、本部署另提供 `list_node_relationships`、`archive_source`、`edit_summary`，後兩者的 put／update 是寫入而非唯讀（原標題的「唯讀」有誤）。回報工具數時區分原生與擴充。
- `tools.md`／`SKILL.md`：部署缺少擴充時回報缺哪項能力，不用原生工具硬做替代。
- 更正一筆先前誤判：`Graphiti MCP 服務` 摘要的「13 tools」對原生工具是正確的，本小姐與測試 agent 都誤判成過時污染；真正問題是摘要未區分原生與擴充，屬建模歧義。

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

## v5–v12 — 2026-12-06 至 2026-12-08（由圖譜 `DOCUMENTED_VERSION` 重建）

覆蓋範圍：圖中 `DOCUMENTED_VERSION` 共 8 條，全部指向 v5–v12。**v1–v3 的痕跡只在封存轉錄 S-B**（描述 v2、v3 同步到 user scope），**v4 無任何紀錄**。以下條目僅供對照，細節未逐項核對原文：

- v5：加入 `expired_at` 欄位說明與 `list_node_relationships` 章節。
- v6：加入 `archive_source` 章節。
- v7：對齊 `archive_source` 分頁上限措辭與實際 schema 預設值；將單一 forbidden 狀態拆為 `archive_key_required`、`archive_key_invalid`、`archive_access_denied`。
- v8–v11：經兩次全圖健檢的修訂。
- v12：2026-12-08T00:06:04+08:00 交付。
