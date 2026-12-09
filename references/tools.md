# Graphiti MCP 工具參考

這份表說明 13 個標準工具，下方另有可選的部署擴充工具。不同伺服器版本及 API 封裝可能公開不同工具或欄位。以當前連線提供的 schema 為準，能力缺少時標明限制。下文的 ID 均指回讀核實的 UUID。

| 工具 | 正確用法與驗證 |
|---|---|
| get_status | 傳空物件，確認 MCP 及資料庫連線。成功只代表連線，不能證明特定群組或 episode 存在。 |
| search_nodes | 傳 query、group_ids，可用 entity_types 限定標籤、max_nodes 限量，以及 center_node_uuid 優先找中心附近的結果。用來確認正規名稱及 UUID；排名不能證明同名實體是同一個。`max_nodes` 由底層搜尋封頂，實測傳 9、10、11、20、100 分別回 9、10、10、10、10 筆，需要更多候選要換查詢詞分批再依 UUID 去重。`entity_types` 是標籤篩選，標籤比對**大小寫敏感**（`Entity` 有命中、`entity` 回 0），清單混入不存在的型別會讓整個查詢回 0，這不代表篩選失效。標籤是否存在取決於部署端有沒有配置實體型別。 |
| search_memory_facts | 傳 query、group_ids。可用 edge_types、center_node_uuid、max_facts 和 valid_at_after / valid_at_before / invalid_at_after / invalid_at_before 約束搜尋。核對 valid_at、invalid_at 與查找時點。需要檢查系統何時標記過期時，另讀 expired_at。搜尋可能仍回傳過期邊，回傳不代表現行有效。**max_facts 上限依部署而定**：實測某部署不封頂 10，傳 500 或 1000 都回該群組邊總數，且不同查詢詞回傳同一組 UUID——此時它是全圖計數而非樣本；反之預設值過小（如 100）會截斷聚合結果。判斷方式：回傳筆數等於 max_facts 即已被截斷。時間窗篩選生效，可用來計數失效標記。 |
| get_episodes | 傳 group_ids 和 max_episodes 取近期 episode。核對標題、UUID、事件時間和來源。有限筆數的清單找不到舊資料時，在可用時使用已授權的精確唯讀查詢，或從可讀的封存索引核對。回傳欄位可能只有 `content`、`created_at`、`group_id`、`name`、`source`、`source_description`、`uuid`，不含 `valid_at` 或 `reference_time`；此時 episode 的參考時間改由來源鄰接或摘要讀取介面取得，見 [查證規範](verification.md) 第四節，不得以 `created_at` 代填事件時間。它回傳的 `source_description` 是定位清單，不需要先有節點 UUID，是盤點整個群組來源的唯一一次性途徑。**筆數語意**：小批查（例如 max_episodes=3）可避免回傳體積過大，但當回傳筆數小於 `max_episodes`，代表已取得該群組的完整清單——這是唯一能用 MCP 對上後端 episode 計數的條件，只照小批建議做就永遠拿不到該計數。 |
| get_episode_entities | 傳 episode_uuids 陣列及 group_id。寫入後檢查抽取結果，刪除前查哪些實體和 facts 由該 episode 帶出。**回傳的邊欄位比 get_entity_edge 少**，實測缺少 `reference_time`、`expired_at`、`episodes`、`attributes`。同一條邊在不同工具的回傳形狀不一定相同，不要把某工具的欄位假設帶到另一個工具。 |
| get_entity_edge | 傳邊的 uuid 及 group_id。核對來源與目標、fact 內容、valid_at、invalid_at，以及可用的 created_at、expired_at 和 reference_time，尤其適用於更正、引用和刪前檢查。 |
| add_memory | 傳 name、episode_body、group_id、source、source_description，已知事件時間加 reference_time。source=json 時 episode_body 傳序列化後的 JSON 字串。新建時依伺服器 schema 的 UUID 規則，未明確支援指定新 UUID 時省略。previous_episode_uuids 只放同群組、確實相關的前文，saga 和 saga_previous_episode_uuid 只用於已確認的連續事件。custom_extraction_instructions 用於縮小抽取範圍，excluded_entity_types 用於明確排除已設定類型。update_communities 只在需要更新社群時啟用。排隊後回讀。 |
| add_triplet | 傳 group_id、source_node_name、edge_name、fact、target_node_name。沿用實體時加已核對的 source_node_uuid / target_node_uuid。適合來源已證實的單一關係，fact 附短來源定位。已存在等價關係時跳過。沒有 episode 與指定歷史時間欄位，需要來源追溯或事件時間時用 add_memory。回讀結果的兩端和邊。 |
| build_communities | 傳明確的 group_ids，對指定圖譜建立社群摘要。這是可能昂貴的維護寫入。需要群聚摘要才執行，完成後看社群與邊計數。日常查詢、單筆提交、驗證清空不呼叫。 |
| summarize_saga | 傳 saga_name 和 group_id，對確實存在的 saga 生成或更新摘要。只在請求或工作需要更新摘要時呼叫，核對實際 saga 及其 episode 順序。 |
| delete_entity_edge | 傳已查證的邊 uuid 和 group_id。先用 get_entity_edge 核對目標和相關來源，僅在明確授權後永久移除。完成後回讀同一 UUID，確認所需替代事實仍在。 |
| delete_episode | 傳 episode uuid 和 group_id。可能級聯刪除該 episode 獨有的實體與事實。先用 get_episode_entities 檢查連結及其他來源，記下受影響 UUID 並確認授權。操作前以 get_episodes 或已授權的精確查詢取得實際持久化 UUID，並比對群組、標題與來源。已有部署發現受理回覆中的 UUID 與最終 UUID 不同，UUID 前綴不足以定位。delete_episode 曾發生逾時但已生效，遇到逾時先按已確認的完整 UUID 和來源回查，確認目標仍存在且可重試時再處理。完成後回查原條目和應保留的關係。 |
| clear_graph | 傳逐一核實、明確授權的 group_ids 陣列。逐一對照實際圖譜清單，確認寫入停止，刪後用服務提供的圖譜清單或精確計數驗證。若 API 未提供這些能力，記錄可驗證的範圍。禁止省略 group_ids、用預設群組代替確認範圍、以空結果作驗證，或把清空當成例行去重。停機維護須避免重啟寫入端或自動重新匯入。 |

## 部署擴充工具

原生 Graphiti 為 13 個工具；本部署另提供 `list_node_relationships`、`archive_source`、`edit_summary`，後兩者的 put／update 是寫入操作，並非唯讀。回報工具數時區分原生與擴充，不混成一個數字。缺少這些擴充的部署，本技能多數查證與修正步驟無法執行，應回報缺哪項能力，不用原生工具硬做替代。

查核節點是否已移除時，使用原先回讀的完整 UUID 和同一群組。完整 UUID 查無結果時，以完整正規名稱交叉核對，再用 search_nodes 查找舊名、別名或重建的候選，逐一以回讀的 UUID 確認。只有 UUID 前綴或記憶中的後綴時，先重新定位。語意搜尋無命中不能單獨證明刪除。

若 tools/list 有 list_node_relationships，可按 group_id 和精確 node_uuid 或 node_name 列出節點鄰接關係。兩種節點定位只傳一種。node_name 比對完整名稱，大小寫不拘。只傳名稱片段且沒有同名節點時會回 node_not_found，可先用 search_nodes 找候選，再用已核對的 node_uuid 重查。若完整名稱實際命中多個節點，部署的 schema 宣稱會回 ambiguous 和候選 UUID（**此分支未經實測**，多數群組沒有同名節點可觸發；遇到時照 ambiguous 處理，但回報時標明這是首次觀察）。確認所指實體後再用 UUID 查。用 direction 選 in、out 或 both，relationship_type 可指定實體邊名或 MENTIONS 等圖形關係類型。

從 offset=0 開始，用 next_offset 一頁頁讀到 null。limit 可設 1–100；超出範圍（0、負數、101 以上）回 `{"error": …}` 物件，**沒有 status 欄位且 `isError` 仍為 false**——只讀 `relationships` 的客戶端會看到空清單，直接誤判該節點沒有關係。查詢過程若圖譜有變動，重新從第一頁開始。節點存在但方向或類型篩選後為空，表示該條件下無資料。group_not_found、node_not_found 和 ambiguous 各自有不同的處理方式。

**回傳形狀**。這個工具只回 text content，沒有 structuredContent。只讀 structuredContent 的客戶端會拿到空物件，把有資料誤判成查無資料；解析路徑錯誤是空結果的常見成因之一。判別要看 text 內的 `status`：`ok` 才帶 `relationships`；`group_not_found` 表示群組不存在或無權限，節點 UUID 有效時也回這個，不會回空清單；`node_not_found` 表示名稱不是完整正規名稱或節點不存在。這些情況 `isError` 都是 false，不能靠 `isError` 判成敗。

MENTIONS 的鄰接結果含 episode 的 UUID、標題、reference_time 和 source_description。用這些欄位回查可用的原文來源，無須為了搜尋而把同一條來源關係另寫成事實。鄰接節點的 labels 為 `Episodic`，其 `reference_time` 是該 episode 的參考時間，也是核對對話段尾的可用路徑；比對前統一時區，例如標題 `2026-12-07 22:32:44`（台北）對應 `2026-12-07T14:32:44+00:00`。這是部署自行提供的擴充，其他 Graphiti MCP 可能仍只有標準工具。若未提供該工具，依可用的授權查詢及來源回查能力回報查證範圍。

### edit_summary

先從 tools/list 確認有這個工具。它原地讀寫 episode 或 entity 的摘要文字，走封存寫入授權（archive-write grant），不是獨立的摘要權限。

- **讀**。傳 `operation=get`、`group_id`、`target_type`（`episode` 或 `entity`）、`target_uuid`。回 `status: ok`、`source_description`、`valid_at`、`summary`。這是 episode 參考時間的替代讀取路徑，見 [查證規範](verification.md) 第四節。
- **改**。傳 `operation=update` 加 `expected_sha256` 與 `summary`。`expected_sha256` 取自 `get` 回傳的修訂雜湊；雜湊不符代表他人已改過，需重讀並整合，不能覆蓋。這是樂觀並行控制，多人共享群組務必先 `get` 再 `update`。
- **邊界**。保留識別碼、時間戳、來源脈絡與圖譜關係，**不會重新抽取事實**。所以它只適合修正摘要措辭與來源敘述，不能用来更正事實邊、時間欄位或實體連結；那些照 [入庫後檢查與事實修正](fact-review.md) 的邊層程序處理。
- **失敗**。`not_found` 表示目標 UUID 不存在；`forbidden` 表示該群組沒有封存寫入權，群組不存在時也可能回這個。`isError` 在這些情況都是 false，判別要看 `status`。

### archive_source

先從 tools/list 確認有這個可選工具。支援它的部署可在相同 MCP 連線封存與讀回 UTF-8 原文。以目前入口的驗證方式為準。若閘道用現有的 Authorization 驗證發行方憑證並代管封存授權，客戶端只配置 Authorization。原文讀寫角色另依部署授權，憑證驗證成功不代表已獲封存權。只有明確要求獨立 X-Graphiti-Archive-Key 的直接連線才由客戶端在憑證設定中提供該標頭。禁止把封存金鑰寫入工具參數、對話、封存內容、來源索引或圖譜。只給需要封存的 agent 讀寫權限，僅查證來源的 agent 使用唯讀權限。

- **存入**。傳 operation=put、授權的 group_id 及已遮蔽憑證的 content。這個擴充以 UTF-8 位元組計算每筆上限 1 MiB。完整原文超過上限時，可依原始段落拆成多個來源並保存順序，或用部署允許的其他封存方式。成功會回傳 source_id、locator、sha256 和 size_bytes。同群組重送完全相同的內容會得到相同定位。
- **讀回**。傳 operation=get、同一個 group_id 和 source_id。`source_id` 是 `sha256-<64 位 hex>`，也就是 locator 去掉 `archive:` 前綴後的其餘部分；`source_description` 裡 `｜` 之後的段標與輪次範圍（例如 `｜S-E turns T13-T22`）**不是 ID 的一部分**，只供人讀，送進去會失敗。從 offset=0 開始，依 next_offset 載入到 null，offset 以 Unicode 字元計算。limit 以伺服器公開的 schema 為準。這個實作預設 8,192 字元，上限 16,384 字元。接合全部內容後，可對 UTF-8 位元組重新計算 SHA-256，與回傳的 sha256 欄位比對；這是 [查證規範](verification.md) 第六節第四向的必要步驟。
- **引用**。存入後先回讀並核對來源，再用 add_memory 寫摘要。source_description 使用工具回傳的 locator，附段落或輪次定位，例如 archive:sha256-…｜S02。引用者必須有該群組的讀取權。封存時段及事件日期仍照時間規範處理。
- **失敗處理**。先區分 MCP 閘道的 HTTP 401 和工具內層回應。archive_key_required 代表工具端沒有收到封存授權。使用閘道代管時，請管理者核對該 Authorization 的封存角色和閘道設定。使用直接連線時，再核對客戶端是否送出封存標頭。archive_key_invalid 代表標頭值無效，核對設定或輪換。archive_access_denied 代表金鑰已驗證，但群組或操作權限不足，核對目標群組和授權。較舊部署可能只回 forbidden，先確認標頭有送出，再查群組與權限。not_found、too_large 和 storage_error 也可能出現在結構化結果內。拿不到可回讀來源時，可以整段擱置，不送 add_memory。工具只接受來源文字和來源 ID，檔案名稱、儲存位置及群組存取由伺服器管理。此擴充未提供刪除原文的操作，clear_graph 也不會清除原文。不要在無已授權清理機制時上傳可丟棄的探測內容。

- **部署能力紀錄**。在部署手冊或共享設定證據記錄封存服務識別、允許群組、讀寫角色、測試過的入口及來源可達的驗證時間。金鑰只留在秘密儲存。需要把這個營運事實寫進圖譜時，先有可回查的部署證據，再用具名服務、群組和已驗證範圍寫入。locator 與 SHA-256 可驗證來源內容，讀取權或跨機器可達性仍須實測。

## 已觀測的部署行為

以下是曾在實際部署中出現的失敗模式。不同版本、後端或模型可能有不同表現，依該環境的 schema 和回讀結果判斷。

- **`add_triplet` 對同一組 (source, target, relation) 去重**。既有邊還在時重建，回傳 `Triplet ... added` 但不會建立新邊，邊總數不變。要替換邊必須先 `delete_entity_edge` 再重建。
- **`add_triplet` 沒有時間欄位**，重建的邊其 `valid_at` 由抽取決定。把原始日期寫進 `fact` 文字，抽取會解析成 `valid_at`（實測重建邊拿回 `2026-12-07T09:43:18Z`，與被刪邊的原值一致）。
- **沒有改名或刪除實體的介面**。可用工具只有 `delete_entity_edge` 與 `delete_episode`；實體只能被孤立，名稱只能靠摘要標明。
- **寫入呼叫逾時或被中斷，不代表沒寫進去**。實測批次提交 `add_triplet` 時 shell 被 signal 9 終止、呼叫逾時，回讀發現其中部分已實際寫入；照原樣補送會做出重複邊。中斷後先回讀實際狀態再決定是否補送，補送後再回讀一次確認沒有重複。
- **`edit_summary` 的 `not_found` 常見原因是 UUID 抄錯**，不是節點被刪。先從節點鄰接清單重新取 UUID 再試。另外 `add_triplet` 靠名稱解析，名稱對、UUID 錯時邊仍會掛到正確節點，兩者不會同時失敗——不要因為邊掛對就假設手上的 UUID 也對。- **群組由部署端配置，客戶端不能自行建立**。對未配置的群組呼叫 `add_memory` 會回 `queued for processing`，但不會被處理：實測以新群組名稱寫入後 4 分鐘以上，`get_episodes`、`search_nodes`、`search_memory_facts` 全部回空且無錯誤；`archive_source` 對該群組回 `status: archive_access_denied`。所以「先開一個隔離群組來測」不是客戶端可決定的步驟，需要部署端配置；`queued` 回覆不代表會處理。

- **抽取佇列延遲可達一小時以上**。實測 22 萬位元組的封存轉錄提交後，約 75 分鐘才從 `queued` 變成可回讀，期間 `get_episodes` 筆數與事實邊計數完全不變、無任何錯誤。等待期間不要把「計數沒變」解讀成寫入失敗或圖譜沒資料；也不要因為等待就重送同一筆。
- **抽取會自行建立新節點與新述語，不一定沿用既有慣例**。實測單一封存新增 18 個節點與 18 種述語，其中版本節點被建成裸名（`v13`）而非既有的 `graphiti-mcp skill v13`，版本鏈掛到錯誤的父節點。寫入後要逐項回讀命名與邊實際掛在哪個節點。- **抽取輸出截斷**。約 1,500 字以上的 episode 曾出現 structured-output 的 finish_reason=length。即使模型的輸入 context 裝得下，抽取輸出仍可能被截斷。把約 1,500 字當作該類部署的保守分段參考。長文留在封存來源，寫入短摘要，必要時拆成可獨立驗證的小節，沿用其原始討論時段和不同的來源定位。看到截斷先確認是否部分落地，再縮短尚未成功的部分。
- **搜尋短詞**。用一兩個具辨識度的短詞、實體名或簡短別名做語意回讀。長句、冒號、完整路徑曾查不中。搜尋空白時，用已知 UUID、來源索引、少量近期 episode 或已授權的精確查詢補查。避免單靠一次語意搜尋就判定未入庫。
- **限制 get_episodes 回傳體積**。傳一個核對過的群組，小批查，例如 max_episodes=3。舊部署曾因 49 筆回傳約 46.6 MB 而造成負擔，省略群組也曾逾時。單筆若含大型全文，小批仍可能過大。此時優先用服務提供的元資料介面、已知 ID、來源索引或精確查詢。
- **triplet 兩端都核對**。沿用既有節點時，傳兩端已查證的 UUID。曾觀察到只指定一端 UUID，另一端給新名稱時，服務靜默綁到相似的退場節點。新端點無法先解析時，可用帶來源的短 episode 建立，再回讀兩端與關係。fact 自帶明確主詞和受詞。URL 通常當來源或屬性，只有 URL 所代表的資源本身是要建模的對象時才成為實體。禁止無意的同 UUID 自環。
- **逾時與內層錯誤**。工具外層 isError=false 仍要查 structuredContent.result.error 或等價回應。add_triplet 同步計算 embedding 時曾逾時但已落地。把逾時當成結果未知，先查兩端及事實，再決定是否重試。
- **MENTIONS 邊在標準工具裡看不見**。`search_memory_facts` 只回事實邊，`get_episode_entities` 的 edges 也不含 MENTIONS。所以**「這個節點有沒有邊」、「是不是孤立節點」不能用這兩條路徑判斷**——會把只有來源連結的實體誤判成孤立，進而建議刪除它、切斷追溯鏈。判斷孤兒狀態必須逐點 `list_node_relationships`，或用後端唯讀查詢。實測案例：以事實邊統計得「28 個孤立節點」，逐點查證後 28 個全部有 MENTIONS，真零邊只有 1 個。
- **計數和維護**。get_episode_entities 可能為每個來源 episode 重複列同一條邊，按邊 UUID 去重。search_memory_facts 即使指定 center_node_uuid 或 edge_types 也不是節點鄰接清單。以已知 episode 呼叫 get_episode_entities，可確認來源節點參與。要確認所有入邊、出邊、MENTIONS 條數或孤兒狀態，須用已授權的鄰接介面，例如可選擴充 list_node_relationships，或用後端唯讀查詢。兩者都不可用時，回報可證實的來源參與，將精確邊數標為未驗證。不同 edge name 可能保存同義事實，需人工或查詢核對語意。標準工具沒有單獨刪除實體的介面；改摘要部分部署提供 `edit_summary` 可原地進行，其他部署仍無此介面。刪邊可能留下孤兒和舊摘要，兩者仍可能出現在檢索。不要把已退役群組直接拿來當乾淨測試庫，先核對是否完整清空，或採用已授權的新隔離群組。

來源優先取原始實作及實測輸出。圖中事實有歧異時，保留日期與有效範圍，並回到原文核對。卡在佇列時，先確認是否實際寫入，避免重複寫入或建立無關測試記憶。
