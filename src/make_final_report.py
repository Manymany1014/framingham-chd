"""第 4 題：把前三題的輸出整理成互動網頁報告。

執行方式（專案根目錄，src/ 與 q3/ 需先 commit）：
    .venv\\Scripts\\python.exe -I src\\make_final_report.py [GitHub repo 網址]
數字一律讀自前三題的輸出檔；各輪 fold 分數用當輪 commit 的 model.py 在訓練資料上重算。
test set 不重跑，只讀 q3/test_result.json 與 q3/test_predictions.csv。
"""
import collections
import csv
import datetime
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = (sys.argv[1] if len(sys.argv) > 1 else "https://github.com/Manymany1014/framingham-chd").rstrip("/")


def git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


if git("status", "--porcelain", "--", "src", "q3").strip():
    sys.exit("錯誤：src/ 或 q3/ 有尚未 commit 的變更，行號連結會對不上。")
SHA = git("rev-parse", "HEAD").strip()


def code(path, start, end, what):
    """在 HEAD 版本中找出起訖行，回傳連結與程式片段。"""
    lines = git("show", f"{SHA}:{path}").splitlines()
    a = next(i for i, s in enumerate(lines) if start in s)
    b = next(i for i in range(a, len(lines)) if end in lines[i])
    return {"path": path, "a": a + 1, "b": b + 1, "what": what, "start": start,
            "url": f"{REPO}/blob/{SHA}/{urllib.parse.quote(path)}#L{a + 1}-L{b + 1}",
            "snippet": "\n".join(lines[a:b + 1])}


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# 一、資料檢視：直接沿用第 1 題報告內嵌的數據
q1_html = (ROOT / "outputs" / "描述性統計報告_v1.html").read_text(encoding="utf-8")
q1 = json.loads(re.search(r'<script type="application/json" id="payload">(.*?)</script>', q1_html, re.S).group(1))

# 二、清理前後
raw = read_csv("data/framingham.csv")
clean = read_csv("QC/framingham_clean_v1.csv")
changes = read_csv("QC/逐格修改明細_v1.csv")
flags = read_csv("QC/可疑值保留明細_v1.csv")


def n_missing(rows, col):
    return sum(r[col] in ("", "NA") for r in rows)


def n_complete(rows):
    return sum(all(v not in ("", "NA") for v in r.values()) for r in rows)


cleaning = {
    "columns": [{"col": c, "before": n_missing(raw, c), "after": n_missing(clean, c)}
                for c in raw[0] if n_missing(raw, c)],
    "rows": len(raw), "completeBefore": n_complete(raw), "completeAfter": n_complete(clean),
    "changes": len(changes),
    "flags": collections.Counter(f"{r['欄位']}｜{r['可疑類型']}" for r in flags).most_common(),
}

# 三、autoresearch 各輪
tsv = (ROOT / "autoresearch" / "loop-261231-q3" / "results.tsv").read_text(encoding="utf-8").splitlines()[2:]
rounds = []
for line in tsv:
    it, _, commit, metric, delta, _, _, status, desc = line.split("\t")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for name, rev in (("evaluate.py", SHA), ("train.csv", SHA), ("model.py", commit)):
            (tmp / name).write_text(git("show", f"{rev}:q3/{name}"), encoding="utf-8")
        out = subprocess.run([sys.executable, "-I", str(tmp / "evaluate.py")], check=True,
                             capture_output=True, text=True, encoding="utf-8").stdout.strip().splitlines()
    if abs(float(out[-1]) - float(metric)) > 1e-4:  # liblinear 未設亂數種子，重算有微小差異
        sys.exit(f"錯誤：第 {it} 輪重算 {out[-1]} 與紀錄 {metric} 不一致。")
    folds = [float(x) for x in re.findall(r"0\.\d{4}", out[-2].split("｜")[0])]
    sd = float(out[-2].split("標準差 ")[1])
    rounds.append({"it": int(it), "commit": commit, "url": f"{REPO}/blob/{git('rev-parse', commit).strip()}/q3/model.py",
                   "auc": float(metric), "delta": float(delta), "status": status, "desc": desc, "folds": folds, "sd": sd})
    print(f"第 {it} 輪：紀錄 {metric}，重算 {out[-1]}")

# 四、test 結果
test = json.loads((ROOT / "q3" / "test_result.json").read_text(encoding="utf-8"))
pred = [(int(r["y"]), float(r["prob"])) for r in read_csv("q3/test_predictions.csv")]
pos = sum(y for y, _ in pred)
neg = len(pred) - pos
roc, tp, fp, area = [[0, 0, None]], 0, 0, 0.0
for threshold in sorted({p for _, p in pred}, reverse=True):
    tp += sum(y == 1 for y, p in pred if p == threshold)
    fp += sum(y == 0 for y, p in pred if p == threshold)
    point = [fp / neg, tp / pos, threshold]
    area += (point[0] - roc[-1][0]) * (point[1] + roc[-1][1]) / 2
    roc.append(point)
if abs(area - test["test_auc"]) > 1e-9:
    sys.exit("錯誤：ROC 面積與 test_result.json 不一致。")

T = "src/final_template.html"
M = "src/make_final_report.py"


def draw(name, what="本圖的繪圖程式"):
    return code(T, f"/* 圖：{name} */", f"/* 結束：{name} */", what)


figures = {
    "outcome": [code("src/make_report.py", "def summarize(", "return out", "統計各組人數"), draw("outcome")],
    "missing": [code("src/make_report.py", "summary = {g:", "rows_with_missing =", "計算各欄遺漏筆數"), draw("missing")],
    "dist": [code("src/make_report.py", "GROUPS = {", '"1": [r for r in data', "依 TenYearCHD 分組"), draw("dist")],
    "issues": [code("src/make_report.py", "out_of_range = [", '["diabetes", "glucose"]),\n' if False else "# 可能的特殊代碼", "超出範圍與矛盾的判定"), draw("issues")],
    "clean": [code("src/clean_data.py", "# 規則一", 'change(i, "BPMeds"', "清理規則 R1、R2"), code(M, "# 二、清理前後", '"flags": collections.Counter', "清理前後比較的計算"), draw("clean")],
    "flags": [code("src/clean_data.py", "flags = []", 'flag(i, "cigsPerDay"', "標記保留的可疑值"), draw("flags")],
    "rounds": [code("q3/evaluate.py", "train = pd.read_csv", "print(f\"{scores.mean()", "評分：5-fold CV AUC"), code("q3/run_iteration.py", "guard = run(", 'git("revert"', "每輪保留或放棄"), draw("rounds")],
    "compare": [code("q3/final_test.py", "rng = np.random", '"ci_method"', "test AUC 與 bootstrap CI"), draw("compare")],
    "roc": [code("q3/final_test.py", "train, test = pd.read_csv", "y = test[", "最終模型在 test set 的預測"), code(M, "roc, tp, fp, area", "roc.append(point)", "由預測值計算 ROC"), draw("roc")],
}

payload = {"repo": REPO, "sha": SHA, "q1": {k: q1[k] for k in ("n", "ncol", "chd1", "rowsMissing", "meta", "missing", "values", "range", "conflicts", "findings")},
           "cleaning": cleaning, "rounds": rounds, "test": test, "roc": roc, "figures": figures}
for part in ("range", "conflicts"):
    payload["q1"][part] = [{"title": i["title"], "n": i["n"]} for i in payload["q1"][part]]

OUT = ROOT / "outputs"
version = 1
while (OUT / f"最終報告_v{version}.html").exists():
    version += 1
now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
template = (ROOT / "src" / "final_template.html").read_text(encoding="utf-8")
html = (template.replace("__INFO__", f"版本 v{version}｜產生時間 {now}｜程式版本 {SHA[:7]}")
        .replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")))
report = OUT / f"最終報告_v{version}.html"
with report.open("x", encoding="utf-8") as fh:
    fh.write(html)
print(f"已產生：{report.relative_to(ROOT)}（連結指向 {REPO}，commit {SHA[:7]}）")
