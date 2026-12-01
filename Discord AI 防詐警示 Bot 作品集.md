# Discord AI 防詐警示 Bot

**個人 Side Project｜即時訊息判讀、Discord 警告與紀錄查詢**

在 Discord 聊天中遇到假客服、誘導轉帳或可疑連結時，使用者往往需要在短時間內決定是否採取行動。這個 Bot 即時處理指定頻道的新文字訊息，結合近期對話判讀風險，在原訊息下方提醒使用者查證。已發出的警告會寫入 MySQL，可在網頁按分類查詢並跳回原訊息。

## 使用技術 · TECH STACK

| 類別 | 技術 | 專案用途 |
|---|---|---|
| Bot／非同步處理 | Python、asyncio、discord.py | 接收訊息事件、整理脈絡、控管待判讀工作與警告冷卻 |
| Discord 整合 | Discord Gateway、Discord HTTP API | 接收指定頻道的訊息事件，並引用原訊息回覆 |
| AI／資料交換 | Gemini API、aiohttp、JSON | 發送非同步 HTTP 請求並驗證模型回傳的分類 |
| 後端／資料庫 | Flask、MySQL、SQL | 保存警告紀錄，提供分類篩選和分頁查詢 |
| 前端 | React、Vite、CSS | 呈現警示列表、分類篩選、分頁及 Discord 回跳連結 |
| 設定管理 | python-dotenv、Git | 以環境變數管理憑證，透過 `.gitignore` 排除本機私密設定 |

## 專案亮點 · HIGHLIGHTS

- **結合聊天脈絡判讀**　送出最新訊息與前五分鐘內最多八則文字。模型以先前對話輔助判斷最新訊息，讓「索取驗證碼」類型的語句能連同情境一起評估。
- **驗證 AI 輸出後再發送**　Gemini 回傳 JSON 分類，Python 驗證分類後用固定文案警告。無高風險、逾時或無法解析的結果會略過。
- **控制重複警告**　同一使用者、同一風險分類，在警告成功發送後有五分鐘冷卻。Bot 和 webhook 訊息會在判讀前排除。
- **串起警告和查詢**　Discord 回覆成功後寫入 MySQL，保存分類、警告時間和訊息 ID。Flask 提供分類篩選與分頁，React 列表能開啟原始 Discord 訊息。

**六種風險分類**　索取密碼或驗證碼、誘導付款或轉帳、投資詐騙、釣魚連結或可疑下載、冒用身分、其他疑似詐騙。

## 系統架構 · ARCHITECTURE

```text
Discord 頻道 ── Gateway 訊息事件 ──→ Python Bot
Discord 頻道 ←── HTTP API 警告回覆 ── Python Bot
                                        ├─ HTTPS 請求／JSON 分類 ↔ Gemini API
                                        └─ 警告中繼資料寫入 ─────→ MySQL
                                                                     ↑ 查詢
                                                          Flask REST API
                                                                     ↑ HTTP
                                                          React 警示紀錄頁
```

## 訊息處理流程 · WORKFLOW

1. Discord 推送新訊息，Bot 比對頻道 ID，排除 Bot、webhook 及空白文字。測試指令 `!ping` 會直接回覆。
2. Bot 整理近期對話，使用請求內的說話者代號，將文字交給 Gemini。MySQL 只保存警示中繼資料，聊天正文會在判讀時送往 Gemini。
3. Python 收到有效風險分類後檢查冷卻狀態，符合條件時向 Discord 發出固定防詐提醒。
4. Discord 回覆成功後，將警告 ID、伺服器 ID、頻道 ID、原訊息 ID、分類與 UTC 時間寫入 `alerts` 資料表。警告 ID 是主鍵，同一警告重寫時不會新增第二筆。
5. React 呼叫 Flask 的 `GET /api/alerts` 讀取紀錄，可依分類篩選。API 按警告時間由新到舊排列，每頁二十筆。

## 實測結果 · DEMO

已在 Discord 驗證 `!ping` 收發與頻道限制，並以虛構案例驗證 Gemini 的一般聊天與高風險分類。實際測試中，Bot 發出的**誘導付款或轉帳**警告已寫入 MySQL，可在 MySQL Workbench 查到一筆 `payment` 紀錄。

React 已完成建置，本機頁面與 Flask API 已驗證可載入。展示時可依序呈現 Discord 警告、MySQL 的 `payment` 查詢結果，以及 React 以同一分類篩選的列表。發布截圖前，可裁掉伺服器與頻道 ID。

## 待優化 · NEXT STEPS

| 項目 | 現況與下一步 |
|---|---|
| 判讀品質與 API 用量 | 目前一般聊天也可能送出請求。建立包含正常對話、引用案例及風險案例的標註集，量測誤報、漏報、延遲與 token 用量，再評估本地初篩。 |
| 重複警告的判定 | 目前同一使用者的不同同類事件可能被冷卻合併，重啟也會清空冷卻。可加入事件指紋並保存冷卻狀態。 |
| API 和資料庫失敗 | Gemini 逾時會略過當次判讀。Discord 發送成功後若 MySQL 寫入失敗，網頁會缺少該筆。可分別補上限流退避、寫入重試及失敗事件追蹤。 |
| 部署與權限 | 查詢頁目前供本機展示。部署前可加入登入、伺服器資料隔離及敏感文字遮罩，並定義警告資料保存期限。 |
