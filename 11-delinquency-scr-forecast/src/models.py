"""Pipelines, temporal hyperparameter search and isotonic calibration."""

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src import config

# Penalty strength of the logit: scikit-learn >= 1.10 uses `alpha` (= 1 / C) and deprecates `C`.
_STRENGTHS = [0.01, 0.1, 1.0, 10.0]                                   # values of C
_LOGIT_GRID = ({"clf__alpha": [1 / c for c in _STRENGTHS]} if "alpha" in LogisticRegression().get_params()
               else {"clf__C": _STRENGTHS})

GRIDS = {
    "logit": _LOGIT_GRID,
    "random_forest": {"clf__min_samples_leaf": [20, 50, 100], "clf__max_depth": [None, 12]},
    "gradient_boosting": {"clf__learning_rate": [0.05, 0.1], "clf__max_leaf_nodes": [15, 31]},
}


def _estimator(model: str, seed: int = config.SEED):
    if model == "logit":
        return LogisticRegression(max_iter=5000, solver="lbfgs")
    if model == "random_forest":
        return RandomForestClassifier(n_estimators=300, max_features="sqrt", n_jobs=-1, random_state=seed)
    if model == "gradient_boosting":
        return HistGradientBoostingClassifier(max_iter=200, l2_regularization=1.0, random_state=seed)
    raise ValueError(model)


def build_pipeline(model: str, num_cols: list[str], cat_cols: list[str], seed: int = config.SEED) -> Pipeline:
    """Median imputation (fitted on the training rows only) and scaling for the logit only."""
    num_steps = [("imp", SimpleImputer(strategy="median", add_indicator=True))]
    if model == "logit":
        num_steps.append(("scale", StandardScaler()))
    blocks = [("num", Pipeline(num_steps), num_cols)]
    if cat_cols:
        blocks.insert(0, ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols))
    return Pipeline([("pre", ColumnTransformer(blocks, remainder="drop")), ("clf", _estimator(model, seed))])


def fit_with_search(pipe: Pipeline, grid: dict, X, y, n_splits: int = 4) -> GridSearchCV:
    """Grid search with expanding-window temporal splits; X must be sorted by month."""
    search = GridSearchCV(pipe, grid, scoring="average_precision", cv=TimeSeriesSplit(n_splits=n_splits),
                          n_jobs=1, refit=True)
    return search.fit(X, y)


def fit_model(model: str, num_cols: list[str], cat_cols: list[str], grid: dict | None, train, calib,
              params: dict | None = None, seed: int = config.SEED):
    """Fit on the training rows (searching `grid`, or using fixed `params`), then calibrate on `calib`.

    Returns (fitted pipeline, calibrator, parameters used, temporal-CV PR-AUC or NaN).
    """
    feats = cat_cols + num_cols
    pipe = build_pipeline(model, num_cols, cat_cols, seed)
    if params is None:
        search = fit_with_search(pipe, grid, train[feats], train["y"])
        fitted, params, cv = search.best_estimator_, search.best_params_, search.best_score_
    else:
        pipe.set_params(**params)
        fitted, cv = pipe.fit(train[feats], train["y"]), np.nan
    raw = fitted.predict_proba(calib[feats])[:, 1]
    return fitted, IsotonicCalibrator().fit(raw, calib["y"]), params, cv


class IsotonicCalibrator:
    """Isotonic regression fitted on the scores of an already trained model."""

    def fit(self, p, y):
        self.iso_ = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(p, y)
        return self

    def predict(self, p):
        return np.clip(self.iso_.predict(p), 0.0, 1.0)
