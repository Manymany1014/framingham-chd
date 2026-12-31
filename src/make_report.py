"""第 1 題：產生互動式描述性統計報告（只用 Python 標準函式庫）。

執行方式（在專案根目錄）：.venv\\Scripts\\python.exe -I src\\make_report.py
每次執行都另存新版本（v1、v2……），不覆蓋舊檔；原始資料只讀不寫。
"""
import collections
import csv
import datetime
import hashlib
import io
import json
import pathlib
import statistics
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "framingham.csv"
OUT = ROOT / "outputs"
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"
SOURCE = ("https://raw.githubusercontent.com/GauravPadawe/Framingham-Heart-Study/"
          "43cda49873de043c4f155e7cde17d6be9a196d0a/framingham.csv")

raw = DATA.read_bytes()
sha = hashlib.sha256(raw).hexdigest()
if sha != EXPECTED_SHA:
    sys.exit("錯誤：原始檔的 SHA256 與紀錄不符，停止產生報告。")
rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))
cols = list(rows[0])
N = len(rows)


def num(text):
    """空白與 NA 視為遺漏。"""
    return None if text in ("", "NA") else float(text)


data = [{k: num(r[k]) for k in cols} for r in rows]

# 欄位：(中文名稱, 單位或編碼, 類型, 直方圖組距)
META = {
    "male": ("性別", "1 = 男（依欄名推定）", "cat", None),
    "age": ("年齡", "歲", "num", 2),
    "education": ("教育程度", "1 高中肄業／2 高中或 GED／3 大學肄業或職校／4 大學", "cat", None),
    "currentSmoker": ("目前吸菸", "0/1", "cat", None),
    "cigsPerDay": ("每日吸菸支數", "支", "num", 5),
    "BPMeds": ("使用降血壓藥", "0/1", "cat", None),
    "prevalentStroke": ("中風病史", "0/1", "cat", None),
    "prevalentHyp": ("高血壓", "0/1", "cat", None),
    "diabetes": ("糖尿病", "0/1", "cat", None),
    "totChol": ("總膽固醇", "mg/dL", "num", 20),
    "sysBP": ("收縮壓", "mmHg", "num", 10),
    "diaBP": ("舒張壓", "mmHg", "num", 5),
    "BMI": ("身體質量指數", "kg/m²", "num", 2),
    "heartRate": ("心率", "次/分", "num", 5),
    "glucose": ("血糖", "mg/dL", "num", 10),
    "TenYearCHD": ("10 年冠心病", "1 = 是、0 = 否", "cat", None),
}

# 篩檢門檻為本報告自訂，欄位定義檔沒有提供合理範圍
RANGES = {
    "age": (20, 100), "cigsPerDay": (0, 60), "totChol": (100, 400), "sysBP": (80, 220),
    "diaBP": (40, 130), "BMI": (15, 50), "heartRate": (40, 130), "glucose": (50, 300),
}

GROUPS = {"all": data,
          "0": [r for r in data if r["TenYearCHD"] == 0],
          "1": [r for r in data if r["TenYearCHD"] == 1]}


def summarize(subset, col):
    vals = sorted(r[col] for r in subset if r[col] is not None)
    out = {"n": len(vals), "miss": len(subset) - len(vals)}
    if META[col][2] == "num":
        q1, med, q3 = statistics.quantiles(vals, n=4, method="inclusive")
        out.update(mean=statistics.fmean(vals), sd=statistics.stdev(vals),
                   min=vals[0], q1=q1, med=med, q3=q3, max=vals[-1])
    else:
        count = collections.Counter(vals)
        out["levels"] = {str(int(k)): count[k] for k in sorted(count)}
    return out


summary = {g: {c: summarize(s, c) for c in cols} for g, s in GROUPS.items()}
missing = [{"col": c, **{g: summary[g][c]["miss"] for g in GROUPS}} for c in cols]
rows_with_missing = sum(any(v is None for v in r.values()) for r in data)


def issue(title, cond, note, show):
    hit = [i for i, r in enumerate(data) if cond(r)]
    return {"title": title, "note": note, "n": len(hit),
            "chd": int(sum(data[i]["TenYearCHD"] for i in hit)),
            "cols": show,
            "rows": [[i + 1] + [rows[i][c] for c in show] for i in hit]}


def has(r, *keys):
    return all(r[k] is not None for k in keys)


out_of_range = [
    issue(f"{c} 超出 {lo}–{hi}",
          lambda r, c=c, lo=lo, hi=hi: has(r, c) and not lo <= r[c] <= hi,
          "超出自訂篩檢門檻，需查核原始紀錄；不代表一定錯誤。", [c, "age", "male", "TenYearCHD"])
    for c, (lo, hi) in RANGES.items()
]

conflicts = [
    issue("currentSmoker 與 cigsPerDay 矛盾",
          lambda r: has(r, "cigsPerDay") and (r["currentSmoker"] == 1) != (r["cigsPerDay"] > 0),
          "不吸菸卻有支數，或吸菸卻為 0 支。", ["currentSmoker", "cigsPerDay"]),
    issue("舒張壓大於或等於收縮壓",
          lambda r: r["diaBP"] >= r["sysBP"], "生理上不合理。", ["sysBP", "diaBP"]),
    issue("prevalentHyp = 0，但血壓 ≥ 140/90",
          lambda r: r["prevalentHyp"] == 0 and (r["sysBP"] >= 140 or r["diaBP"] >= 90),
          "140/90 是本報告採用的外部門檻；定義檔沒有寫清楚高血壓的判定標準。",
          ["prevalentHyp", "sysBP", "diaBP", "BPMeds"]),
    issue("prevalentHyp = 1，但血壓 < 140/90 且未用藥",
          lambda r: r["prevalentHyp"] == 1 and r["sysBP"] < 140 and r["diaBP"] < 90 and r["BPMeds"] == 0,
          "可能依其他次量測或病史判定，原因未驗證。", ["prevalentHyp", "sysBP", "diaBP", "BPMeds"]),
    issue("BPMeds = 1，但 prevalentHyp = 0",
          lambda r: r["BPMeds"] == 1 and r["prevalentHyp"] == 0,
          "定義檔指出接受治療者視為高血壓。", ["BPMeds", "prevalentHyp"]),
    issue("diabetes = 0，但 glucose ≥ 126",
          lambda r: r["diabetes"] == 0 and has(r, "glucose") and r["glucose"] >= 126,
          "126 mg/dL 是空腹血糖的常用切點；本資料是否空腹未說明，不能直接認定為錯誤。",
          ["diabetes", "glucose"]),
    issue("diabetes = 1，但 glucose < 100",
          lambda r: r["diabetes"] == 1 and has(r, "glucose") and r["glucose"] < 100,
          "可能為治療後血糖受控，未必錯誤。", ["diabetes", "glucose"]),
]

# 可能的特殊代碼與數值堆積：列出目標值與前後值的筆數供判斷
codes = []
for col, target in [("sysBP", 99), ("diaBP", 99), ("heartRate", 99), ("glucose", 99), ("cigsPerDay", 9)]:
    count = collections.Counter(r[col] for r in data)
    codes.append({"col": col, "target": target,
                  "near": [[v, count[v]] for v in range(target - 2, target + 3)]})
zero_cols = {c: sum(r[c] == 0 for r in data) for c in ("totChol", "sysBP", "diaBP", "BMI", "heartRate", "glucose")}
negatives = sum(v is not None and v < 0 for r in data for v in r.values())
duplicates = N - len({tuple(r.values()) for r in rows})
tokens = collections.Counter(v for r in rows for v in r.values() if v in ("", "NA"))
cigs_miss_smokers = sum(r["cigsPerDay"] is None and r["currentSmoker"] == 1 for r in data)

# 決定版本號：已存在就往上加
version = 1
while (OUT / f"描述性統計報告_v{version}.html").exists() or (OUT / f"資料問題說明_v{version}.md").exists():
    version += 1
now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def pct(k, total=N):
    return f"{k / total * 100:.1f}%"


miss = {c: summary["all"][c]["miss"] for c in cols}
chd1 = len(GROUPS["1"])
by_title = {i["title"]: i["n"] for i in conflicts}
extreme = "、".join(f"{i['title']}：{i['n']} 筆" for i in out_of_range if i["n"])

findings = [
    f"遺漏值：全部以文字 NA 表示（{tokens['NA']} 格，空白 {tokens['']} 格）。{rows_with_missing} 筆（{pct(rows_with_missing)}）至少一欄遺漏；"
    f"glucose 最多（{miss['glucose']} 筆，{pct(miss['glucose'])}），其次 education {miss['education']}、BPMeds {miss['BPMeds']}、"
    f"totChol {miss['totChol']}、cigsPerDay {miss['cigsPerDay']}、BMI {miss['BMI']}、heartRate {miss['heartRate']} 筆。"
    "若直接刪除含遺漏的列，會損失約七分之一的樣本。",
    f"cigsPerDay 遺漏的 {miss['cigsPerDay']} 筆中，有 {cigs_miss_smokers} 筆是目前吸菸者，因此不能用 0 補值。",
    f"特殊代碼：沒有發現負值（{negatives} 格），血壓、膽固醇、BMI、心率、血糖也沒有 0。99 出現在數個欄位，但前後數值同樣有資料，"
    "沒有證據顯示它是遺漏代碼（依分布判斷，原始編碼簿未取得）。",
    "數值堆積：cigsPerDay = 9 的筆數遠多於 8 和 11；heartRate 明顯集中在部分整數。前者原因未驗證，後者可能是量測或記錄時的取整習慣（推測）。",
    f"超出自訂範圍（需查核，不代表錯誤）：{extreme}。",
    f"欄位矛盾：吸菸狀態與支數矛盾 {by_title['currentSmoker 與 cigsPerDay 矛盾']} 筆；舒張壓 ≥ 收縮壓 {by_title['舒張壓大於或等於收縮壓']} 筆；"
    f"用降壓藥卻未標記高血壓 {by_title['BPMeds = 1，但 prevalentHyp = 0']} 筆。",
    f"需留意：prevalentHyp = 0 但血壓 ≥ 140/90 有 {by_title['prevalentHyp = 0，但血壓 ≥ 140/90']} 筆；"
    f"prevalentHyp = 1 但血壓正常且未用藥有 {by_title['prevalentHyp = 1，但血壓 < 140/90 且未用藥']} 筆；"
    f"diabetes = 0 但 glucose ≥ 126 有 {by_title['diabetes = 0，但 glucose ≥ 126']} 筆；"
    f"diabetes = 1 但 glucose < 100 有 {by_title['diabetes = 1，但 glucose < 100']} 筆。",
    f"類別不平衡：TenYearCHD = 1 只有 {chd1} 筆（{pct(chd1)}）。完全重複的列有 {duplicates} 筆。",
    "定義不足：male 的編碼、多數 0/1 欄位的意義、血糖是否空腹、高血壓與糖尿病的判定標準、TenYearCHD = 0 者是否追蹤滿 10 年，定義檔都沒有說清楚（未驗證）。",
]

payload = {
    "n": N, "ncol": len(cols), "chd1": chd1, "rowsMissing": rows_with_missing, "duplicates": duplicates,
    "meta": {c: {"name": m[0], "unit": m[1], "type": m[2], "bin": m[3]} for c, m in META.items()},
    "cols": cols, "summary": summary, "missing": missing,
    "range": out_of_range, "conflicts": conflicts, "codes": codes, "zeros": zero_cols,
    "findings": findings,
    "values": {g: {c: [r[c] for r in s if r[c] is not None] for c in cols} for g, s in GROUPS.items() if g != "all"},
}
info = f"版本 v{version}｜產生時間 {now}｜資料 data/framingham.csv（{N} 筆 × {len(cols)} 欄）"
template = (ROOT / "src" / "report_template.html").read_text(encoding="utf-8")
html = (template.replace("__INFO__", info).replace("__SHA__", sha).replace("__SOURCE__", SOURCE)
        .replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")))

OUT.mkdir(exist_ok=True)
report = OUT / f"描述性統計報告_v{version}.html"
with report.open("x", encoding="utf-8") as fh:
    fh.write(html)
note = OUT / f"資料問題說明_v{version}.md"
with note.open("x", encoding="utf-8") as fh:
    fh.write(f"# 資料問題說明\n\n{info}\n\nSHA256：`{sha}`\n\n" + "".join(f"{i}. {t}\n" for i, t in enumerate(findings, 1)))

if hashlib.sha256(DATA.read_bytes()).hexdigest() != EXPECTED_SHA:
    sys.exit("錯誤：原始檔在執行期間被更動。")
print(f"已產生：{report.relative_to(ROOT)}")
print(f"已產生：{note.relative_to(ROOT)}")
print("原始檔核對：未更動")
for t in findings:
    print("-", t)
