"""Plot helpers for project 11 (plotnine)."""

import pandas as pd
from plotnine import (
    aes,
    coord_flip,
    element_blank,
    element_text,
    facet_wrap,
    geom_abline,
    geom_col,
    geom_hline,
    geom_line,
    geom_path,
    geom_point,
    geom_pointrange,
    geom_vline,
    ggplot,
    labs,
    scale_color_manual,
    scale_x_continuous,
    theme,
    theme_minimal,
)
from sklearn.metrics import precision_recall_curve

COLORS = {"Random Forest": "#4C78A8", "Logit": "#E45756", "Persistence": "#555555", "Gradient boosting": "#54A24B"}
LABELS = {"random_forest": "Random Forest", "logit": "Logit", "persistence": "Persistence",
          "gradient_boosting": "Gradient boosting"}


def base_theme():
    """Minimal theme shared by all figures: legend at the bottom without a title, modest plot title."""
    return theme_minimal() + theme(legend_position="bottom", legend_title=element_blank(),
                                   plot_title=element_text(size=11))


EVENT_LABELS = {"level": "Event: high level at t+1", "entry": "Event: entry into the risk range"}


def plot_pr_curves(pred: pd.DataFrame, title: str):
    """Precision-recall curves on the test partition; the dashed line is the event rate."""
    test = pred[pred["partition"] == "test"]
    frames = []
    for key in ("random_forest", "logit", "persistence"):
        precision, recall, _ = precision_recall_curve(test["y"], test[f"p_{key}"])
        frames.append(pd.DataFrame({"recall": recall, "precision": precision, "model": LABELS[key]}))
    return (
        ggplot(pd.concat(frames), aes("recall", "precision", color="model"))
        + geom_path(size=0.9)
        + geom_hline(yintercept=float(test["y"].mean()), linetype="dashed", color="#999999")
        + scale_color_manual(values=COLORS)
        + labs(title=title, x="Recall", y="Precision", color=None)
        + base_theme()
    )


def plot_differences(diffs_level: pd.DataFrame, diffs_entry: pd.DataFrame):
    """Paired PR-AUC differences on the test partition with 95% segment-bootstrap intervals."""
    names = {("random_forest", "persistence"): "RF minus persistence", ("random_forest", "logit"): "RF minus logit",
             ("logit", "persistence"): "Logit minus persistence"}
    frames = []
    for label, d in ((EVENT_LABELS["level"], diffs_level), (EVENT_LABELS["entry"], diffs_entry)):
        d = d[(d["sample"] == "test") & (d["metric"] == "pr_auc")]
        for (a, b), text in names.items():
            r = d[(d["a"] == a) & (d["b"] == b)].iloc[0]
            frames.append({"experiment": label, "comparison": text, "difference": r["difference"],
                           "lo": r["ci_lo"], "hi": r["ci_hi"]})
    frame = pd.DataFrame(frames)
    frame["comparison"] = pd.Categorical(frame["comparison"], categories=list(names.values())[::-1], ordered=True)
    frame["experiment"] = pd.Categorical(frame["experiment"], categories=list(EVENT_LABELS.values()), ordered=True)
    return (
        ggplot(frame, aes("comparison", "difference", ymin="lo", ymax="hi"))
        + geom_hline(yintercept=0, color="black")
        + geom_pointrange(color="#4C78A8")
        + coord_flip()
        + facet_wrap("experiment", scales="free_x")
        + labs(title="Test-set PR-AUC differences (95% interval)", x="", y="Difference in PR-AUC")
        + base_theme()
    )


def plot_calibration(bins_rf: pd.DataFrame, bins_logit: pd.DataFrame):
    """Reliability curve on the test partition, by decile of predicted probability."""
    frame = pd.concat([bins_rf.assign(model="Random Forest"), bins_logit.assign(model="Logit")])
    return (
        ggplot(frame, aes("mean_prob", "observed_rate", color="model"))
        + geom_abline(slope=1, intercept=0, linetype="dashed", color="#999999")
        + geom_line(size=0.8)
        + geom_point(size=2)
        + scale_color_manual(values=COLORS)
        + labs(title="Calibration on the test partition", x="Mean predicted probability", y="Observed event rate", color=None)
        + base_theme()
    )


def plot_monthly(series: pd.DataFrame):
    """Observed event rate against the share flagged by each rule, validation and test months."""
    cols = {"event_rate": "Observed event rate", "alert_random_forest": "Random Forest alert (p >= 0.5)",
            "alert_logit": "Logit alert (p >= 0.5)", "persistence_rule": "Persistence rule"}
    long = series.melt(id_vars=["sample", "month"], value_vars=list(cols), var_name="series", value_name="share")
    long["series"] = long["series"].map(cols)
    months = sorted(series["month"].unique())
    long["t"] = long["month"].map({m: i + 1 for i, m in enumerate(months)})
    first_test = months.index(series.loc[series["sample"] == "test", "month"].min()) + 1
    return (
        ggplot(long, aes("t", "share", color="series", group="series"))
        + geom_vline(xintercept=first_test - 0.5, linetype="dotted", color="#999999")
        + scale_x_continuous(breaks=list(range(1, len(months) + 1)), labels=months)
        + geom_line(size=0.8)
        + geom_point(size=1.5)
        + scale_color_manual(values={"Observed event rate": "black", "Random Forest alert (p >= 0.5)": COLORS["Random Forest"],
                                     "Logit alert (p >= 0.5)": COLORS["Logit"], "Persistence rule": COLORS["Persistence"]})
        + labs(title="Segments in the risk range by target month (test starts at the dotted line)",
               x="", y="Share of segments", color=None)
        + base_theme()
        + theme(axis_text_x=element_text(angle=45, hjust=1))
    )


def plot_importance(importance: pd.DataFrame):
    """Permutation importance by feature group, both experiments."""
    frame = importance.copy()
    frame["group"] = pd.Categorical(frame["group"], categories=frame.groupby("group")["pr_auc_drop"].max().sort_values().index,
                                    ordered=True)
    frame["experiment"] = pd.Categorical(frame["experiment"].map(EVENT_LABELS), categories=list(EVENT_LABELS.values()),
                                         ordered=True)
    return (
        ggplot(frame, aes("group", "pr_auc_drop"))
        + geom_col(fill="#4C78A8")
        + coord_flip()
        + facet_wrap("experiment", scales="free_x")
        + labs(title="Random Forest: PR-AUC lost when a feature group is shuffled (validation)", x="", y="Drop in PR-AUC")
        + base_theme()
    )

