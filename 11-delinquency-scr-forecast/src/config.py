"""Parameters shared by the scripts (edit here, no command-line arguments)."""

SEED = 42                       # random_state of the tree models
STABILITY_SEEDS = [42, 43, 44, 45, 46]
N_BOOTSTRAP = 500               # segment-level bootstrap draws for the confidence intervals

KEY = ["state", "credit_type", "borrower_size"]   # a "segment" is one combination of these three

# Partitions are defined by the TARGET month (t+1). No step uses data from a later partition.
FIRST_ORIGIN_MONTH = "2022-01"  # first month with a 12-month lag available
TRAIN_END = "2023-12"           # training and hyperparameter search (targets up to Dec 2023)
CALIBRATION = ("2024-01", "2024-08")
VALIDATION = ("2024-09", "2024-12")
TEST = ("2025-01", "2025-06")   # used once

EVENT_PERCENTILE = 0.80         # event: delinquency rate at t+1 at or above the training 80th percentile
TOP_SHARE = 0.20                # operational alert: the 20% highest-risk segments of each month

CREDIT_LAGS = (1, 3, 6, 12)
MACRO_LEVEL_LAGS = (1, 3, 6, 12)
MACRO_CHANGE_LAGS = (1, 3, 6)

# Brazilian regions by state, used for the descriptive cuts
REGION = {
    "AC": "North", "AM": "North", "AP": "North", "PA": "North", "RO": "North", "RR": "North", "TO": "North",
    "AL": "Northeast", "BA": "Northeast", "CE": "Northeast", "MA": "Northeast", "PB": "Northeast",
    "PE": "Northeast", "PI": "Northeast", "RN": "Northeast", "SE": "Northeast",
    "DF": "Central-West", "GO": "Central-West", "MS": "Central-West", "MT": "Central-West",
    "ES": "Southeast", "MG": "Southeast", "RJ": "Southeast", "SP": "Southeast",
    "PR": "South", "RS": "South", "SC": "South",
}


def month_index(text: str) -> int:
    """'2024-03' -> integer month index (year * 12 + month - 1)."""
    year, month = text.split("-")
    return int(year) * 12 + int(month) - 1
