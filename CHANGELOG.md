# Changelog

改動規範時提高版本，並寫明改了什麼、依據哪次實測。共享圖譜中的舊節點由舊版規則產出，沒有版本對照就無法判斷該用哪套規則解讀。

## v23 — 2026-12-09

- 更正 v18 對測試群組的判讀。早期搜尋為空，後端其後確認同一筆 episode 已入庫。圖譜佇列及原文封存權限分開查證。
- 依後端修復經驗補上端點、雙向來源引用與向量驗證。更正跨主機並存、日期範圍與離線補送的判斷。
- 修正探測腳本的錯誤回應、缺欄、集合覆蓋及缺失端點統計；預設驗證 TLS，探測限於指定群組。

## v17 — 2026-12-09

由第二輪冷啟動測試（探測與腳本批評）驅動。該 agent 逐項對照 §11 與腳本原始碼，並獨立重現了 32 episodes／193 entities／221 edges 三項全圖計數，與後端圖資料庫查詢完全一致。以下更正經本小姐獨立重現。

**更正（重要）**
- `verification.md` §7／§12：原寫「述語基數與邊數會隨查詢集變動（20 組 211／160、30 組 221／167）」是**錯的歸因**。實測 `search_memory_facts.max_facts` 在此部署不封頂（500 與 1000 都回 221），五個不同查詢詞回傳的 UUID 集合**完全相同**、都是 167 種述語。兩組數字的差異來自 `max_facts=100` 截斷，不是查詢集差異。改為：計數差異要先排除參數截斷，再歸因給圖譜變動。
- `verification.md` §11：原寫「`probe_census.py` 涵蓋上表全部項目」不實——該腳本當時未呼叫 `get_status` 與 `get_entity_edge`，`status` 探測缺正向對照，`edit_summary` 只測一筆。已補齊，並明列它**不做**的項目（第四向原文核對、全 episode 掃描、status 重複執行）。
- `tools.md`：`entity_types` 大小寫敏感（`Entity` 有命中、`entity` 回 0），清單混入不存在型別會回 0 而非部分命中；`list_node_relationships` 的 `limit` 超出 1–100 時回 `{"error": …}`、無 `status`、`isError` 仍 false，只讀 `relationships` 的客戶端會誤判「無關係」；`get_episode_entities` 的邊缺少 `reference_time`、`expired_at`、`episodes`、`attributes`，與 `get_entity_edge` 形狀不同。

**腳本修正（`tools/probe_census.py`）**
- 補 `get_status`、`get_entity_edge` 探測；`status` 探測加入正向對照（先由 `search_nodes` 取真實名稱與 UUID），否則全部 `node_not_found` 無法區分工具故障與對象不存在。
- 加入截斷與飽和偵測：回傳筆數等於 `max_facts` 即標明被截斷；`--max-facts` 預設由 100 改為 1000。
- `get_episodes` 以兩個 `max` 值對照才宣稱完整清單；回 0 筆時提示「空群組與群組不存在都回空且無錯誤」。
- 輸出核對時間（UTC）與查詢組數；`entity_types` 探測加入大小寫與混合清單變體。
- 網路呼叫加入退避重試（實測發生過 SSL EOF，未重試會讓整份彙整作廢）；聚合欄位改用 `.get()` 防 null。
- 修正 `get_entity_edge` 參數名（應為 `uuid`，非 `edge_uuid`）。

**未採納**：該 agent 報告 `group_not_found` 與 `node_not_found` 的邊界會隨時間點翻轉。本小姐單發測得 `有效 UUID＋probe_no_such_group -> node_not_found`，與它後段的觀察一致，但它自己記錄的 06:24／06:31 兩次為 `group_not_found`——此不穩定性未能在本輪重複驗證，故只寫成「邊界可能隨群組字串而變，別把單發結果當定論」，不寫成部署事實。

## v16 — 2026-12-09

**更正（重要）**
- v14 條目宣稱「封存檔與 32 筆 episode 都找不到 `v13` 字樣」是**錯誤的**。封存檔 `archive:sha256-0daf794048ce63bb46854159b0a57a4f2bd2687a91015759b59e0ca7cedf8474`（S-F turn T23，5,260 字元／7,903 位元組）offset 812 原文為「The turn that produced this archive (the current in-progress turn, which delivered skill v13) is excluded per the skill rule」。誤判成因：搜尋用 `.{120}v1[0-9].{120}` 未加 `re.S`，`.` 不匹配換行，跨行命中全數漏掉（實測無 `re.S` 得 0 筆、加 `re.S` 得 10 筆）。
- 連帶的事實更正：**v13 這個版本號在 2026-12-08 已被使用**（T23 之後那一輪交付）。本倉庫 2026-12-09 的 v13（commit `68079e8`）是重建倉庫時重新編號的結果，兩者不是同一份內容。這是版本號碰撞，依 `fact-review.md` 應按分支處理而非覆蓋；舊 v13 的實際內容已不可取得，故只記錄碰撞事實。

**新增**
- `SKILL.md`：frontmatter 加入 `version` 欄位。技能要求別的物件記錄版本與雜湊，自己卻沒有可讀取的版本标识。
- `verification.md` §2／§10：給出涵蓋截止點的算法——取該主題相關 episode 的 `reference_time` 與相關事實邊 `valid_at` 的最大值，比較用事件時間而非 `created_at`。
- `verification.md` §6：第四向允許外部定位。原文不在封存服務時，改用該物件所在系統的回讀方式核對（版本控制的 commit SHA 加逐檔 blob 雜湊、物件儲存的 object ID 加雜湊），不得僅因封存讀不回就把可完整驗證的宣稱壓成部分驗證。
- `verification.md` §11：能力探測要**逐憑證、逐群組**執行，不能沿用別端結論。實例：同一群組本機端 `archive_source get` 可用並成功重算雜湊，另一端該輪未取得封存讀取權。工具數記錄拆成原生與擴充兩個欄位。
- `fact-review.md`：區分**涵蓋缺口**與分支。知識庫只有較早快照、較新一側有可回讀定位時，補入庫並保留舊快照，不建分支；只有兩側各自成立且互相抵觸才是分支。
- `CHANGELOG.md`：每條改動要附可回讀定位（commit SHA、封存定位或雜湊），否定陳稱要附搜尋方式。

**修正**
- `verification.md` §12：移除與 CHANGELOG 並存的第二套樣本數字，以及重複的解讀段。
- `tools/probe_census.py`：聚合段對 `name`、`fact` 加空值防護，避免單筆欄位為 null 時整段崩掉。
- `README.md`：說明腳本不輸出覆蓋率、預設關閉 TLS 驗證、以及 HTTP 401 的成因與排除方式。

**未採納**：一則測試回報指 `get_episodes` 的 `max_episodes` 過大（60）會靜默回空而 `isError=false`。本小姐以直連與 CLI 各測 20／30／32／33／40／45／50／60／100，一律回 32 筆，**不可重現**，故不寫成部署行為。仍保留一般性做法：宣稱空結果前，同一工具換較小參數重試一次。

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

**測試方法與侷限**：冷啟動 agent 報告圖譜封存檔出現 `which delivered skill v13`。本小姐當時判定該引用不可重現，理由是回讀該封存檔與全部 32 筆 episode 都找不到 `v13` 字樣——**這個判定是錯的**，見下方「v16 更正」。教訓：以正則在含換行的原文中搜尋時，`.` 預設不匹配換行，會漏掉跨行命中；否定宣稱必須附搜尋方式，否則無法被複核。第二個測試 agent（探測與腳本批評）該輪逾時未交卷，其可用的中間結果為：全部 32 筆 episode 的兩條時間路徑皆可讀且一致。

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

**依據（qlab_memory，2026-12-09；MCP 語意搜尋彙整，多次採樣的區間值，查詢組數不同結果就不同。解讀基準見 verification.md §12）**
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

## v22 — 2026-12-09

**新增**

- `write-protocol.md`：「手寫邊沒有來源連結」。`add_triplet` 建立的邊 `episodes` 為空陣列，新建節點也不會獲得 `MENTIONS`，追溯四向斷兩向（`edge → episode`、`node → episode`）。這是工具行為，不是寫錯。所以手寫事實的 `fact` 文字必須自帶定位：封存定位、依據的 episode UUID，或可重現的觀測（實測輸出、檔案 SHA-256、git commit）。
- `probe_census.py`：`edges with empty episodes` 改為輸出比例，並列出無來源邊的述語分布。

**依據**

某群組 250 條邊實測：**238 條有來源連結、12 條 `episodes=[]`（4.8%）**，12 條全部對應 `add_triplet` 手寫邊。述語分布：`DOCUMENTED_VERSION` 8、`INSTALLED_AT`／`HAS_FILE`／`CURRENT_VERSION`／`LOCATED_AT` 各 1。

逐條檢查 fact 文字：10 條含 commit 或 SHA 錨點、12 條全含日期。所以定位錨點存在，只是不在圖上——`add_memory` 抽取的邊來源完整但內容由模型決定，手寫邊內容精確但來源全無，兩者缺的不一樣。

**這是同一條教訓第二次出現**：`probe_census.py` 第 269 行本來就輸出 `edges with empty episodes`，本輪用 scratch 腳本查證，根本沒跑探測腳本，所以這個盲點一直存在卻沒被看見。第一次是規則寫在 `tools.md` 沒去查，第二次是工具已經算了這個指標沒去跑。**規則和工具都在，缺席的是「先用現成的」這個動作。** 所以這次的修法是把指標做得更刺眼（加比例與述語分布），而不是再加規則。

**圖譜側**：全圖唯一真零邊節點 `768 維 Embedding`（`cacab840-…`）摘要標明狀態——無入邊、出邊、MENTIONS；雙機搬遷 episode 正文有同名文字但圖上無連結，不能作為追溯依據；建立與失去連結的原因無法確認（可能途徑：早期清空或 `delete_episode` 級聯移除邊但未移除節點，未證實）。MCP 無刪實體介面，也無手動建立 MENTIONS 的介面，此節點無法接回來源。

---

## v21 — 2026-12-09

**新增**

- `verification.md`：否定陳稱（查無／不存在／孤立／未被取代）必須附使用的介面與該介面的覆蓋盲點。缺證據不等於有證據。
- `tools.md`：把「MENTIONS 邊在標準工具裡看不見」從長段落拉成獨立條目——`search_memory_facts` 只回事實邊、`get_episode_entities` 的 edges 不含 MENTIONS，所以孤兒狀態不能用這兩條路徑判斷。

**依據（兩端對表，2026-12-09）**

server 端 Codex 唯讀對表推翻 Minis 端四條宣稱，Minis 端逐條覆核後全數接受：

| 初稿 | 更正後 | 根因 |
|---|---|---|
| 28 個孤立節點 | 28 個僅有 MENTIONS、無事實邊；真零邊只有 1 個 | 只用事實邊統計 |
| 封存物件 24 個 | 23 個（32 筆帶定位＋1 筆無定位） | 把無定位那筆也算成物件 |
| `skilltest_v17` 建議刪除 | 保留——它有 MENTIONS 連到測試紀錄 | 看不見那條邊就會建議斷來源 |
| 舊 Windows 路徑「並存未被取代」 | 該路徑不存在，實際為 `C:\Users\aites\.codex\skills\graphiti-mcp\SKILL.md`（v14） | 以「無證據顯示移除」推論成事實 |

**本小姐再次違反自己寫過的規則**：`tools.md` 早已寫著「edges 未必包含 MENTIONS 等來源連線。要確認孤兒狀態須用鄰接介面」，本輪在 scratch 腳本裡統計孤立節點時完全沒查那條。規則存在但不在視線內，等於不存在——所以這次的修法是把該條從段落中拉出來獨立成條目，而不是再加一條新規則。

**圖譜側同步更正**：撤銷 2 條假／過時邊（舊 Windows `LOCATED_AT`、v18 本機 `INSTALLED_AT`），重建 5 條（Codex 主機實際路徑 v14、本機 v20 安裝、`DOCUMENTED_VERSION` v19 與 v20、`CURRENT_VERSION` → v20 且明寫只指 Git main、不等於各主機安裝版本）。回讀：250 條邊、自環 0、四元組重複 0、`DOCUMENTED_VERSION` 16 條、`CURRENT_VERSION` 1 條。

---

## v20 — 2026-12-09

**新增**
- `write-protocol.md` 第八節「修正既有邊」：`add_triplet` 對 (source, target, relation) 去重，既有邊還在時重建不會生效，必須先刪再建；重建會丟失 `valid_at`，把原日期寫進 `fact` 文字可由抽取還原；`delete_entity_edge` 可安全重跑；改名與刪實體不可行，只能靠摘要標明與孤立。
- `tools.md`：對應三條工具行為。

**依據（qlab_memory，2026-12-09，清理 v19 記錄的殘留問題）**

清除動作後回讀：自環 17→**0**、快照計數事實 7→**0**、四元組重複 **0**、`invalid_at` 非空回到基線 **9**（誤標的那條已移除）、`DOCUMENTED_VERSION` 維持 14 條無重複、事實邊 263→**247**。

- 刪除 19 條邊：7 條群組快照計數、6 條 `HAS_COMMIT_ID` 自環（刪除前逐條確認 commit ID 已在各版本摘要中）、`CREATED_AT`／`STORED_DATA_SIZE`／`HAS_STATUS_ON_ADD_MEMORY`／`INSTALLED_AT` 四條自環、1 條掛錯節點的 `HAS_FILE`（Windows 路徑節點承載本機 Linux 的 SKILL.md 雜湊）、1 條被誤標失效的 Windows `LOCATED_AT`。
- 重建 3 條邊：`v18 --INSTALLED_AT--> /var/minis/skills/graphiti-mcp/`、`v18 --HAS_FILE--> /var/minis/skills/graphiti-mcp/SKILL.md`、`Graphiti 技能 --LOCATED_AT--> C:\Users\User\.codex\...`（fact 文字寫明自 2026-12-07T17:43:18+08:00 起、與本機安裝並存未被取代）。
- 摘要標明 8 個節點：v13–v18 加上「【正規名稱】graphiti-mcp skill vNN」說明命名斷裂與別名 equivalence；倉庫節點補建立時間與公開狀態；`skilltest_v17` 標明不是 artefact、為失敗的隔離測試群組、保留理由。

**本小姐在此輪又犯一次同一條錯**：`add_triplet` 呼叫出現 traceback 後未先回讀就重跑，做出第二條完全相同的 `LOCATED_AT`（已刪）。這是 v19 才剛寫進規則的東西，寫完下一輪就違反。教訓已強化為：中斷後**必須**回讀，且 `add_triplet` 的去重行為使「先刪再建」成為唯一正確順序。

**未處理**：裸名 `v13`–`v18` 無法改名（無介面），僅以摘要標明別名；`skilltest_v17` 節點無法刪除，僅孤立並標明。

**新增**
- `references/write-protocol.md`：寫入協定。正規名稱文法、述語表與對表程序、寫入憑證、快照類陳述不入庫、並存與取代的判定、寫入後回讀清單、批次寫入的中斷處理。
- `SKILL.md`：加入寫入協定入口與五項寫入後必查項目；禁止清單新增四條（快照計數入庫、失敗探測留成節點、自我邊、無據的取代語意）。
- `tools.md`：新增四條實測行為——寫入呼叫逾時或被中斷可能已部分落地；`edit_summary` 的 `not_found` 常見於 UUID 抄錯，且 `add_triplet` 靠名稱解析會掩蓋 UUID 錯誤；抽取佇列延遲可達 75 分鐘；抽取會自創節點與述語而不沿用既有慣例。

**依據（qlab_memory，2026-12-09，本機憑證實際寫入一筆 221,975 bytes 的對話封存）**

這是寫入側第一次實測。封存與提交通過：`archive_source put` 讀回 10 頁重算 SHA-256 相符；`reference_time=2026-12-09T15:33+08:00` 被接受且未補秒；episode 的 `valid_at` 與段尾一致，無八小時偏移。抽取約 75 分鐘後入庫，邊 221→257、述語 167→185、自環 0→17。八項損害逐條查證後寫入協定：

1. 自環 17 條（`HAS_COMMIT_ID v13→v13`、`INSTALLED_AT v18→v18` 等，屬性被建成自我邊）
2. 命名斷裂：新節點為裸名 `v13`–`v18`，既有為 `graphiti-mcp skill v5..v12`
3. 版本鏈掛錯父節點：`HAS_VERSION` 指向 `Graphiti MCP 服務` 而非 specification 節點
4. 實體解析錯誤：本機 Linux 的 SKILL.md 被掛到 Windows 安裝路徑節點
5. 取代語意誤用：兩台主機並存的安裝，其中一條被標 `invalid_at`
6. 快照計數被寫成永久事實（32 episodes／221 邊／167 述語，入庫當下已過時）
7. 更正歸屬錯：v17 被記成更正了 v16 的錯，且該邊 `valid_at=None`
8. 污染：失敗的隔離測試群組被建成實體節點

本小姐自己在修復過程中也犯兩次：批次 `add_triplet` 被 signal 9 中斷後未先回讀就補送，做出重複邊（已刪除）；抄錯 v17 的 UUID 導致 `edit_summary` 回 `not_found`，而同一 UUID 的 `add_triplet` 因名稱解析仍掛對節點。兩條都寫進 `tools.md`。

**修復動作**：補 `DOCUMENTED_VERSION` 邊使 specification 涵蓋 v13–v18（各一條，重複的一條已刪）；以 `edit_summary` 原地更新 v13–v18、specification、`Graphiti MCP 服務`、群組統計四組摘要，未觸發重新抽取。

**新增**
- **此項結論已由 v23 後端回讀更正。** v18 原記錄：群組由部署端配置，客戶端不能自行建立。實測以新群組名稱呼叫 `add_memory` 回 `queued for processing`，但 4 分鐘以上 `get_episodes`、`search_nodes`、`search_memory_facts` 全部回空且無錯誤；`archive_source` 對該群組回 `archive_access_denied`。隔離測試群組需要部署端配置，`queued` 不代表會處理。
- `verification.md` §8：對自己的宣稱也用同一標準——稱某工具或腳本「已涵蓋」某些步驟時要附正向對照與實際呼叫清單；只有負面結果的探測無法證明工具可用。
