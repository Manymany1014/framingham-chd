"""預測模型（autoresearch 只能修改這個檔案）。"""
from sklearn.ensemble import HistGradientBoostingClassifier


def build_model():
    # HistGradientBoosting 原生支援缺值，不需另外插補
    return HistGradientBoostingClassifier(max_depth=2, learning_rate=0.02, max_iter=250,
                                          min_samples_leaf=50, random_state=42)
