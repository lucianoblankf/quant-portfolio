# Project 11: Forecasting over-90 delinquency with SCR.data

**Question:** do logistic regression and random forest forecast next month's over-90
delinquency of Brazilian credit segments better than a rule that just repeats today's rate?

**Short answer:** the random forest does, by a modest margin; the logit barely does. Repeating
today's delinquency rate already scores a PR-AUC of 0.904 on the test months, because 92% of the segments
in the risk range stay there. The random forest adds 0.047 (95% interval 0.039 to 0.056); the logit adds 0.008
and is no better than a logit that uses only today's rate. Macroeconomic variables add nothing. The
gain is largest where persistence cannot help: predicting which segments will *enter* the risk range.

This project is the rebuilt, corrected version of an MBA thesis (USP/ESALQ). The first version reported
a logit PR-AUC of 0.90 as a result; adding the persistence benchmark showed that number comes almost
entirely from persistence, and the thesis text was rewritten from the corrected numbers.

## What this project covers

- A segment-month panel from the Banco Central do Brasil credit register (SCR.data): 2,888 segments
  (state x credit type x borrower size), 54 months, 2021-01 to 2025-06
- An event defined at the segment level: delinquency rate at t+1 at or above the 80th percentile of the
  training targets (10.05%); a second event, *entry* into the risk range, for segments below the cut at t
- Features built on the monthly calendar of each segment (a test proves a missing month gives a missing
  lag, not the lag of the previous row), a label that is never zero by default, and five macro series
- Four time partitions by target month: training (hyperparameters), calibration, validation (alert
  threshold), test (used once, 2025-01 to 2025-06)
- Models: logit, random forest, gradient boosting, isotonic calibration; benchmarks: persistence,
  a minimal logit (today's rate plus segment categories), versions without macro variables
- Confidence intervals by resampling whole segments (500 draws) and paired differences from the same draws
- Alert criteria, calibration, descriptive cuts, stability across seeds, permutation importance by group

## Files

| Path | Purpose |
|------|---------|
| `00_run_all.py` | Runs the tests, then the numbered scripts in order |
| `01_get_data.py` | Segment-month table (versioned aggregate or rebuilt from the raw files), macro series, dataset and partitions |
| `02_models.py` | Temporal grid search, fit, isotonic calibration, predictions for both events |
| `03_evaluation.py` | Accuracy with intervals, paired differences, calibration effect, alert criteria, monthly series, cuts |
| `04_robustness.py` | Persistence statistics, stability across seeds, permutation importance by feature group |
| `05_figures.py` | Figures in `figs/` (plotnine, 300 dpi) |
| `src/data.py`, `src/features.py` | SCR.data aggregation and macro series; features, label, partitions |
| `src/models.py`, `src/evaluation.py`, `src/plots.py`, `src/reporting.py`, `src/config.py` | Pipelines and calibration; metrics, bootstrap, thresholds; plots; console and tables; parameters and seed |
| `tests/test_credit.py` | 8 tests: calendar lags, no zero label for a missing t+1, partitions in order, event cut uses training only, number parsing, text repair, bootstrap, top-share alert |
| `inputs/` | The data used in the run (see below) |
| `tabs/` | Result tables as `.csv`, `.tex` and `.html` |

Open the project folder in your IDE (working directory = project root) and run `00_run_all.py`. About ten
minutes, mostly the random forest grid search and the bootstrap. Parameters and the seed are in `src/config.py`.
Needs: numpy, pandas, scikit-learn, plotnine, pyarrow, rich, jinja2, pytest.

## Data

The monthly SCR.data files are about 300 MB each, so the run uses `inputs/scr_aggregated.parquet`
(152,814 rows, the sums by month, state, credit type and borrower size) and the five public monthly macro
series in `inputs/macro/` (Selic target, IPCA, unemployment rate, monthly GDP at current prices, monthly mean of the
nominal R$/US$ rate). To rebuild the aggregate, download the monthly files from
https://dadosabertos.bcb.gov.br/dataset/scr_data, convert them to parquet named `planilha_YYYYMM*.parquet`, and run
`SCR_PARQUET_DIR=<folder> python 01_get_data.py`. The aggregation was rebuilt from the raw files and gives the same table.

Definitions follow the SCR.data methodology: the delinquency rate is the *carteira inadimplida arrastada*
(operations with any instalment more than 90 days late, whole balance) over the active portfolio. Monthly GDP is
deflated by accumulated IPCA. 2020 is excluded by design (pandemic distortions in credit series).

## Results

Test months (2025-01 to 2025-06, 17,030 segment-months, event rate 24.7%); intervals from resampling segments:

| Model | PR-AUC | 95% interval | ROC-AUC | Brier |
|---|---:|:---:|---:|---:|
| Persistence (today's rate) | 0.904 | 0.891 to 0.916 | 0.971 | n/a |
| Minimal logit | 0.914 | 0.903 to 0.924 | 0.975 | 0.0428 |
| Logit | 0.912 | 0.900 to 0.923 | 0.975 | 0.0452 |
| **Random forest** | **0.951** | 0.944 to 0.957 | 0.986 | 0.0365 |
| Gradient boosting | 0.955 | 0.949 to 0.961 | 0.987 | 0.0360 |
| Logit without macro | 0.911 | 0.899 to 0.921 | 0.975 | 0.0462 |
| Random forest without macro | 0.954 | 0.948 to 0.961 | 0.986 | 0.0365 |

Paired differences in PR-AUC, same draws: random forest minus persistence 0.047 (0.039 to 0.056); random forest
minus logit 0.039 (0.032 to 0.046); logit minus persistence 0.008 (0.001 to 0.014); logit minus minimal logit
-0.002 (-0.007 to 0.002); random forest minus its no-macro version -0.003 (-0.005 to -0.002).

Why persistence is hard to beat: in the test months 88.0% of the events were segments already in the risk range
at t, and 92.3% of the segments in the range at t were still there at t+1 (validation: 93.3% and 91.9%).

**Entry into the risk range** (segments below the cut at t; event rate 3.9% in the test months, 1.7% in validation):

| Model | PR-AUC | 95% interval | ROC-AUC |
|---|---:|:---:|---:|
| Persistence | 0.440 | 0.393 to 0.489 | 0.859 |
| Logit | 0.437 | 0.394 to 0.480 | 0.932 |
| **Random forest** | **0.508** | 0.467 to 0.550 | 0.952 |
| Gradient boosting | 0.494 | 0.451 to 0.538 | 0.954 |

Random forest minus persistence: 0.067 (0.028 to 0.105); the same sign in validation (0.068, 0.013 to 0.111).
The PR-AUC of test and validation is not comparable (the event rate more than doubled).

Other findings:

- **Alerts barely improve.** Flagging the 20% highest-risk segments of each month, the random forest has precision 0.945 and
  recall 0.765, against 0.933 and 0.755 for persistence. At p >= 0.5 the F1 is 0.903 against 0.901 for the rule "rate at t >= cut".
- **Calibration helps trees, not the logit.** Isotonic calibration lowers the Brier score of the random forest (0.0374 to 0.0365) and of
  boosting (0.0376 to 0.0360) and raises the logit's (0.0445 to 0.0452). The calibrated random forest underestimates in the test
  months (mean probability 0.233 against an event rate of 0.247), because delinquency rose after the calibration year.
- **What the forest uses.** Shuffling the 15 credit-rate features drops the validation PR-AUC by 0.744; the five size and growth
  features by 0.005; state, credit type and size by 0.001; the 45 macro features by 0.00005.
- **Seeds.** The test PR-AUC of the random forest moves between 0.950 and 0.952 across five seeds.
- **Descriptive cuts (test months).** Event rate by region: North 29.4%, Northeast 27.8%, Central-West 22.2%, Southeast
  20.9%, South 13.6%. Among companies it falls with size: micro 25.2%, small 20.8%, medium 10.3%, large 2.6%.
  These describe where the event happens; they do not explain why, since the event is defined by the level of the rate.

Figures: `figs/pr_curves_level.png`, `figs/pr_curves_entry.png`, `figs/pr_auc_differences.png`, `figs/calibration.png`,
`figs/monthly_series.png`, `figs/group_importance.png`.

## Answers

1. **Why report persistence?** A segment's delinquency rate moves slowly, so a model can score well by repeating it. A forecasting
   benchmark that repeats the last value is the standard check; without it, the logit's 0.91 looked like a result.
2. **Why does the random forest win?** It uses the credit-rate features (today's rate, overdue and problem-asset rates, and their lags)
   and little else. The gap to the logit is consistent with non-linear relations between those rates and the event, which a linear
   specification cannot represent, but the experiment does not isolate that explanation.
3. **Why no macro effect?** The sample has 54 months and the macro series are identical across segments in a month, so the training
   partition holds only 23 distinct values of each. The lagged credit rates may already carry the cycle, and the effect may need a
   horizon longer than one month. None of this was tested; the result is only that these variables add nothing here.
4. **Is the gain useful?** In ranking and in forecasting entries, yes. In a fixed 20% alert it is about one percentage point, and the
   value depends on the cost of each error, which was not estimated.
5. **Limits.** Aggregated segments, not loans, so probabilities refer to segments; six test months in a period of rising delinquency;
   unemployment and GDP are published with a lag but used as if known at t; monthly GDP is not seasonally adjusted; the bootstrap does not
   capture shocks common to all segments in a month; segments are weighted equally whatever the size of the portfolio.
