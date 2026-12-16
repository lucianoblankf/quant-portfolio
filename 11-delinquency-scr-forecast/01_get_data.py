"""01: SCR.data aggregated by segment and month, macro series, and the modelling dataset.

By default the script uses the versioned aggregate in inputs/. To rebuild it from the raw monthly
files (about 300 MB each), set SCR_PARQUET_DIR to the folder that holds `planilha_YYYYMM*.parquet`.
"""

import json
import os
from pathlib import Path

import pandas as pd

from src import config, data, features, reporting

reporting.section("01 Data")

raw_dir = os.environ.get("SCR_PARQUET_DIR")
if raw_dir:
    reporting.info(f"Aggregating raw monthly files from {raw_dir}")
    aggregate, file_audit = data.aggregate_all(Path(raw_dir))
    aggregate.to_parquet(data.SCR_AGGREGATED, index=False, compression="zstd")
    reporting.save_table(file_audit, "scr_file_audit")
else:
    aggregate = pd.read_parquet(data.SCR_AGGREGATED)
reporting.success(f"{len(aggregate):,} segment-months, {aggregate['month'].nunique()} months, "
                  f"{aggregate['month'].min():%Y-%m} to {aggregate['month'].max():%Y-%m}")

macro = data.load_macro()
dataset, cut, groups, audit = features.build_dataset(aggregate, macro)

Path("data/processed").mkdir(parents=True, exist_ok=True)
dataset.to_parquet("data/processed/dataset.parquet")
Path("data/processed/meta.json").write_text(json.dumps({"cut": cut, "groups": groups}, indent=1))

audit_table = pd.DataFrame({"item": list(audit), "value": list(audit.values())})
reporting.show_table(audit_table, "Dataset audit", digits=4)
reporting.save_table(audit_table, "data_audit")

summary = []
for experiment in ("level", "entry"):
    part = features.experiment_frame(dataset, experiment, cut)
    s = part.groupby("partition").agg(rows=("y", "size"), segments=("segment", "nunique"), event_rate=("y", "mean"),
                                      mean_delinquency_t1=("delinq_t1", "mean")).reset_index()
    s.insert(0, "experiment", experiment)
    summary.append(s)
partitions = pd.concat(summary, ignore_index=True)
order = {"train": 0, "calibration": 1, "validation": 2, "test": 3}
partitions = partitions.sort_values(["experiment", "partition"], key=lambda c: c.map(order) if c.name == "partition" else c)
reporting.show_table(partitions, "Partitions (by target month)")
reporting.save_table(partitions, "partitions")
reporting.info(f"Event: delinquency rate at t+1 >= {cut:.4f} (80th percentile of the training targets)")
