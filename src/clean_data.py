"""第 2 題：資料清理（只用 Python 標準函式庫）。

執行方式（在專案根目錄）：.venv\\Scripts\\python.exe -I src\\clean_data.py
原始檔只讀不寫；輸出另存到 QC/，版本號自動往上加，不覆蓋舊檔。
清理階段不刪除任何列，也不做統計插補（插補留到建模時只用訓練資料估計）。
"""
import csv
import datetime
import hashlib
import io
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "framingham.csv"
QC = ROOT / "QC"
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"

raw = DATA.read_bytes()
if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA:
    sys.exit("錯誤：原始檔的 SHA256 與紀錄不符，停止清理。")
original = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))
cols = list(original[0])
clean = [dict(r) for r in original]


def num(text):
    return None if text in ("", "NA") else float(text)


# 規則一：不可能的值改為缺值。界線刻意放得很寬，只攔截明顯的輸入錯誤
HARD_LIMITS = {
    "age": (18, 120), "cigsPerDay": (0, 100), "totChol": (50, 1000), "sysBP": (50, 300),
    "diaBP": (30, 200), "BMI": (10, 100), "heartRate": (25, 250), "glucose": (20, 1000),
}
# 規則三：篩檢門檻（與第 1 題相同），超出者保留並標記
SCREEN = {
    "age": (20, 100), "cigsPerDay": (0, 60), "totChol": (100, 400), "sysBP": (80, 220),
    "diaBP": (40, 130), "BMI": (15, 50), "heartRate": (40, 130), "glucose": (50, 300),
}

changes = []  # 逐格修改明細


def change(i, col, new, rule, reason):
    changes.append([i + 1, col, clean[i][col], new, rule, reason])
    clean[i][col] = new


for i, row in enumerate(clean):
    for col, (lo, hi) in HARD_LIMITS.items():
        v = num(row[col])
        if v is not None and not lo <= v <= hi:
            change(i, col, "NA", "R1", f"超出可能範圍 {lo}–{hi}")

# 規則二：依定義檔做確定性推定
for i, row in enumerate(clean):
    if row["BPMeds"] == "NA" and row["prevalentHyp"] == "0":
        change(i, "BPMeds", "0", "R2", "定義檔：接受治療者視為高血壓；未標記高血壓者推定未用降壓藥")

flags = []  # 保留但需留意的可疑值


def flag(i, col, kind, decision, reason):
    flags.append([i + 1, col, clean[i][col], kind, decision, reason])


for i, row in enumerate(clean):
    v = {c: num(row[c]) for c in cols}
    for col, (lo, hi) in SCREEN.items():
        if v[col] is not None and not lo <= v[col] <= hi:
            flag(i, col, f"超出篩檢門檻 {lo}–{hi}", "保留", "生理上可能出現，且沒有原始病歷可查證")
    if v["prevalentHyp"] == 0 and (v["sysBP"] >= 140 or v["diaBP"] >= 90):
        flag(i, "prevalentHyp", "標記無高血壓但血壓 ≥ 140/90", "保留",
             "定義檔未寫明判定標準，可能依其他次量測；無法確定哪一欄有誤")
    if v["prevalentHyp"] == 1 and v["sysBP"] < 140 and v["diaBP"] < 90 and v["BPMeds"] == 0:
        flag(i, "prevalentHyp", "標記高血壓但血壓 < 140/90 且未用藥", "保留", "可能依病史或其他次量測判定")
    if v["diabetes"] == 0 and v["glucose"] is not None and v["glucose"] >= 126:
        flag(i, "diabetes", "標記無糖尿病但 glucose ≥ 126", "保留", "是否空腹血糖未說明，單次數值不足以改判")
    if v["diabetes"] == 1 and v["glucose"] is not None and v["glucose"] < 100:
        flag(i, "diabetes", "標記糖尿病但 glucose < 100", "保留", "治療後血糖可能正常")
    if v["cigsPerDay"] == 9:
        flag(i, "cigsPerDay", "數值 9 異常堆積", "保留", "沒有編碼簿可證明 9 是特殊代碼")


def complete(rows):
    return sum(all(v not in ("", "NA") for v in r.values()) for r in rows)


def missing(rows, col):
    return sum(r[col] in ("", "NA") for r in rows)


version = 1
while (QC / f"framingham_clean_v{version}.csv").exists():
    version += 1
QC.mkdir(exist_ok=True)
CLEAN = QC / f"framingham_clean_v{version}.csv"
CHANGES = QC / f"逐格修改明細_v{version}.csv"
FLAGS = QC / f"可疑值保留明細_v{version}.csv"
LOG = QC / "資料修改紀錄.md"


def write_csv(path, header, rows):
    # utf-8-sig 讓 Excel 正確顯示中文；"x" 模式避免覆蓋既有檔案
    with path.open("x", encoding="utf-8-sig" if path != CLEAN else "utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


write_csv(CLEAN, cols, [[r[c] for c in cols] for r in clean])
write_csv(CHANGES, ["列號", "欄位", "原值", "新值", "規則", "理由"], changes)
write_csv(FLAGS, ["列號", "欄位", "值", "可疑類型", "處置", "理由"], flags)

kinds = {}
for _, col, _, kind, _, reason in flags:
    key = (col, kind, reason)
    kinds[key] = kinds.get(key, 0) + 1
n_rule = {r: sum(c[4] == r for c in changes) for r in ("R1", "R2")}
now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
sha_clean = hashlib.sha256(CLEAN.read_bytes()).hexdigest()

md = [f"## 版本 v{version}（{now}）", "",
      f"- 來源：`data/framingham.csv`，SHA256 `{EXPECTED_SHA}`",
      f"- 輸出：`QC/{CLEAN.name}`，SHA256 `{sha_clean}`",
      f"- 程式：`src/clean_data.py`；逐格修改明細：`QC/{CHANGES.name}`；保留的可疑值：`QC/{FLAGS.name}`",
      "- 列號從 1 起算，不含標題列。", "",
      "### 清理前後比較", "", "| 項目 | 清理前 | 清理後 |", "|---|---:|---:|",
      f"| 總列數 | {len(original)} | {len(clean)} |",
      f"| 完整列數 | {complete(original)} | {complete(clean)} |",
      f"| 含遺漏值的列數 | {len(original) - complete(original)} | {len(clean) - complete(clean)} |"]
md += [f"| {c} 遺漏筆數 | {missing(original, c)} | {missing(clean, c)} |" for c in cols if missing(original, c) or missing(clean, c)]
md += ["", "### 修改規則", "", "| 規則 | 內容 | 修改格數 |", "|---|---|---:|",
       f"| R1 | 不可能的值改為 NA（界線：{'；'.join(f'{c} {a}–{b}' for c, (a, b) in HARD_LIMITS.items())}） | {n_rule['R1']} |",
       f"| R2 | BPMeds 遺漏且 prevalentHyp = 0 時推定為 0 | {n_rule['R2']} |", "",
       "R1 的界線是本專案自訂的寬鬆界線，未經文獻查證。R2 依定義檔「接受治療者視為高血壓」推定，屬於推論而非實測值。", "",
       "### 保留的可疑值（不改值）", "", "| 欄位 | 可疑類型 | 筆數 | 保留理由 |", "|---|---|---:|---|"]
md += [f"| {c} | {k} | {n} | {why} |" for (c, k, why), n in kinds.items()]
md += ["", "### 遺漏值處理", "",
       "- 其餘遺漏值維持 NA，不在清理階段插補。插補參數應只用訓練資料估計，避免資料洩漏。",
       f"- cigsPerDay 遺漏者全部是目前吸菸者，不可補 0。",
       "- glucose 遺漏最多；直接刪除含遺漏的列會損失大量樣本，因此保留全部列。", "",
       "### 未驗證", "",
       "- 沒有原始病歷或編碼簿，保留與推定的判斷都無法回查原始紀錄。",
       "- 140/90、126 mg/dL 切點未查證定義檔以外的來源。", "", ""]

new_file = not LOG.exists()
with LOG.open("a", encoding="utf-8") as fh:
    fh.write(("# 資料修改紀錄\n\n" if new_file else "") + "\n".join(md))

if hashlib.sha256(DATA.read_bytes()).hexdigest() != EXPECTED_SHA:
    sys.exit("錯誤：原始檔在執行期間被更動。")
print(f"已產生版本 v{version}")
print(f"修改格數：{len(changes)}（R1 {n_rule['R1']}、R2 {n_rule['R2']}）")
print(f"保留並標記的可疑值：{len(flags)} 筆")
print(f"完整列數：清理前 {complete(original)}，清理後 {complete(clean)}")
print("原始檔核對：未更動")
