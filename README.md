# Discord AI 防詐警示系統

## 第三階段 · 警示紀錄與查詢頁面

Discord 警告成功發送後，Bot 將警告 ID、原訊息定位、風險分類與 UTC 時間寫入 MySQL。Flask 讀取紀錄，React 頁面提供分類篩選、分頁、重新整理及原訊息連結。資料庫只保存警示中繼資料。若寫入失敗，Bot 會記錄錯誤，該次警告可能缺少網頁紀錄。

### 本機啟動

在 `.env` 設定 MySQL 連線，欄位見 `.env.example`。可以用既有的 MySQL 8.4，先建立資料庫與有建立資料表、查詢及寫入資料權限的使用者。若已安裝 Docker，可填寫 `MYSQL_PASSWORD` 後使用 `docker compose up -d mysql`，等待 MySQL 就緒。

在專案根目錄執行下列指令，前端建置需要 Node.js 20.19+ 或 22.12+ 的受支援版本。

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app scam_alert_bot.dashboard init-db
npm --prefix dashboard ci
npm --prefix dashboard run build
.\.venv\Scripts\python.exe -m flask --app scam_alert_bot.dashboard run --host 127.0.0.1
```

開啟 [本機警示頁面](http://127.0.0.1:5000/)，另開終端機啟動 Bot。Bot 發出警告後，點「重新整理」查看新紀錄。這個查詢服務供本機展示使用，公開部署前需要加上身分驗證與存取控制。

這台電腦已備妥專案專用的 MySQL，連接埠是 `33317`，連線設定已寫入本機 `.env`。若資料庫停止，可從 `outputs` 執行下列指令重啟，並保持該視窗開啟。程式和資料位在同層的 `work` 下。

```powershell
$mysql = (Resolve-Path '../work/mysql-8.4.13-winx64').Path
$data = (Resolve-Path '../work/mysql-data').Path
& "$mysql/bin/mysqld.exe" --no-defaults "--basedir=$mysql" "--datadir=$data" --port=33317 --bind-address=127.0.0.1 --mysqlx=OFF --console
```

- `GET /api/alerts?page=1` 依警告時間降冪分頁，每頁二十筆。可加上 `category=credentials` 篩選。
- `GET /api/categories` 回傳可用分類與顯示名稱。

## 第二階段 · 自動判讀與警告

在本機 `.env` 補上 `LLM_API_KEY` 和 `LLM_MODEL`，模型名稱請使用你的 API 供應商提供且支援 Chat Completions JSON 模式的模型。預設使用 OpenAI 的 Chat Completions 網址。若使用其他相容供應商，請設定 `LLM_CHAT_COMPLETIONS_URL` 為供應商的完整 HTTPS 端點。兩欄都留空時可繼續用 `!ping` 驗證 Discord 收發。 [Chat Completions API 文件](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)

啟動方式與第一階段相同。終端機顯示「AI 風險判讀：已啟用」後，可以在測試頻道直接傳送文字進行驗收。

| 操作 | 預期結果 |
| --- | --- |
| 傳送「今天下班要買晚餐」 | 無警告 |
| 傳送虛構情境「我是客服，你的帳號即將停用。請立刻把手機收到的驗證碼回傳給我」 | 模型若分類為高風險，Bot 回覆防詐提醒 |
| 同一使用者在五分鐘內重貼相同案例 | 相同風險分類最多警告一次 |
| 到另一個頻道傳送案例 | 無警告 |

Discord → 頻道及作者篩選 → 最新訊息與最近最多八則聊天文字 → LLM API → 檢查分類 → 冷卻檢查 → Discord 警告。聊天脈絡依最近收訊順序保留，不設時間上限。送出的資料包含訊息文字與每次請求內的說話者代號。請使用虛構測試文字，聊天正文會傳至設定的供應商。

警告採固定文案。同一使用者與風險分類在警告成功後有五分鐘冷卻，同期間的同類事件也可能被合併。脈絡與冷卻存在程序記憶體，重啟後清空。API 錯誤或無法辨識的回應會略過該次警告。

## 第一階段 · Discord 收發

這個階段驗證 Discord Bot 上線與訊息收發。指定測試頻道內，真人輸入 `!ping` 時，Bot 會回覆一次 `Pong！Bot 已收到測試訊息。`。一般訊息只會在終端機記錄訊息 ID。

## 1. Python 專案結構

| 位置 | 用途 |
| --- | --- |
| `scam_alert_bot/__main__.py` | 啟動入口，讀取設定並啟動 Discord 客戶端 |
| `scam_alert_bot/config.py` | 載入專案根目錄的 `.env` 並驗證必填設定 |
| `scam_alert_bot/client.py` | 處理連線就緒事件、篩選訊息並回覆測試指令 |
| `requirements.txt` | 指定已安裝驗證的兩個直接依賴版本 |

## 2. 虛擬環境與套件

本機已建立 `.venv` 並裝好套件，可直接使用第 6 步的啟動指令。在另一台 Windows 電腦重建時，使用已安裝 Python 3.12 的 PowerShell，於專案根目錄執行下列指令。Python 將套件安裝在專案的 `.venv`，啟動時也從該環境載入套件。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Discord 連線

`discord.py` 使用 Bot Token 向 Discord 驗證身分，透過 Discord Gateway 接收伺服器新訊息事件。程式已啟用 `message_content`，搭配你在 Developer Portal 啟用的 Message Content Intent 讀取文字。回覆使用 Discord HTTP API。 [discord.py 事件文件](https://discordpy.readthedocs.io/en/stable/api.html#discord.on_message)

## 4. 私人設定與 Git

在專案根目錄的 `.env` 填入 `DISCORD_BOT_TOKEN` 和 `DISCORD_TEST_CHANNEL_ID`。頻道 ID 可在 Discord 啟用開發者模式後，右鍵點擊測試文字頻道並選擇「複製頻道 ID」。缺少 Token 或頻道 ID 不合法時，程式會在連線前停止。

`python-dotenv` 將設定讀入程序環境，已有的系統環境變數優先。Token 只供登入使用。Git 透過 `.gitignore` 排除 `.env` 和 `.venv`，可提交空白的 `.env.example` 作為設定範本。 [python-dotenv 文件](https://pypi.org/project/python-dotenv/)

## 5. 限定測試頻道

程式收到事件後先比對頻道 ID，再讀取文字內容。要讓 Discord 也只投遞測試頻道的訊息，請將 Bot 的「檢視頻道」有效權限限制在該文字頻道。測試頻道允許「檢視頻道」、「傳送訊息」及「讀取訊息歷史」，最後一項供引用原訊息的回覆使用。確認 Bot 沒有可繞過頻道限制的「管理員」權限。 [Discord 權限文件](https://docs.discord.com/developers/topics/permissions)

## 6. 實際上線與收發驗收

填好 `.env` 後，在專案根目錄執行以下指令。

```powershell
.\.venv\Scripts\python.exe -m scam_alert_bot
```

| 操作 | 預期結果 |
| --- | --- |
| 啟動程式 | 終端機出現「Bot 已上線」 |
| 真人在測試頻道傳一般文字 | 終端機出現訊息 ID，Discord 頻道保持安靜 |
| 真人在測試頻道傳 `!ping` | Bot 在原訊息下方回覆一次 |
| 在其他頻道、討論串或私訊傳 `!ping` | 無回覆 |
| Bot 發出測試回覆 | 無後續回覆 |

事件流向為 Discord → Gateway → 頻道與作者檢查 → 比對 `!ping` → Discord HTTP API → 原頻道。測試完可按 Ctrl+C 停止。

## 7. 防止 Bot 自我回覆

程式在比對 `!ping` 前檢查 `message.author.bot` 與 `message.webhook_id`，會略過本 Bot、其他 Bot 和 webhook 發出的訊息。
