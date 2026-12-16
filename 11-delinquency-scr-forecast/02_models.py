"""02: fit, calibrate and predict. Two experiments: 'level' (event at t+1) and 'entry' (segments below the cut at t).

Hyperparameters come from a temporal grid search on the training partition only. Isotonic calibration uses
the calibration partition. Predictions are written for the validation and test partitions.
"""

import json
from pathlib import Path

import pandas as pd

from src import config, features, models, reporting

reporting.section("02 Models")

dataset = pd.read_parquet("data/processed/dataset.parquet")
meta = json.loads(Path("data/processed/meta.json").read_text())
groups, cut = meta["groups"], meta["cut"]
CAT = features.CAT_COLS
FULL = groups["credit"] + groups["size"] + groups["macro"]
NO_MACRO = groups["credit"] + groups["size"]

all_params = {}
for experiment in ("level", "entry"):
    frame = features.experiment_frame(dataset, experiment, cut)
    train, calib = frame[frame.partition == "train"], frame[frame.partition == "calibration"]
    evaluation = frame[frame.partition.isin(["validation", "test"])]
    reporting.info(f"{experiment}: train {len(train):,}, calibration {len(calib):,}, evaluation {len(evaluation):,}")

    fitted, rows = {}, []
    for name in ("logit", "random_forest", "gradient_boosting"):
        fitted[name] = models.fit_model(name, FULL, CAT, models.GRIDS[name], train, calib)
        rows.append({"model": name, "best_parameters": str(fitted[name][2]), "temporal_cv_pr_auc": fitted[name][3]})
    # minimal logit: delinquency rate at t and the segment categories only
    fitted["minimal_logit"] = models.fit_model("logit", ["delinq"], CAT, models.GRIDS["logit"], train, calib)
    rows.append({"model": "minimal_logit", "best_parameters": str(fitted["minimal_logit"][2]),
                 "temporal_cv_pr_auc": fitted["minimal_logit"][3]})
    # ablation: no macro variables, same hyperparameters
    for name in ("logit", "random_forest"):
        fitted[f"{name}_no_macro"] = models.fit_model(name, NO_MACRO, CAT, None, train, calib, params=fitted[name][2])
    reporting.save_table(pd.DataFrame(rows), f"{experiment}_hyperparameters")
    reporting.show_table(pd.DataFrame(rows), f"{experiment}: hyperparameters")
    all_params[experiment] = {k: v[2] for k, v in fitted.items()}

    pred = evaluation[["segment", *config.KEY, "month_idx", "target_month_idx", "partition", "y", "delinq", "delinq_t1"]].copy()
    for name, (pipe, calibrator, _, _) in fitted.items():
        cols = ["delinq"] if name == "minimal_logit" else (NO_MACRO if name.endswith("no_macro") else FULL)
        raw = pipe.predict_proba(evaluation[CAT + cols])[:, 1]
        pred[f"raw_{name}"], pred[f"p_{name}"] = raw, calibrator.predict(raw)
    pred["p_persistence"] = pred["delinq"]          # persistence benchmark: today's rate is the score
    pred.to_parquet(f"data/processed/predictions_{experiment}.parquet", index=False)
    reporting.success(f"{experiment}: predictions saved ({len(pred):,} rows)")

Path("data/processed/best_params.json").write_text(json.dumps(all_params, indent=1))
