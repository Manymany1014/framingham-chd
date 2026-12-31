"""切出 20% test set（依 TenYearCHD 分層，固定亂數種子）。只執行一次，不覆蓋既有檔案。"""
import pathlib
import sys

import pandas as pd
from sklearn.model_selection import train_test_split

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
df = pd.read_csv(HERE.parent / "QC" / "framingham_clean_v1.csv", dtype=str, keep_default_na=False)
train, test = train_test_split(df, test_size=0.2, stratify=df["TenYearCHD"], random_state=42)
for name, part in (("train", train), ("test", test)):
    with (HERE / f"{name}.csv").open("x", encoding="utf-8", newline="") as fh:
        part.sort_index().to_csv(fh, index=False, lineterminator="\n")
    print(f"{name}：{len(part)} 筆，CHD=1 {int((part['TenYearCHD'] == '1').sum())} 筆")
