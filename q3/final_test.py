"""最終評估（定版後不可修改）：test set 只能跑一次，結果檔已存在就拒絕執行。"""
import importlib.util
import json
import pathlib
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "test_result.json"
if OUT.exists():
    sys.exit("拒絕執行：test set 已經跑過一次。")

spec = importlib.util.spec_from_file_location("model", HERE / "model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)

train, test = pd.read_csv(HERE / "train.csv"), pd.read_csv(HERE / "test.csv")
fitted = model.build_model().fit(train.drop(columns="TenYearCHD"), train["TenYearCHD"])
prob = fitted.predict_proba(test.drop(columns="TenYearCHD"))[:, 1]
y = test["TenYearCHD"].to_numpy()

rng = np.random.default_rng(42)
boot = []
while len(boot) < 2000:
    i = rng.integers(0, len(y), len(y))
    if y[i].min() != y[i].max():
        boot.append(roc_auc_score(y[i], prob[i]))
lo, hi = np.percentile(boot, [2.5, 97.5])
result = {"test_auc": roc_auc_score(y, prob), "ci95_low": lo, "ci95_high": hi,
          "n": len(y), "events": int(y.sum()), "ci_method": "percentile bootstrap，2000 次，seed 42"}
with OUT.open("x", encoding="utf-8") as fh:
    json.dump(result, fh, ensure_ascii=False, indent=2)
with (HERE / "test_predictions.csv").open("x", encoding="utf-8", newline="") as fh:
    pd.DataFrame({"y": y, "prob": prob}).to_csv(fh, index=False, lineterminator="\n")
print(json.dumps(result, ensure_ascii=False))
