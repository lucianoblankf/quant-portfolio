"""03: out-of-sample accuracy with segment-bootstrap intervals, paired differences, calibration,
alert criteria and descriptive cuts."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss

from src import config, evaluation, reporting

reporting.section("03 Evaluation")

cut = json.loads(Path("data/processed/meta.json").read_text())["cut"]
MODELS = ["persistence", "minimal_logit", "logit", "random_forest", "gradient_boosting",
          "logit_no_macro", "random_forest_no_macro"]
PROBABILISTIC = set(MODELS) - {"persistence"}
PAIRS = [("random_forest", "logit"), ("random_forest", "persistence"), ("logit", "persistence"),
         ("random_forest", "minimal_logit"), ("logit", "minimal_logit"), ("gradient_boosting", "random_forest"),
         ("random_forest", "random_forest_no_macro"), ("logit", "logit_no_macro")]

for experiment in ("level", "entry"):
    pred = pd.read_parquet(f"data/processed/predictions_{experiment}.parquet")
    pred["month"] = [f"{divmod(int(m), 12)[0]}-{divmod(int(m), 12)[1] + 1:02d}" for m in pred["target_month_idx"]]

    # accuracy and paired differences, validation and test
    metric_tables, diff_tables = [], []
    for sample in ("validation", "test"):
        d = pred[pred.partition == sample]
        score_map = {k: d[f"p_{k}"].to_numpy() for k in MODELS}
        codes = pd.factorize(d["segment"])[0]
        table, boot = evaluation.metrics_with_ci(d["y"].to_numpy(), score_map, codes, PROBABILISTIC, sample,
                                                 config.N_BOOTSTRAP, config.SEED)
        metric_tables.append(table)
        diff_tables.append(evaluation.paired_differences(boot, PAIRS, d["y"].to_numpy(), score_map, sample, PROBABILISTIC))
    metrics, diffs = pd.concat(metric_tables), pd.concat(diff_tables)
    reporting.save_table(metrics, f"{experiment}_metrics")
    reporting.save_table(diffs, f"{experiment}_differences")
    show = metrics[metrics["sample"] == "test"][["model", "prevalence", "pr_auc", "pr_auc_lo", "pr_auc_hi", "roc_auc", "brier"]]
    reporting.show_table(show, f"{experiment}: test accuracy")
    key_diffs = diffs[(diffs["sample"] == "test") & (diffs["metric"] == "pr_auc")][["a", "b", "difference", "ci_lo", "ci_hi"]]
    reporting.show_table(key_diffs, f"{experiment}: paired PR-AUC differences (test)")

    # effect of the calibration on the Brier score
    rows = []
    for sample in ("validation", "test"):
        d = pred[pred.partition == sample]
        for k in ("logit", "random_forest", "gradient_boosting"):
            rows.append({"sample": sample, "model": k, "brier_uncalibrated": brier_score_loss(d["y"], d[f"raw_{k}"]),
                         "brier_calibrated": brier_score_loss(d["y"], d[f"p_{k}"])})
    reporting.save_table(pd.DataFrame(rows), f"{experiment}_calibration_effect")

    # alert criteria: p >= 0.5, Youden threshold chosen on validation, top 20% of each month
    rows = []
    for k in ("minimal_logit", "logit", "random_forest", "gradient_boosting"):
        valid = pred[pred.partition == "validation"]
        youden = evaluation.youden_threshold(valid["y"], valid[f"p_{k}"])
        for sample in ("validation", "test"):
            d = pred[pred.partition == sample]
            for kind, flag, value in (("p >= 0.5", d[f"p_{k}"] >= 0.5, 0.5),
                                      ("Youden (validation)", d[f"p_{k}"] >= youden, youden),
                                      ("top 20% each month", evaluation.flag_top_by_month(d, f"p_{k}", config.TOP_SHARE), np.nan)):
                rows.append({"sample": sample, "model": k, "criterion": kind, "value": value,
                             **evaluation.threshold_metrics(d["y"], np.asarray(flag))})
    for sample in ("validation", "test"):
        d = pred[pred.partition == sample]
        for kind, flag, value in (("top 20% each month", evaluation.flag_top_by_month(d, "p_persistence", config.TOP_SHARE), np.nan),
                                  ("rate at t >= cut", d["delinq"] >= cut, cut)):
            rows.append({"sample": sample, "model": "persistence", "criterion": kind, "value": value,
                         **evaluation.threshold_metrics(d["y"], np.asarray(flag))})
    reporting.save_table(pd.DataFrame(rows), f"{experiment}_alert_criteria")

    # monthly series, calibration bins and descriptive cuts
    monthly = []
    for (sample, month), d in pred.groupby(["partition", "month"]):
        monthly.append({"sample": sample, "month": month, "n": len(d), "event_rate": d["y"].mean(),
                        "mean_delinquency_t1": d["delinq_t1"].mean(),
                        "alert_logit": (d["p_logit"] >= 0.5).mean(), "alert_random_forest": (d["p_random_forest"] >= 0.5).mean(),
                        "mean_prob_logit": d["p_logit"].mean(), "mean_prob_random_forest": d["p_random_forest"].mean(),
                        "persistence_rule": (d["delinq"] >= cut).mean()})
    reporting.save_table(pd.DataFrame(monthly).sort_values("month"), f"{experiment}_monthly_series")

    test = pred[pred.partition == "test"].copy()
    for k in ("logit", "random_forest"):
        reporting.save_table(evaluation.calibration_bins(test["y"], test[f"p_{k}"]), f"{experiment}_calibration_bins_{k}")
    test["region"] = test["state"].map(config.REGION)
    for by in ("region", "credit_type", "borrower_size"):
        cuts = test.groupby(by).agg(n=("y", "size"), event_rate=("y", "mean"), mean_prob_logit=("p_logit", "mean"),
                                    mean_prob_random_forest=("p_random_forest", "mean"),
                                    mean_delinquency_t1=("delinq_t1", "mean")).reset_index()
        cuts[by] = cuts[by].astype(str).str.strip()
        reporting.save_table(cuts.sort_values("event_rate", ascending=False), f"{experiment}_cut_{by}")

reporting.success("Evaluation tables saved to tabs/")
