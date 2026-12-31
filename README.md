# Framingham 十年冠心病風險預測

生物資訊學期末專案：從描述性統計、資料清理到預測模型。

## 報告位置

| 內容 | 線上（GitHub Pages） | repo 內檔案 |
|---|---|---|
| **最終互動網頁報告** | <https://manymany1014.github.io/framingham-chd/> | `outputs/最終報告_v1.html` |
| 描述性統計報告 | <https://manymany1014.github.io/framingham-chd/descriptive.html> | `outputs/描述性統計報告_v1.html` |
| 資料問題說明 | | `outputs/資料問題說明_v1.md` |
| 資料修改紀錄與明細 | | `QC/` |
| 模型結果與簡答 | | `q3/結果與簡答.md` |
| autoresearch 各輪紀錄 | | `autoresearch/loop-261231-q3/results.tsv` |
| 執行紀錄 | | `logs/執行紀錄.md` |

## 資料來源

- Framingham 心臟研究教學資料，4,240 筆 × 16 欄：`data/framingham.csv`（原始檔，不修改，只用 CR 換行）
- 下載自 <https://raw.githubusercontent.com/GauravPadawe/Framingham-Heart-Study/43cda49873de043c4f155e7cde17d6be9a196d0a/framingham.csv>
- SHA256：`2C0E57DC0361B420BECF1FACEC0A054AF06C420EAE0AE2FAF0FDC8591FADB018`
- 欄位定義：<https://pengdsci.github.io/datasets/FraminghamHeartStudy/FraminghamHeartStudy-description.pdf>
- 結果變項：`TenYearCHD`（10 年冠心病風險，1 = 是、0 = 否）

## 主要結果

- `TenYearCHD` = 1 有 644 筆（15.2%）；含遺漏值的列有 582 筆。
- 清理只改 31 格（`BPMeds` 依定義檔推定為 0），完整列數 3,658 → 3,687。
- 5-fold CV AUC：logistic regression 基準 0.7362，8 輪後最終模型 0.7387。增幅小於 fold 間標準差，不能說明顯優於基準。
- **test set AUC = 0.697（95% CI 0.647–0.744）**，848 筆（事件 129），只跑一次。

## 重跑指令

環境：Windows、Python 3.10、Node.js（核對程式用，需支援內建 `WebSocket`）、Microsoft Edge（報告核對用）。在專案根目錄用 PowerShell 執行：

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 第 1 題：描述性統計報告（另存新版本）
.\.venv\Scripts\python.exe -I src\make_report.py
node src/check_report.mjs outputs/描述性統計報告_v1.html

# 第 2 題：清理（另存新版本）與逐格核對
.\.venv\Scripts\python.exe -I src\clean_data.py
node src/check_clean.mjs 1

# 第 3 題：防護檢查與最終模型的 CV AUC
.\.venv\Scripts\python.exe -I q3\guard.py
.\.venv\Scripts\python.exe -I q3\evaluate.py

# 第 4 題：最終報告（另存新版本）與核對
.\.venv\Scripts\python.exe -I src\make_final_report.py
node src/check_final.mjs outputs/最終報告_v1.html

# 第 5 題：核對 GitHub 上的檔案與報告連結
node src/check_online.mjs
```

注意：

- `q3/split_data.py` 與 `q3/final_test.py` 不需要重跑。切分檔已存在時不會覆蓋；test set 只能跑一次，`final_test.py` 在結果檔存在時會拒絕執行。
- 最終模型的 liblinear 沒有設定亂數種子，重跑的 CV AUC 會有約 0.00001 的差異。

## 分支與標籤

- `main`：完整成果
- `q3-model`：autoresearch 實驗分支，保留每輪的 `experiment:` 與 `Revert` commit
- `task1`：專案初始化時的標籤

## 限制

- 第 1、2 題的統計與清理判斷是在切分 test set 前用全部資料做的。
- 超出範圍門檻與 140/90、126 mg/dL 切點未查文獻。
- 基準模型沒有在 test set 評估；沒有評估校準度，也沒有外部驗證。

## 資料夾

| 路徑 | 內容 |
|---|---|
| `data/` | 原始資料 |
| `src/` | 分析、清理、報告與核對程式 |
| `q3/` | 資料切分、評分程式、模型、test 結果 |
| `QC/` | 清理後資料與修改紀錄 |
| `outputs/` | 報告與操作截圖 |
| `docs/` | GitHub Pages 用的報告副本 |

開發過程使用 Claude Code。
