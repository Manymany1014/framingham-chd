"""autoresearch 每輪的固定動作：commit → Verify → Guard → 保留或 revert → 寫 TSV。

用法：python -I q3/run_iteration.py <結果資料夾> <輪次> "<本輪改了什麼>"
第 0 輪是基準（不 commit model.py，只評分）。
"""
import datetime
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parent.parent
out, it, desc = ROOT / sys.argv[1], int(sys.argv[2]), sys.argv[3]
tsv = out / "results.tsv"


def run(*args):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def git(*args):
    r = run("git", *args)
    if r.returncode:
        sys.exit(f"git 失敗：{r.stderr}")
    return r.stdout.strip()


if it:
    git("add", "q3/model.py")
    git("commit", "-q", "-m", f"experiment: {desc}", "-m", "Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>")
commit = git("rev-parse", "--short", "HEAD")

guard = run(sys.executable, "-I", "q3/guard.py")
verify = run(sys.executable, "-I", "q3/evaluate.py") if guard.returncode == 0 else None
print(guard.stdout.strip() or guard.stderr.strip())

best = None
if tsv.exists():
    for line in tsv.read_text(encoding="utf-8").splitlines()[2:]:
        f = line.split("\t")
        if f[7] in ("baseline", "keep"):
            best = float(f[3])
else:
    out.mkdir(parents=True, exist_ok=True)
    tsv.write_text("# metric_direction: higher_is_better\n"
                   "iteration\ttimestamp\tcommit\tmetric\tdelta\tguard\tguard-metric\tstatus\tdescription\n", encoding="utf-8")

metric, folds = None, ""
if verify and verify.returncode == 0:
    folds, last = verify.stdout.strip().splitlines()[-2:]
    metric = float(last)
elif verify:
    print(verify.stderr[-1500:])

if it == 0:
    if metric is None:
        sys.exit("基準評分失敗")
    status = "baseline"
elif metric is None:
    status = "crash"
else:
    status = "keep" if metric > best else "discard"
if status in ("crash", "discard"):
    git("revert", "HEAD", "--no-edit")

delta = 0.0 if metric is None or best is None else metric - best
stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
with tsv.open("a", encoding="utf-8") as fh:
    fh.write("\t".join([str(it), stamp, commit, "-" if metric is None else f"{metric:.6f}", f"{delta:+.6f}",
                        "pass" if guard.returncode == 0 else "fail", "-", status, desc]) + "\n")
print(folds)
print(f"第 {it} 輪｜AUC {metric}｜與目前最佳相差 {delta:+.6f}｜{status}")
