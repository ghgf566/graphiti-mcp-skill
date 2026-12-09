# 查證規範

查證的目的是判斷一筆圖譜紀錄能否被獨立回讀並由原文支持。圖譜工具的回傳不等同事實成立；`isError=false` 也不代表查證成功。先決定要查哪一層，再選工具。

## 一、五個不同的查證對象

混層是誤判的主要來源。每層的答案與證據不同，不可互相取代。

1. **存在性**：節點、事實邊或 episode 是否存在於指定群組。
2. **同一性**：找到的節點是否就是所指對象，或是否與既有節點為同一對象。
3. **語意正確性**：述語名稱、方向與事實措辭是否為原文所述。
4. **時間正確性**：`valid_at`、`reference_time` 是否對應可證明的生效點或來源參考時間。
5. **可追溯性**：能否由紀錄回到可回讀的原文定位。

## 二、存在性證據階梯

由強而弱，結論要標明採用的等級。

1. **完整 UUID 回讀**。`get_entity_edge`（邊）或 `list_node_relationships` 傳 `node_uuid`（節點）。這是唯一能證明特定物件存在的證據。
2. **完整正規名稱定位**。`list_node_relationships` 傳 `node_name`，比對完整名稱，大小寫不拘。名稱片段會回 `node_not_found`，不能當成節點不存在。
3. **語意排名**。`search_nodes`、`search_memory_facts` 只產生候選。排名未命中不證明不存在，命中也不證明同一性。
4. **近期清單**。`get_episodes` 只覆蓋有限筆數，未出現不代表未入庫。

要宣稱「查無」，需兩條獨立路徑都為空，且已排除第三節的四種成因。只有語意搜尋空手時，回報未查證。

## 三、空結果的四種成因

任何空結果先逐項排除，才能寫成「不存在」。

| 成因 | 判別 |
|---|---|
| 群組錯誤 | `list_node_relationships` 回 `status: group_not_found`。節點 UUID 有效但群組不對時也回這個，不會回空清單。 |
| 名稱或 UUID 錯 | 回 `status: node_not_found`。片段名稱必然落此類。 |
| 篩選過窄 | `direction`、`relationship_type`、`entity_types`、`edge_types` 收太緊。先撤掉篩選重查。 |
| 解析路徑錯誤 | 工具回傳形狀不同。`list_node_relationships` 只回 text content，**沒有 structuredContent**；只讀 structuredContent 的客戶端會拿到空物件。 |

另有兩處會造成「看似完整、其實被截斷」：`search_nodes` 的 `max_nodes` 由底層封頂 10，傳更大值無效，需要更多筆要換查詢詞分批；`list_node_relationships` 需由 `offset=0` 依 `next_offset` 讀到 `null`，`limit` 上限 100。

擴充工具的回傳也只有 text content，判別要看 `status`：`edit_summary` 會回 `ok`、`not_found`（目標 UUID 不存在）與 `forbidden`。注意 `forbidden` 的訊息是「需要該群組的封存寫入權」，群組不存在時也可能回這個，所以它不能用來證明群組存在或不存在，只能證明該次操作未獲准。

## 四、時間語意與核對路徑

事實邊欄位齊全，episode 層則不然。

- `valid_at`：事實生效時間。
- `reference_time`：來源 episode 的參考時間。與 `valid_at` 常不同，兩者不可互換。
- `created_at`：伺服器入庫時間，只用於排序匯入。
- `invalid_at`：現實失效界線。空值只表示未記錄。
- `expired_at`：系統寫下過期標記的時間，與現實失效分開讀；有值仍可能被搜尋命中。

**episode 的參考時間有兩條可讀路徑**，取部署實際提供的那條：

1. `list_node_relationships`：MENTIONS 的鄰接節點 labels 為 `Episodic`，帶 `reference_time` 與 `source_description`。
2. `edit_summary` 的 `operation=get`：回 `valid_at`、`source_description`、`summary`。實測某 episode 回 `valid_at: 2026-12-07T14:32:44+00:00`，與標題段尾 `2026-12-07 22:32:44`（台北）吻合。這是唯讀呼叫，不需要寫入授權即可確認時間；但同一群組若無封存寫入權，會回 `status: forbidden`。

比對前統一時區，例如標題 `2026-12-07 22:32:44`（台北）對應 `2026-12-07T14:32:44+00:00`。

兩條路徑都不可用、只有 `created_at` 可讀時，段尾時間標為未查證，不得以入庫時間代填。

## 五、同一性與合併判定

名稱相同不足以判定同一對象，名稱不同也不足以否定。判定需比對：群組、正規名稱、entity summary、該節點的完整鄰接關係，以及來源 episode。

先確認既有建模是否已處理多對一。版本系列、規格節點與 umbrella 節點常以 `DOCUMENTED_VERSION` 這類關係刻意分開，不是打結。合併或收攏前，用 `list_node_relationships` 列出兩端全部邊與 MENTIONS，確認每條關係與來源都有歸處，移除後回讀。

查重比對 **(source UUID, target UUID, relation name, fact text) 四元組**。**fact 文字相同不構成重複**：同一來源節點可以同一述語指向多個受詞，或不同述語共用一句描述。只比文字會誤刪有效邊。

## 六、可追溯性的雙向核對

三個方向各自獨立，缺一項就標明缺哪項。

1. **episode → 邊**：`get_episode_entities` 傳 episode UUID 與 `group_id`，回該來源帶出的節點與邊。
2. **邊 → episode**：`get_entity_edge` 回 `episodes` 陣列，指出該事實由哪些 episode 引用。
3. **節點 → episode**：`list_node_relationships` 的 MENTIONS 條數，指出哪些來源提及該節點。

三者的筆數本來就不會相等：`get_episode_entities` 是單一曲面的抽取視圖，MENTIONS 是圖形層來源連線。比對時記錄各自行數與差異，不以其中一個為準宣稱另一個完整。工具看不到 MENTIONS 時，該項標為未查證。

## 七、述語詞彙不可靠時的查證方式

共享群組的述語名稱通常未受控。實測某群組 204 條邊使用 159 種述語名稱，僅少數重複。因此：

- 不得以述語名稱匹配判定「缺少某關係」。同名不同義、異名同義都會發生。
- 查漏改用節點鄰接清單加語意比對，並保留判斷依據。
- 語意近似的邊逐條判斷，不按文字群組批量處理。

## 八、查證結論的報告等級

每個結論只用一種等級，並附證據。

| 等級 | 需要的證據 |
|---|---|
| 已驗證 | 以完整 UUID 回讀，且重要結論逐條與原文比對過。標明採用的時間精度。 |
| 部分驗證 | 列出已驗證與未驗證項、缺少的欄位或來源連線。 |
| 無法查證 | 指明缺少哪项能力（無鄰接介面、無原文存取、無後端查詢權限）。 |
| 未查證 | 僅完成入庫，尚未回讀。 |

 queued、逾時、空清單都不構成任何等級。逾時與佇列的處理照 [入庫後檢查與事實修正](fact-review.md)。

## 九、跨端交叉核對

後端唯讀查詢（圖資料庫主控台或查詢介面）與 MCP 是兩種證據等級，要分開記錄。

- 後端有、MCP 未回傳：結論寫「資料存在，該 MCP 工具未暴露此欄位」，不要寫成圖譜缺資料。這會誤導後續清理。
- MCP 有、後端查不到：先確認群組、UUID 與查詢語句，再懷疑一致性問題。
- 記錄兩端各自看到的欄位名稱與時區，以及核對時間。跨端核對的結論只適用於該時點。

涉及刪除或收攏時，至少需要一條 UUID 層證據加一條來源層證據；只有語意搜尋結果時不得執行破壞性操作。

## 十、查證流程

1. 寫下要查的對象屬於五層中的哪一層，以及目標群組。
2. 選該層最強的工具，取完整 UUID。只有名稱時先由 `search_nodes` 找候選，再由 `list_node_relationships` 以名稱或 UUID 確認。
3. 空結果先過第三節的四種成因，再決定是否宣稱不存在。
4. 需要的時間欄位若不在該工具回傳中，改走第四節的替代路徑；仍不可得就標未查證。
5. 追溯照第六節三向核對，記錄缺失項。
6. 依第八節選報告等級，附 UUID、欄位值與原文定位。

## 十一、能力探測清單

首次連到一個部署時跑一次，結果寫進部署手冊。之後的查證依該記錄選路徑，不沿用別套部署的欄位假設。探測只用唯讀呼叫，不送測試資料入圖譜。

| 探測 | 要記錄什麼 |
|---|---|
| `get_status` | 連線與後端類型。成功不證明群組或物件存在。 |
| `tools/list` | 實際工具數與名稱，特別是鄰接、封存等擴充是否存在。 |
| `list_node_relationships` 傳完整名稱、名稱片段、不存在的名稱、有效 UUID＋錯誤群組 | 四種情況各自的 `status` 值，以及 `isError` 是否仍為 false。 |
| 同一呼叫的回傳形狀 | 是否有 structuredContent，還是只有 text content。決定客戶端的解析路徑。 |
| `get_episodes` 小批取一筆 | 列出實際回傳的欄位名，確認有無時間欄位。 |
| `get_entity_edge` 取一條邊 | 列出欄位名，確認 `episodes` 回鏈是否存在。 |
| `tools/list` 的筆數與名稱 | 記錄探測當下的工具清單。同一部署可能在不同時間多出或缺少工具（實測曾由 15 個變 16 個，多出 `edit_summary`），每次工作開始前重看一次，別沿用舊清單。 |
| `edit_summary` 傳 `operation=get` | 是否可用、回傳欄位（`valid_at`、`source_description`、`summary`）、以及該群組是否回 `forbidden`。這是 episode 參考時間的替代讀取路徑。 |
| `search_nodes` 傳遞增的 `max_nodes` | 找出現行上限，以及是否由底層封頂。 |
| `search_nodes` 傳一個不存在的 `entity_types` 標籤 | 回 0 筆代表篩選生效；再確認部署是否真的配置了自訂型別。 |
| 邊欄位填充率 | `valid_at`、`invalid_at`、`expired_at`、`reference_time` 的非空比例，以及 `valid_at` 與 `reference_time` 不同的比例。 |
| 四元組重複測試 | 以 (source UUID, target UUID, relation name, fact text) 比對，記錄完全重複組數，以及共用文字但端點或述語不同的邊數。 |

`tools/probe_census.py` 會彙整後九項，輸出計數與填充率，供與後端唯讀查詢交叉核對。它的筆數來自語意搜尋彙整，屬抽樣，覆蓋率要一併回報，不能當成全圖計數。

## 十二、與後端計數對表的習慣

把查證結論寫成可反駁的具體數字，而不是形容詞。回報時附：採樣方式、樣本數、對照的後端計數、核對時間。

實測某共享群組可作為解讀參考：214 條邊中 `reference_time` 全有值、`valid_at` 213 條有值、`invalid_at` 與 `expired_at` 各僅 8 條有值、`valid_at` 與 `reference_time` 不同者 126 條。同一批邊使用 162 種述語名稱，其中 133 種只出現一次。四元組完全重複 0 組，但 2 組共 6 條邊共用同一句描述、各自指向三個不同受詞。

解讀：失效標記極少被寫入，所以「沒有 invalid_at」幾乎不能當成「事實仍有效」的證據；述語名稱幾乎不重複，所以靠述語名匹配查漏或查重都不可靠；文字相同而邊不同是常態，不是異常。
