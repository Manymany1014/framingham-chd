"""預測模型（autoresearch 只能修改這個檔案）。"""
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def build_model():
    # 插補與標準化放在 pipeline 內，每個 fold 只用訓練部分估計
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         LogisticRegression(penalty="l1", solver="liblinear", C=0.05, max_iter=5000))
