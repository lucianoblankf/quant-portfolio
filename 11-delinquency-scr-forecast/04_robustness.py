"""04: persistence statistics, stability to the random seed, and permutation importance by feature group."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss

from src import config, features, models, reporting

reporting.section("04 Robustness")

dataset = pd.read_parquet("data/processed/dataset.parquet")
meta = json.loads(Path("data/processed/meta.json").read_text())
groups, cut = meta["groups"], meta["cut"]
params = json.loads(Path("data/processed/best_params.json").read_text())
CAT = features.CAT_COLS
FULL = groups["credit"] + groups["size"] + groups["macro"]

# how much of the event is persistence
rows = []
for sample in ("train", "validation", "test"):
    d = dataset[dataset.partition == sample]
    above = d[d["delinq"] >= cut]
    rows.append({"sample": sample, "rows": len(d), "event_rate": d["y"].mean(),
                 "share_of_events_already_above_cut_at_t": float((d[d.y == 1]["delinq"] >= cut).mean()),
                 "persistence_rate_above_at_t_and_t1": float((above["y"] == 1).mean()),
                 "new_entries": int(((d["delinq"] < cut) & (d["y"] == 1)).sum())})
persistence = pd.DataFrame(rows)
reporting.show_table(persistence, "Persistence of the event")
reporting.save_table(persistence, "persistence_stats")

stability, importance = [], []
for experiment in ("level", "entry"):
    frame = features.experiment_frame(dataset, experiment, cut)
    train, calib = frame[frame.partition == "train"], frame[frame.partition == "calibration"]
    valid, test = frame[frame.partition == "validation"], frame[frame.partition == "test"]
    rf_params = params[experiment]["random_forest"]

    for seed in config.STABILITY_SEEDS:
        fitted, calibrator, _, _ = models.fit_model("random_forest", FULL, CAT, None, train, calib, params=rf_params, seed=seed)
        for sample, d in (("validation", valid), ("test", test)):
            p = calibrator.predict(fitted.predict_proba(d[CAT + FULL])[:, 1])
            stability.append({"experiment": experiment, "seed": seed, "sample": sample,
                              "pr_auc": average_precision_score(d["y"], p), "brier": brier_score_loss(d["y"], p)})

    # permutation importance by group, uncalibrated random forest on the validation partition
    fitted, _, _, _ = models.fit_model("random_forest", FULL, CAT, None, train, calib, params=rf_params)
    rng = np.random.default_rng(config.SEED)
    feats = CAT + FULL
    reference = average_precision_score(valid["y"], fitted.predict_proba(valid[feats])[:, 1])
    feature_groups = {"credit rates": groups["credit"], "size and growth": groups["size"],
                      "state, credit type, borrower size": CAT, "macro": groups["macro"]}
    for name, cols in feature_groups.items():
        drops = []
        for _ in range(5):
            shuffled = valid[feats].copy()
            shuffled[cols] = shuffled[cols].to_numpy()[rng.permutation(len(shuffled))]
            drops.append(reference - average_precision_score(valid["y"], fitted.predict_proba(shuffled)[:, 1]))
        importance.append({"experiment": experiment, "group": name, "features": len(cols),
                           "pr_auc_drop": np.mean(drops), "pr_auc_drop_sd": np.std(drops), "reference_pr_auc": reference})

stability = pd.DataFrame(stability)
importance = pd.DataFrame(importance)
reporting.save_table(stability, "seed_stability")
reporting.save_table(importance, "group_importance")
reporting.show_table(stability[stability["sample"] == "test"], "Random forest across seeds (test)")
reporting.show_table(importance, "Permutation importance by group (validation)")
