"""Features, the t+1 label and the time partitions.

Care points:
- lags and t+1 are computed on the full monthly calendar of each segment, not by row position;
- rows without an observed t+1 are dropped, never labelled as zero;
- the delinquency rate of month t is itself a feature;
- the event cut, the winsorisation and the imputation use the training partition only.
"""

import numpy as np
import pandas as pd

from src import config
from src.data import CHANGES, LEVELS

RATES = ["delinq", "overdue", "problem"]      # delinquency, overdue 15+ days, problem assets, all over active
CAT_COLS = list(config.KEY)


def _wide(agg: pd.DataFrame, column: str, months: range) -> pd.DataFrame:
    return agg.pivot(index="month_idx", columns="segment", values=column).reindex(months)


def _ratio(num: pd.DataFrame, den: pd.DataFrame) -> pd.DataFrame:
    return num / den.where(den > 0)


def _growth(w: pd.DataFrame, lag: int) -> pd.DataFrame:
    prev = w.shift(lag)
    return w / prev.where(prev > 0) - 1


def credit_variables(agg: pd.DataFrame) -> pd.DataFrame:
    """Segment-month table with the credit features at month t and the observed rate at t+1."""
    agg = agg.copy()
    for c in ["active", "npl90", "problem_assets", "overdue15", "not_due"]:
        agg[c] = agg[c].astype("float64")
    agg["segment"] = agg[config.KEY].astype(str).agg("|".join, axis=1)
    agg["month_idx"] = agg["month"].dt.year * 12 + agg["month"].dt.month - 1
    months = range(int(agg["month_idx"].min()), int(agg["month_idx"].max()) + 1)

    active = _wide(agg, "active", months)
    active = active.where(active > 0)
    not_due = _wide(agg, "not_due", months)
    rates = {
        "delinq": _ratio(_wide(agg, "npl90", months), active),
        "overdue": _ratio(_wide(agg, "overdue15", months), active),
        "problem": _ratio(_wide(agg, "problem_assets", months), active),
    }

    cols = {}
    for name, w in rates.items():
        cols[name] = w
        for lag in config.CREDIT_LAGS:
            cols[f"{name}_lag{lag}"] = w.shift(lag)
    cols["log_active"] = np.log(active)
    cols["growth_active_1"] = _growth(active, 1)
    cols["growth_active_12"] = _growth(active, 12)
    cols["growth_not_due_1"] = _growth(not_due, 1)
    cols["growth_not_due_12"] = _growth(not_due, 12)
    cols["delinq_t1"] = rates["delinq"].shift(-1)          # observed delinquency rate at t+1

    segments = list(active.columns)
    n_months, n_seg = len(months), len(segments)
    long = pd.DataFrame({k: v.to_numpy().ravel() for k, v in cols.items()})
    long.insert(0, "segment", np.tile(segments, n_months))
    long.insert(0, "month_idx", np.repeat(list(months), n_seg))
    parts = pd.DataFrame(long["segment"].str.split("|", expand=True).to_numpy(), columns=CAT_COLS)
    return pd.concat([long, parts], axis=1)


def feature_groups(df: pd.DataFrame) -> dict:
    credit = [c for c in df.columns if any(c == t or c.startswith(f"{t}_lag") for t in RATES)]
    size = ["log_active", "growth_active_1", "growth_active_12", "growth_not_due_1", "growth_not_due_12"]
    macro = [c for c in df.columns if any(c == n or c.startswith(f"{n}_lag") for n in LEVELS + CHANGES)]
    return {"credit": credit, "size": size, "macro": macro}


def assign_partition(df: pd.DataFrame) -> pd.DataFrame:
    """Label each row with the partition of its TARGET month (t+1)."""
    target = df["month_idx"] + 1
    part = pd.Series("outside", index=df.index, dtype="object")
    part[target <= config.month_index(config.TRAIN_END)] = "train"
    for name, (a, b) in (("calibration", config.CALIBRATION), ("validation", config.VALIDATION), ("test", config.TEST)):
        part[(target >= config.month_index(a)) & (target <= config.month_index(b))] = name
    df["partition"] = part
    df["target_month_idx"] = target
    return df


def winsorize_train(df: pd.DataFrame, cols: list[str], q=(0.01, 0.99)) -> pd.DataFrame:
    """1% and 99% limits estimated on the training partition and applied to all partitions."""
    train = df["partition"] == "train"
    for c in cols:
        lo, hi = df.loc[train, c].quantile(q[0]), df.loc[train, c].quantile(q[1])
        df[c] = df[c].clip(lo, hi)
    return df


def experiment_frame(df: pd.DataFrame, experiment: str, cut: float) -> pd.DataFrame:
    """'level': every observation. 'entry': only segments below the cut at month t (will they enter?)."""
    if experiment == "level":
        return df
    if experiment == "entry":
        return df[df["delinq"] < cut].copy()
    raise ValueError(experiment)


def build_dataset(agg: pd.DataFrame, macro: pd.DataFrame):
    """Return (modelling table, event cut, feature groups, audit dictionary)."""
    base = credit_variables(agg).replace([np.inf, -np.inf], np.nan)
    n_grid = len(base)
    base = base.merge(macro, on="month_idx", how="left")

    base = base[base["month_idx"] >= config.month_index(config.FIRST_ORIGIN_MONTH)]
    n_origin = len(base)
    base = base[base["delinq"].notna()]                  # the segment exists and has a portfolio at t
    n_with_t = len(base)
    base = base[base["delinq_t1"].notna()]               # t+1 observed: no label without it
    n_with_t1 = len(base)
    base = assign_partition(base.copy())
    base = base[base["partition"] != "outside"].copy()

    groups = feature_groups(base)
    base = winsorize_train(base, [c for c in groups["size"] if c.startswith("growth_")])

    cut = float(base.loc[base["partition"] == "train", "delinq_t1"].quantile(config.EVENT_PERCENTILE))
    base["y"] = (base["delinq_t1"] >= cut).astype(int)
    base = base.sort_values(["month_idx", "segment"]).reset_index(drop=True)

    audit = {
        "full_calendar_grid_rows": n_grid,
        "rows_from_2022_01": n_origin,
        "rows_with_delinquency_at_t": n_with_t,
        "rows_with_t1_observed": n_with_t1,
        "rows_modelled": len(base),
        "event_cut_delinquency_rate": cut,
        "segments": int(base["segment"].nunique()),
        "credit_features": len(groups["credit"]),
        "size_features": len(groups["size"]),
        "macro_features": len(groups["macro"]),
        "missing_macro_values": int(base[groups["macro"]].isna().sum().sum()),
    }
    return base, cut, groups, audit
