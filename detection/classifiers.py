"""Candidate estimators. Third-party boosting packages are optional."""
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FAMILIES = ("logistic", "forest", "xgboost", "lightgbm", "catboost")


def estimator(name):
    if name == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=.2, max_iter=1000))
    if name == "forest":
        return RandomForestClassifier(n_estimators=100, min_samples_leaf=4,
                                      random_state=42, n_jobs=1)
    settings = dict(n_estimators=75, max_depth=4, learning_rate=.06, random_state=42)
    if name == "xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(**settings, n_jobs=1)
    if name == "lightgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(**settings, n_jobs=1, verbosity=-1, num_leaves=15)
    if name == "catboost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(**settings, thread_count=1, allow_writing_files=False,
                                  verbose=False)
    raise ValueError(f"Unknown classifier {name}")
