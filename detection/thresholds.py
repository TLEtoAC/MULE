"""Choose a raw score cutoff without seeing target account labels."""
import numpy as np
from scipy.stats import genpareto
from sklearn.mixture import GaussianMixture

METHODS = ("fixed", "otsu", "gmm", "evt", "percentile", "learned")


def otsu(scores):
    """Maximize between-group variance over distinct splits."""
    x = np.sort(scores)
    i = np.flatnonzero(np.diff(x) > 0) + 1
    sums = np.cumsum(x)[i-1]
    variance = (sums - i*x.mean())**2 / (i * (len(x)-i))
    k = i[np.argmax(variance)]
    return float((x[k-1] + x[k]) / 2)


def mixture(scores):
    x = np.asarray(scores).reshape(-1, 1)
    one, two = [GaussianMixture(k, random_state=42, n_init=3).fit(x) for k in (1, 2)]
    order = np.argsort(two.means_.ravel())
    lo, hi = two.means_.ravel()[order]
    a, b = two.covariances_.ravel()[order]
    w, v = two.weights_[order]
    gain = one.bic(x) - two.bic(x)
    info = dict(gmm_low=lo, gmm_high=hi, gmm_high_weight=v, gmm_gain=gain,
                gmm_low_var=a, gmm_high_var=b, gmm_separation=(hi-lo)/np.sqrt(a+b))
    # Equal weighted Gaussian densities, restricted to the interval between means.
    roots = np.roots([1/b-1/a, 2*(lo/a-hi/b),
                      hi**2/b-lo**2/a + np.log(b/a) + 2*np.log(w/v)])
    candidates = [float(r.real) for r in roots if np.isreal(r) and lo < r.real < hi]
    return (candidates[0] if gain > 0 and len(candidates) == 1 else None), info


def choose(snapshot, method):
    x = np.asarray(snapshot["scores"])
    fixed = snapshot["original"]
    if method not in METHODS:
        raise ValueError("Unknown threshold method")
    if method == "fixed":
        return fixed, None
    if len(x) < 30 or np.ptp(x) < 1e-8:
        return fixed, "insufficient score variation or accounts"
    if method == "learned":
        from detection.learn_cutoff import predict
        return predict(snapshot)
    if method == "otsu":
        return otsu(x), None
    if method == "percentile":
        return float(np.quantile(x, .95)), None
    if method == "gmm":
        t, _ = mixture(x)
        return (t, None) if t is not None else (fixed, "no supported mixture boundary")
    # Peaks over the 90th percentile. Estimate the unconditional 99th percentile.
    u = np.quantile(x, .9)
    excess = x[x > u] - u
    if len(excess) >= 12 and np.ptp(excess) > 1e-8:
        shape, _, scale = genpareto.fit(excess, floc=0)
        t = u + genpareto.isf(.01 * len(x)/len(excess), shape, scale=scale)
        if np.isfinite(t) and u < t <= 1:
            return float(t), None
    return fixed, "insufficient or unstable tail"
