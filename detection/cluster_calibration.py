"""Calibrate classifier scores using source-only behavioural clusters."""
import numpy as np
from sklearn.cluster import KMeans
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from detection.calibration import calibrate, logit, probability

METHODS = ("sigmoid", "isotonic", "kmeans", "soft", "blend")


class ClusterCalibration:
    def __init__(self, method):
        if method not in METHODS:
            raise ValueError("Unknown calibration method")
        self.method = method

    def membership(self, x):
        z = self.scaler.transform(x)
        if self.method == "kmeans":
            return np.eye(self.k)[self.cluster.predict(z)]
        return self.cluster.predict_proba(z)

    def fit(self, x, scores, labels):
        y = np.asarray(labels)
        self.global_model = calibrate(y, scores)
        self.cluster = None
        if self.method == "isotonic":
            self.iso = IsotonicRegression(out_of_bounds="clip").fit(scores, y)
            return self
        if self.method == "sigmoid" or len(x) < 60:
            return self
        self.scaler = StandardScaler().fit(x)
        z = self.scaler.transform(x)
        self.k = min(4, len(x)//30, len(np.unique(z, axis=0)))
        if self.k < 2:
            return self
        estimator = (KMeans(self.k, random_state=42, n_init=5) if self.method == "kmeans"
                     else GaussianMixture(self.k, covariance_type="diag", reg_covar=.01,
                                          random_state=42, n_init=3))
        self.cluster = estimator.fit(z)
        self.local = []
        for weights in self.membership(x).T:
            minority = min(weights @ y, weights @ (1-y))
            model, alpha = None, 0.
            if minority >= 5:
                candidate = LogisticRegression().fit(logit(scores), y, sample_weight=weights)
                if candidate.coef_[0, 0] > 0:
                    model = candidate
                    alpha = minority / (minority + 20) if self.method == "blend" else 1.
            self.local.append((model, alpha))
        return self

    def predict(self, x, scores):
        if self.method == "isotonic":
            return self.iso.predict(scores)
        global_p = probability(scores, self.global_model)
        if self.cluster is None:
            return global_p
        result = global_p.copy()
        for weight, (model, alpha) in zip(self.membership(x).T, self.local):
            if alpha:
                result += weight * alpha * (probability(scores, model) - global_p)
        return np.clip(result, 0, 1)
