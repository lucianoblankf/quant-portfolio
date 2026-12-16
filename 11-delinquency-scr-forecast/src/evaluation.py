"""Metrics, thresholds, segment-level bootstrap and calibration tables."""

import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, log_loss,
                             roc_auc_score, roc_curve)


def scores(y, p, probabilistic: bool = True) -> dict:
    """PR-AUC, ROC-AUC, Gini and (for probabilities) Brier score and log loss."""
    y = np.asarray(y)
    out = {"n": int(len(y)), "prevalence": float(np.mean(y)),
           "pr_auc": float(average_precision_score(y, p)), "roc_auc": float(roc_auc_score(y, p))}
    out["gini"] = 2 * out["roc_auc"] - 1
    if probabilistic:
        out["brier"] = float(brier_score_loss(y, p))
        out["log_loss"] = float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6)))
    return out


def segment_bootstrap(y, score_map: dict, segment_codes, probabilistic: set, B: int = 500, seed: int = 42) -> dict:
    """Resample whole segments (with all their months), which keeps the dependence across months.

    Returns {model: {'pr_auc': array, 'roc_auc': array, 'brier': array}}; draws are aligned across models.
    """
    y = np.asarray(y)
    codes = np.asarray(segment_codes)
    order = np.argsort(codes, kind="stable")
    sorted_codes = codes[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_codes)) + 1]
    ends = np.r_[starts[1:], len(sorted_codes)]
    n_seg = len(starts)
    rng = np.random.default_rng(seed)
    res = {k: {"pr_auc": [], "roc_auc": [], "brier": []} for k in score_map}
    for _ in range(B):
        draw = rng.integers(0, n_seg, n_seg)
        idx = np.concatenate([order[starts[s]:ends[s]] for s in draw])
        yb = y[idx]
        if yb.min() == yb.max():
            continue
        for k, s in score_map.items():
            sb = s[idx]
            res[k]["pr_auc"].append(average_precision_score(yb, sb))
            res[k]["roc_auc"].append(roc_auc_score(yb, sb))
            if k in probabilistic:
                res[k]["brier"].append(brier_score_loss(yb, sb))
    return {k: {m: np.array(v) for m, v in d.items()} for k, d in res.items()}


def metrics_with_ci(y, score_map: dict, segment_codes, probabilistic: set, sample: str, B: int, seed: int):
    """Point estimates and 95% percentile intervals for every model, plus the bootstrap draws."""
    boot = segment_bootstrap(y, score_map, segment_codes, probabilistic, B, seed)
    rows = []
    for k, s in score_map.items():
        point = scores(y, s, probabilistic=k in probabilistic)
        row = {"sample": sample, "model": k, **point}
        for m in ("pr_auc", "roc_auc", "brier"):
            if m in point and len(boot[k][m]):
                row[f"{m}_lo"], row[f"{m}_hi"] = np.percentile(boot[k][m], [2.5, 97.5])
        rows.append(row)
    return pd.DataFrame(rows), boot


def _point(metric: str, y, s) -> float:
    if metric == "pr_auc":
        return average_precision_score(y, s)
    if metric == "roc_auc":
        return roc_auc_score(y, s)
    return brier_score_loss(y, s)


def paired_differences(boot: dict, pairs: list[tuple[str, str]], y, score_map: dict, sample: str,
                       probabilistic: set) -> pd.DataFrame:
    """Difference A minus B with a 95% percentile interval, using the same bootstrap draws."""
    rows = []
    for a, b in pairs:
        for m in ("pr_auc", "roc_auc", "brier"):
            if m == "brier" and not (a in probabilistic and b in probabilistic):
                continue
            d = boot[a][m] - boot[b][m]
            if len(d) == 0:
                continue
            lo, hi = np.percentile(d, [2.5, 97.5])
            rows.append({"sample": sample, "a": a, "b": b, "metric": m,
                         "difference": _point(m, y, score_map[a]) - _point(m, y, score_map[b]),
                         "ci_lo": lo, "ci_hi": hi, "excludes_zero": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(rows)


def threshold_metrics(y, flag) -> dict:
    y = np.asarray(y)
    flag = np.asarray(flag).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, flag, labels=[0, 1]).ravel()

    def div(a, b):
        return a / b if b > 0 else np.nan

    precision, recall = div(tp, tp + fp), div(tp, tp + fn)
    return {"recall": recall, "specificity": div(tn, tn + fp), "false_positive_rate": div(fp, fp + tn),
            "false_negative_rate": div(fn, fn + tp), "precision": precision,
            "f1": div(2 * precision * recall, precision + recall) if precision == precision and recall == recall else np.nan,
            "accuracy": (tp + tn) / len(y), "alert_rate": float(np.mean(flag))}


def youden_threshold(y, p) -> float:
    fpr, tpr, thr = roc_curve(y, p)
    return float(thr[np.argmax(tpr - fpr)])


def flag_top_by_month(df: pd.DataFrame, column: str, share: float) -> np.ndarray:
    """Flag the `share` highest-risk rows within each origin month."""
    rank = df.groupby("month_idx")[column].rank(pct=True, method="first", ascending=False)
    return (rank <= share).to_numpy()


def calibration_bins(y, p, n: int = 10) -> pd.DataFrame:
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    d["bin"] = pd.qcut(d["p"].rank(method="first"), n, labels=False)
    return d.groupby("bin").agg(mean_prob=("p", "mean"), observed_rate=("y", "mean"), n=("y", "size")).reset_index()
