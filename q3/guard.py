"""防護檢查（定版後不可修改）：評分程式與資料切分未被更動，model.py 不得讀寫檔案。"""
import ast
import hashlib
import json
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
FROZEN = ["evaluate.py", "guard.py", "final_test.py", "run_iteration.py", "train.csv", "test.csv"]


def sha(name):
    # 換行統一後再計算，避免 git 轉換 CRLF 造成誤判
    return hashlib.sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


lock = HERE / "frozen.json"
if "--freeze" in sys.argv:
    with lock.open("x", encoding="utf-8") as fh:
        json.dump({n: sha(n) for n in FROZEN}, fh, indent=2)
    sys.exit(print("已定版"))
for name, expected in json.loads(lock.read_text(encoding="utf-8")).items():
    if sha(name) != expected:
        sys.exit(f"失敗：{name} 被更動")

tree = ast.parse((HERE / "model.py").read_text(encoding="utf-8"))
for node in ast.walk(tree):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        names = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
        if any(n.split(".")[0] not in ("sklearn", "numpy") for n in names):
            sys.exit(f"失敗：model.py 匯入了不允許的模組 {names}")
    used = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""
    if used in ("open", "eval", "exec", "__import__", "load", "loadtxt", "genfromtxt", "fromfile"):
        sys.exit(f"失敗：model.py 使用了不允許的呼叫 {used}")
print("防護檢查通過")
