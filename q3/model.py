"""預測模型（autoresearch 只能修改這個檔案）。"""
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

CONTINUOUS = ["age", "cigsPerDay", "totChol", "sysBP", "diaBP", "BMI", "heartRate", "glucose"]


def build_model():
    # 插補、轉換都放在 pipeline 內，每個 fold 只用訓練部分估計
    continuous = make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                               SplineTransformer(n_knots=4, degree=3, knots="quantile", extrapolation="linear"),
                               StandardScaler())
    others = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
    features = ColumnTransformer([("cont", continuous, CONTINUOUS)], remainder=others)
    return make_pipeline(features, LogisticRegression(C=0.03, max_iter=5000))
