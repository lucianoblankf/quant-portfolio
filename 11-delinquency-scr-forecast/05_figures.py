"""05: figures."""

from pathlib import Path

import pandas as pd

from src import plots, reporting

reporting.section("05 Figures")

Path("figs").mkdir(exist_ok=True)
size = {"dpi": 300, "verbose": False}

level = pd.read_parquet("data/processed/predictions_level.parquet")
entry = pd.read_parquet("data/processed/predictions_entry.parquet")
plots.plot_pr_curves(level, "Precision-recall, test partition (event: high level at t+1)").save(
    "figs/pr_curves_level.png", width=7, height=5, **size)
plots.plot_pr_curves(entry, "Precision-recall, test partition (event: entry into the risk range)").save(
    "figs/pr_curves_entry.png", width=7, height=5, **size)
plots.plot_differences(pd.read_csv("tabs/level_differences.csv"), pd.read_csv("tabs/entry_differences.csv")).save(
    "figs/pr_auc_differences.png", width=10, height=3.8, **size)
plots.plot_calibration(pd.read_csv("tabs/level_calibration_bins_random_forest.csv"),
                       pd.read_csv("tabs/level_calibration_bins_logit.csv")).save(
    "figs/calibration.png", width=5.5, height=5.5, **size)
plots.plot_monthly(pd.read_csv("tabs/level_monthly_series.csv")).save("figs/monthly_series.png", width=9, height=4.5, **size)
plots.plot_importance(pd.read_csv("tabs/group_importance.csv")).save("figs/group_importance.png", width=10, height=3.5, **size)
reporting.success("Figures saved to figs/")
