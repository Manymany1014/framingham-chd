"""預測模型（autoresearch 只能修改這個檔案）。"""
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def build_model():
    # 插補與標準化放在 pipeline 內，每個 fold 只用訓練部分估計
    logistic = make_pipeline(StandardScaler(),
                             LogisticRegression(penalty="l1", solver="liblinear", C=0.05, max_iter=5000))
    forest = RandomForestClassifier(n_estimators=500, min_samples_leaf=40, max_features="sqrt", random_state=42)
    ensemble = VotingClassifier([("logistic", logistic), ("forest", forest)], voting="soft", weights=[3, 1])
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), ensemble)
