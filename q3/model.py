"""預測模型（autoresearch 只能修改這個檔案）。"""
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


def build_model():
    # 插補、交互作用與標準化放在 pipeline 內，每個 fold 只用訓練部分估計
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         PolynomialFeatures(degree=2, interaction_only=True, include_bias=False), StandardScaler(),
                         LogisticRegression(penalty="l1", solver="liblinear", C=0.02, max_iter=5000))
