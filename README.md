# graphiti-mcp skill

給 agent 使用的 Graphiti MCP 操作規範：查詢、寫入、查證與維護時間感知的知識圖譜。

重點不在「怎麼寫」，而在**多人、多環境共享同一個圖譜時，送進去什麼、以及能宣稱什麼**。寫入規範約束輸入，查證規範約束結論；兩者混在一起是圖譜打結的開始。

## 版面

```
SKILL.md                        入口：連線確認、寫入流程、禁止事項
references/tools.md             工具與部署擴充的用法、回傳形狀、已知上限
references/conversation-time.md 對話封存的時間、切段與查重
references/fact-review.md       入庫後檢查、事實修正、時間校正
references/verification.md      查證規範：證據階梯、空結果成因、時間語意、報告等級
references/write-protocol.md    寫入協定：名稱文法、述語表、寫入憑證、寫入後回讀
tools/probe_census.py           能力探測與搜尋樣本彙整（唯讀）
CHANGELOG.md                    版本史；SKILL.md frontmatter 的 version 欄位是當前版本
```

## 安裝

放進 agent 的 skills 目錄，目錄名 `graphiti-mcp`：

```
<skills-dir>/graphiti-mcp/SKILL.md
<skills-dir>/graphiti-mcp/references/*.md
<skills-dir>/graphiti-mcp/tools/probe_census.py
```

技能本身不含連線設定，使用環境已配置的 Graphiti MCP 或等價 API。

## 能力探測

首次連到一個部署時跑一次，把結果寫進部署手冊，不寫入圖譜：

```sh
python3 tools/probe_census.py <group_id> [--server graphiti] [--config /var/minis/mcp-servers/servers.json]
```

只發唯讀呼叫。輸出兩段：能力探測（回傳形狀、實際回傳的 `status`、各工具欄位清單、`max_nodes` 上限、`entity_types` 語意、episode 時間替代路徑）與聚合彙整（時間欄位填充率、述語基數、四元組重複測試、實體標籤）。

彙整按 UUID 合併搜尋結果，並報告各次查詢是否觸及上限、是否得到相同集合。全圖結論需另核對同群組、同時段的後端清單。欄位缺失與已知空陣列分別計算。

腳本預設驗證 TLS。私有 CA 可透過 `SSL_CERT_FILE` 指定；自簽測試環境可顯式傳 `--insecure`。HTTP 401 時核對此設定檔的 Authorization 與閘道授權。

## 與後端對表

MCP 與圖資料庫是兩種證據等級。MCP 沒回傳某欄位不等於圖譜沒有該資料。回報任何計數時附：採樣方式、樣本數、對照的後端計數、核對時間。`references/verification.md` 第十二節列出了該記錄的項目與一組解讀基準。

## 版本

見 [CHANGELOG.md](CHANGELOG.md)。改動規範時提高版本並在 changelog 寫明「改了什麼、依據哪次實測」，因為共享圖譜裡的舊節點是由舊版規則產出的——沒有版本對照，後續稽核無法判斷某筆紀錄該用哪套規則解讀。
