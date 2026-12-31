# CLAUDE.md

生物資訊學期末作業：分析 Framingham 心臟研究教學資料，從描述性統計到預測模型。
結果變項為 `TenYearCHD`（10 年冠心病風險，1 = 是、0 = 否）。

## 不改原始資料

- `data/framingham.csv` 是原始檔，**不可修改、覆寫、改名或刪除**，只能讀取。
- 清理或衍生的資料一律另存新檔（例如放在 `outputs/`）。
- 每題結束前核對 SHA256，必須等於：
  `2C0E57DC0361B420BECF1FACEC0A054AF06C420EAE0AE2FAF0FDC8591FADB018`
  （PowerShell：`(Get-FileHash data\framingham.csv -Algorithm SHA256).Hash`）

## 留紀錄

- 每題完成後，在 `logs/執行紀錄.md` **附加**一筆紀錄（不改寫舊紀錄），然後 commit。
- 紀錄內容：日期時間、題號與任務、做了什麼、核對結果、未驗證事項。

## 核對與誠實

- 回報的數字與說法要自己核對過；沒驗證的事寫「未驗證」，不可編造。

## 語言

- 程式註解與輸出訊息使用繁體中文。

## 作業要求

- 第 3 題必須使用 `autoresearch`。
- 整個專案與網頁報告都必須 push 到 GitHub（第 5 題）。

## 環境

- 使用 Python，虛擬環境在 `.venv/`：`.\.venv\Scripts\python.exe`
- 套件清單 `requirements.txt`（Python 3.10；只列已確認可匯入的套件）。`statsmodels`、`matplotlib` 仍被 Smart App Control 封鎖。
- 不可關閉或繞過系統安全設定。
- 原始檔只用 CR 換行。
- `.env` 與任何金鑰、密碼不可進版控。

## 資料夾

| 路徑 | 用途 |
|---|---|
| `data/` | 原始資料（唯讀） |
| `src/` | 分析程式 |
| `outputs/` | 圖表、表格、衍生資料 |
| `logs/` | 執行紀錄 |
