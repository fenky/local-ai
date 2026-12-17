# ONLINE_AI — 免費 AI API 本地控制台

本地運行的前後端系統，集中管理與測試「免費線上 AI API」（資料來自 [awesome-free-ai-apis](https://github.com/RitOnchain/awesome-free-ai-apis) 的免信用卡永久免費層）。

## 功能

| 頁面 | 功能 |
|---|---|
| 主控台 `/dashboard` | 供應商狀態總覽、可用/待設定統計 |
| 供應商 `/providers` | API key 管理（本地儲存、遮罩顯示）、一鍵測試連線 |
| 模型型錄 `/models` | 預載免費模型清單，可搜尋、按類型篩選 |
| Chat 測試 `/playground` | 選供應商+模型對話、SSE 串流、自動容錯（failover） |
| 系統 `/system` | Failover 優先順序調整、使用說明 |

## 快速開始

```text
# 方式一：雙擊「啟動ONLINE_AI.vbs」（推薦，完全無終端機視窗）
#   自動建置前端＋啟動後端＋開瀏覽器；後端以無頭程序常駐，
#   關掉任何視窗都不會影響服務。停止則雙擊「關閉ONLINE_AI.vbs」。

# 方式二：在 PowerShell 執行（會有一個終端機視窗，關掉不影響服務）
.\start.ps1
.\stop.ps1

# 方式三：手動
cd frontend && npm install && npm run build
cd ..\backend && ..\venv\Scripts\pip install -r requirements.txt
..\venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8700
# 開啟 http://127.0.0.1:8700
```

## 使用流程

1. 免費申請 API key（全部免信用卡）：
   - Google AI Studio → https://aistudio.google.com/apikey
   - Groq → https://console.groq.com/keys
   - OpenRouter → https://openrouter.ai/keys
2. 到「供應商」頁面貼上 key → 點「測試連線」確認
3. 到「Chat 測試」開始對話
4. **完全免 key 測試**：BlockRun（預載，不需任何設定）

## 接入 IDE（OpenAI 相容端點）

本服務同時暴露 OpenAI 相容 API，任何支援自訂 base URL 的工具都能接入：

- **Base URL**：`http://127.0.0.1:8700/v1`
- **API Key**：隨便填（如 `sk-any`），金鑰由後端管理，不會外洩給工具
- **Model**：`{供應商id}/{模型id}`，例如 `blockrun/nvidia/nemotron-3.5-lightning`；或 `auto`（依 failover 順序自動選一家）
- `GET /v1/models` 可列出全部可用模型

### 各工具設定範例

| 工具 | 設定方式 |
|---|---|
| Cline / Roo Code | API Provider 選 "OpenAI Compatible"，Base URL `http://127.0.0.1:8700/v1`，Key 填 `sk-any`，Model 填 `auto` 或指定 |
| Continue | `config.yaml` 加 provider：`apiBase: http://127.0.0.1:8700/v1`、`apiKey: sk-any`、`model: blockrun/nvidia/nemotron-3.5-lightning` |
| Cursor | Settings → Models → Override OpenAI Base URL `http://127.0.0.1:8700/v1`，Key `sk-any` |
| 任何 OpenAI SDK 腳本 | `OpenAI(base_url="http://127.0.0.1:8700/v1", api_key="sk-any")` |

注意：Claude Code 原生講 Anthropic Messages API（`/v1/messages`），目前本服務仅提供 OpenAI 格式；如需接入可再新增 Anthropic 相容端點。

## 技術架構（AI 接手說明）

```text
ONLINE_AI/
├── backend/
│   ├── main.py          # FastAPI 進入點；掛載 router 與 frontend/dist 靜態檔
│   ├── router.py        # 總路由（集中 import api/* 模組）
│   ├── storage.py       # JSON 儲存層（keys.json / settings.json / 型錄）
│   └── api/
│       ├── providers.py # 供應商列表、key CRUD、測試連線
│       ├── models.py    # 模型型錄查詢（type/provider/q 篩選）
│       ├── chat.py      # Chat 中轉：SSE 串流、failover 自動容錯
│       └── system.py    # 健康檢查、failover 順序設定
├── frontend/
│   └── src/
│       ├── App.vue              # 外層骨架（僅導覽列）
│       ├── router/index.js      # 總路由（5 個分頁）
│       ├── styles/tokens.css    # 全站唯一 token（來源 design-system/）
│       └── pages/               # 每分頁獨立檔案
├── data/
│   ├── free_providers.json  # 預載供應商型錄（12 家免卡供應商）
│   ├── keys.json            # 使用者 key（不進版控）
│   └── settings.json        # failover 順序等設定
└── design-system/online_ai/ # 設計系統（深色主控台風格）
```

### API 契約

| Method | Path | 說明 |
|---|---|---|
| GET | `/api/providers` | 供應商列表（含 key 狀態遮罩） |
| GET/PUT | `/api/providers/{id}`、`/api/providers/{id}/key` | 供應商詳情、key 設定 |
| POST | `/api/providers/{id}/test` | 測試連線（最小 chat completion） |
| GET | `/api/models?type=&provider=&q=` | 模型型錄查詢 |
| POST | `/api/chat` | 聊天中轉（stream=true 回 SSE；failover=true 自動換家） |
| GET | `/api/system/health`、`/api/system/settings` | 健康檢查、設定 |

### 開發慣例

- 後端全非同步（httpx.AsyncClient）；key 永不回傳明文
- 新增供应商：編輯 `data/free_providers.json` 一筆即可
- 樣式一律走 `tokens.css` 變數，不得硬編碼色碼
- 修改紀錄見 `MD/yyyy-mm-dd-修改紀錄.md`

## 注意事項

- 免費層規則變動頻繁，限額以供應商官方頁面為準
- Cloudflare Workers AI 需在 `.env` 或環境變數設定 `CLOUDFLARE_ACCOUNT_ID`
- key 存於 `data/keys.json`，已排除於 git 版控
