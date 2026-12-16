"""SCR.data monthly files -> segment-month table, and the monthly macro series.

SCR.data is the Banco Central do Brasil open dataset with aggregated credit operations
(https://dadosabertos.bcb.gov.br/dataset/scr_data). Each monthly file has about 900,000 rows.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from src import config

INPUTS = Path("inputs")
SCR_AGGREGATED = INPUTS / "scr_aggregated.parquet"
MACRO_DIR = INPUTS / "macro"

# source column (Portuguese, as published) -> column of the aggregated table
SOURCE_COLUMNS = {
    "uf": "state",
    "modalidade": "credit_type",
    "porte": "borrower_size",
}
SOURCE_AMOUNTS = {
    "carteira_ativa": "active",                          # whole portfolio of the segment
    "carteira_inadimplida_arrastada": "npl90",           # operations with any instalment 90+ days late (whole balance)
    "ativo_problematico": "problem_assets",              # 90+ days late or unlikely to be paid in full
    "vencido_acima_de_15_dias": "overdue15",             # amounts overdue by more than 15 days
}


def fix_mojibake(s: pd.Series) -> pd.Series:
    """Repair UTF-8 text that was read as latin-1 when the CSV files were converted to parquet."""

    def repair(x):
        if isinstance(x, str) and ("Ã" in x or "Â" in x):
            try:
                return x.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                return x
        return x

    mapping = {v: repair(v) for v in s.dropna().unique()}
    return s.map(mapping)


def to_number(s: pd.Series) -> pd.Series:
    """Brazilian number text to float: decimal comma and thousands point, only when a comma is present."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype("float64")
    s = s.astype("string").str.strip()
    has_comma = s.str.contains(",", regex=False).fillna(False).astype(bool)
    fixed = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s.where(~has_comma, fixed), errors="coerce").astype("float64")


def month_of_file(path: Path) -> pd.Timestamp:
    m = re.search(r"(20\d{2})(\d{2})", path.name)
    if not m:
        raise ValueError(f"No month in {path.name}")
    return pd.Timestamp(int(m.group(1)), int(m.group(2)), 1)


def aggregate_file(path: Path) -> tuple[pd.DataFrame, dict]:
    """Sum one monthly file by state x credit type x borrower size, plus an audit row."""
    names = pq.read_schema(path).names
    clean = {n: n.replace("﻿", "").replace("ï»¿", "").strip().lower() for n in names}
    wanted = set(SOURCE_COLUMNS) | set(SOURCE_AMOUNTS)
    use = [n for n in names if clean[n] in wanted or clean[n].startswith("a_vencer_")]
    df = pq.read_table(path, columns=use).to_pandas()
    df.columns = [clean[c] for c in df.columns]

    for col in SOURCE_COLUMNS:
        df[col] = fix_mojibake(df[col].astype("object")).astype("string").str.strip()
    not_due_cols = [c for c in df.columns if c.startswith("a_vencer_")]
    for col in list(SOURCE_AMOUNTS) + not_due_cols:
        df[col] = to_number(df[col])
    df["not_due"] = df[not_due_cols].sum(axis=1)

    df = df.rename(columns={**SOURCE_COLUMNS, **SOURCE_AMOUNTS})
    amounts = list(SOURCE_AMOUNTS.values()) + ["not_due"]
    out = df.groupby(config.KEY, as_index=False)[amounts].sum()
    out[config.KEY] = out[config.KEY].astype(str)
    out.insert(0, "month", month_of_file(path))
    audit = {"file": path.name, "month": out["month"].iloc[0].strftime("%Y-%m"), "raw_rows": len(df),
             "segments": len(out), "missing_active": int(df["active"].isna().sum())}
    return out, audit


def aggregate_all(directory: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    files = sorted(directory.glob("planilha_*.parquet"))
    if not files:
        raise FileNotFoundError(f"No monthly parquet files in {directory}")
    parts, audits = [], []
    for i, f in enumerate(files, 1):
        part, audit = aggregate_file(f)
        parts.append(part)
        audits.append(audit)
        print(f"[{i}/{len(files)}] {f.name}: {audit['raw_rows']:,} rows, {audit['segments']} segments", flush=True)
    return pd.concat(parts, ignore_index=True), pd.DataFrame(audits)


# ----------------------------------------------------------------------------- macro series
LEVELS = ["selic", "ipca", "ipca_12m", "unemployment", "fx"]
CHANGES = ["d_selic", "d_unemployment", "fx_mom", "gdp_real_mom", "gdp_real_3m"]


def _read_series(name: str, date_format: str) -> pd.Series:
    raw = pd.read_csv(MACRO_DIR / name, sep=";", encoding="latin-1", header=None, skiprows=1,
                      usecols=[0, 1], names=["date", "value"], dtype=str)
    dates = pd.to_datetime(raw["date"], format=date_format, errors="coerce")
    s = pd.Series(to_number(raw["value"]).to_numpy(), index=dates).dropna()
    return s[s.index.notna()]


def _monthly(s: pd.Series, how: str = "last") -> pd.Series:
    g = s.groupby(s.index.to_period("M"))
    return g.last() if how == "last" else g.mean()


def load_macro() -> pd.DataFrame:
    """Monthly macro table with levels, changes and their lags, indexed by month index.

    Selic is the Copom target on the last day of the month, IPCA the monthly rate (and its 12-month
    accumulation), unemployment the PNAD Contínua rate, GDP the monthly value at current prices deflated
    by the accumulated IPCA, and the exchange rate the monthly mean of the nominal R$/US$ rate.
    """
    selic = _monthly(_read_series("selic.csv", "%d/%m/%Y"), "last")
    ipca_rate = _monthly(_read_series("ipca.csv", "%d/%m/%Y"), "last")
    unemployment = _monthly(_read_series("unemployment.csv", "%m/%Y"), "last")
    gdp_nominal = _monthly(_read_series("gdp_monthly.csv", "%m/%Y"), "last")
    fx = _monthly(_read_series("fx.csv", "%Y/%m"), "mean")

    factor = 1 + ipca_rate / 100
    price_index = factor.cumprod()
    ipca_12m = (factor.rolling(12).apply(np.prod, raw=True) - 1) * 100

    months = pd.period_range("2019-01", "2025-12", freq="M")
    m = pd.DataFrame(index=months)
    m["selic"], m["ipca"], m["ipca_12m"] = selic, ipca_rate, ipca_12m
    m["unemployment"], m["fx"] = unemployment, fx
    m["gdp_real"] = gdp_nominal / price_index
    m["d_selic"] = m["selic"].diff()
    m["d_unemployment"] = m["unemployment"].diff()
    m["fx_mom"] = m["fx"].pct_change(fill_method=None)
    m["gdp_real_mom"] = m["gdp_real"].pct_change(fill_method=None)
    m["gdp_real_3m"] = m["gdp_real"].pct_change(3, fill_method=None)

    cols = {}
    for n in LEVELS:
        cols[n] = m[n]
        for lag in config.MACRO_LEVEL_LAGS:
            cols[f"{n}_lag{lag}"] = m[n].shift(lag)
    for n in CHANGES:
        cols[n] = m[n]
        for lag in config.MACRO_CHANGE_LAGS:
            cols[f"{n}_lag{lag}"] = m[n].shift(lag)
    out = pd.DataFrame(cols, index=months)
    out.insert(0, "month_idx", months.year * 12 + months.month - 1)
    return out.reset_index(drop=True)
