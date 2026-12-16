"""Tests for the points where the first version of this analysis went wrong: labels, lags, partitions, cut."""

import numpy as np
import pandas as pd

from src import config, data, evaluation, features


def _segment_table(months, missing=None, step=1.0):
    rows = []
    for i, m in enumerate(months):
        if missing and m in missing:
            continue
        rows.append({"month": pd.Timestamp(m), "state": "RS", "credit_type": "PF - Veículos", "borrower_size": "PF - X",
                     "active": 100.0, "npl90": step * (i + 1), "problem_assets": 0.0, "overdue15": 0.0, "not_due": 50.0})
    return pd.DataFrame(rows)


def test_lags_use_calendar_months_not_rows():
    months = [f"2021-{m:02d}-01" for m in range(1, 8)]
    v = features.credit_variables(_segment_table(months, missing={"2021-03-01"}))
    april = v[v["month_idx"] == 2021 * 12 + 3].iloc[0]
    assert np.isnan(april["delinq_lag1"])            # March is absent: the lag is missing, not February's value
    assert april["delinq_lag3"] == 0.01              # January: 1 / 100


def test_missing_t1_is_not_labelled_zero():
    months = [f"2021-{m:02d}-01" for m in range(1, 5)]
    v = features.credit_variables(_segment_table(months))
    last = v[v["month_idx"] == 2021 * 12 + 3].iloc[0]  # April, no May
    assert np.isnan(last["delinq_t1"])


def test_partitions_follow_target_month_and_do_not_overlap():
    frame = pd.DataFrame({"month_idx": [2023 * 12 + m for m in range(12)] + [2024 * 12 + m for m in range(12)]
                          + [2025 * 12 + m for m in range(6)]})
    out = features.assign_partition(frame)
    span = out.groupby("partition")["target_month_idx"].agg(["min", "max"])
    assert span.loc["train", "max"] < span.loc["calibration", "min"]
    assert span.loc["calibration", "max"] < span.loc["validation", "min"]
    assert span.loc["validation", "max"] < span.loc["test", "min"]


def test_event_cut_depends_on_training_only():
    months = list(pd.date_range("2021-01-01", "2025-06-01", freq="MS"))
    base = _segment_table(months, step=0.1)
    macro = data.load_macro()
    _, cut, _, _ = features.build_dataset(base, macro)
    shocked = base.copy()
    shocked.loc[shocked["month"] >= "2024-01-01", "npl90"] *= 10      # change calibration, validation and test only
    _, cut_shocked, _, _ = features.build_dataset(shocked, macro)
    assert cut == cut_shocked


def test_brazilian_number_parsing():
    r = data.to_number(pd.Series(["4650365,58", "1.234,5", "0,00", "abc", None]))
    assert r.iloc[0] == 4650365.58 and r.iloc[1] == 1234.5 and r.iloc[2] == 0.0
    assert np.isnan(r.iloc[3]) and np.isnan(r.iloc[4])


def test_mojibake_repair():
    s = pd.Series(["PF - CartÃ£o de crÃ©dito", "PF - Veículos", "PJ - Capital de giro"])
    assert data.fix_mojibake(s).tolist() == ["PF - Cartão de crédito", "PF - Veículos", "PJ - Capital de giro"]


def test_segment_bootstrap_draws_are_aligned_across_models():
    rng = np.random.default_rng(0)
    seg = np.repeat(np.arange(50), 6)
    y = rng.integers(0, 2, len(seg))
    s = {"a": rng.random(len(seg)), "b": rng.random(len(seg))}
    out = evaluation.segment_bootstrap(y, s, seg, set(), B=20, seed=1)
    assert len(out["a"]["pr_auc"]) == len(out["b"]["pr_auc"]) > 0


def test_top_share_flags_the_requested_fraction_each_month():
    df = pd.DataFrame({"month_idx": np.repeat([1, 2], 50), "p": np.tile(np.linspace(0, 1, 50), 2)})
    flag = evaluation.flag_top_by_month(df, "p", 0.2)
    assert flag.reshape(2, 50).sum(axis=1).tolist() == [10, 10]
