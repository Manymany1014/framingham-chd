"""評分程式（定版後不可修改）：只用 train.csv 做 5-fold CV，指標為 AUC。

輸出最後一行是平均 AUC；各 fold 的值印在前面供參考。
"""
import importlib.util
import pathlib
import sys

import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_score

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location("model", HERE / "model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)

train = pd.read_csv(HERE / "train.csv")
X, y = train.drop(columns="TenYearCHD"), train["TenYearCHD"]
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
scores = cross_val_score(model.build_model(), X, y, cv=cv, scoring="roc_auc", error_score="raise")
print("各 fold AUC：" + "、".join(f"{s:.4f}" for s in scores) + f"｜標準差 {scores.std(ddof=1):.4f}")
print(f"{scores.mean():.6f}")
