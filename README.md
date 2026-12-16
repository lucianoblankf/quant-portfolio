# Quant Portfolio

Eleven self-contained projects in quantitative finance, market risk and
econometrics, built on Brazilian market and credit data (plus SPY options for the volatility
smile). Each one writes the core method itself (in projects 9 and 11, the evaluation
around library models), tests it against known answers, runs it on real data, and
reports what the results do and do not show, including the negative ones.

By Luciano Blank Fonseca.

**Languages:** statistics and econometrics in **R**; numerical methods, pricing,
risk engines and machine learning in **Python**.

## Projects

| # | Project | Language | Topics | Headline result |
|---|---------|:---:|--------|-----------------|
| 1 | [Returns and fat tails](01-returns-fat-tails/) | Python + R | Log returns, moments, Jarque-Bera, historical and parametric VaR, ES | Ibovespa excess kurtosis 12; a normal VaR is breached 1.9% of the time at 99% for USD/BRL. The R version reproduces the Python numbers to 4 decimals |
| 2 | [Volatility and VaR backtesting](02-volatility-var-backtesting/) | R | GARCH(1,1) by maximum likelihood, EWMA, Kupiec, Christoffersen, Basel traffic light | At 99%, historical and normal VaR fail the backtest; GARCH-t passes (29 breaches vs 31.6 expected) |
| 3 | [The pre-fixed curve](03-treasury-curve/) | Python | Business-day/252, bootstrapping with coupon bonds, flat-forward, duration, DV01, key-rate DV01 | 8-pillar curve reprices its inputs to the cent; out-of-sample NTN-F cross-check shows 15 to 20 bp of bond-specific basis |
| 4 | [PCA of the yield curve](04-yield-curve-pca/) | R | Constant-maturity curve, PCA on yield changes, level/slope/curvature, factor stress | One factor explains 95% of the variance; three rebuild changes to 0.7 bp |
| 5 | [Option pricing](05-option-pricing/) | Python | Black-Scholes, Greeks, implied vol, Monte Carlo variance reduction, binomial tree, delta hedging, real SPY smile | Hedging error falls as 1/sqrt(n) (measured slope -0.48); SPY implied vol is 24% for low strikes vs 13% for high strikes |
| 6 | [Mini risk engine](06-mini-risk-engine/) | Python | VaR/ES by 4 methods, component VaR, stress tests, backtest | PETR4 is 21% of the portfolio and 43% of the risk; the 500-day window halves the VaR because it excludes 2020 |
| 7 | [Cointegration and pairs trading](07-pairs-cointegration/) | R | Engle-Granger, half-life, z-score strategy, out-of-sample stability | Honest negative result: 1 of 6 selected pairs still cointegrated; the strategy loses 0.9% a year after costs |
| 8 | [Selic, inflation and the Taylor rule](08-selic-ipca-taylor/) | R | HAC regression, structural breaks, Johansen, VAR from scratch, Granger, IRF | Smoothing 0.97, long-run inflation response 1.7, breaks in 2006 and 2017; the price puzzle appears in the IRF |
| 9 | [ML vs HAR for volatility](09-ml-volatility-forecast/) | Python | Walk-forward ML, QLIKE, Diebold-Mariano, permutation importance | Trees do not beat HAR and fail in the 2020 crash; a leverage feature helps the linear model |
| 10 | [Soybean hedge and VaR](10-soybean-hedge-var/) | R | Minimum-variance hedge with CBOT futures and USD, Newey-West, calibration/test split, VaR and ES by 3 methods, Kupiec | Adding the USD leg lifts hedge effectiveness from 21% to 56% and cuts the 95% VaR by 33%; out of sample the 99% VaR of that hedge fails on basis risk (5 breaches vs 1.6 expected) |
| 11 | [Forecasting over-90 delinquency](11-delinquency-scr-forecast/) | Python | Segment panel from the central bank credit register (SCR.data), temporal partitions, isotonic calibration, segment bootstrap, persistence benchmark | Repeating today's delinquency rate already scores PR-AUC 0.904; the random forest adds 0.047 (95% interval 0.039 to 0.056), the logit 0.008, macro variables nothing; for entry into the risk range the forest scores 0.51 against 0.44 |

## Repository layout

Every project is a folder that runs on its own, with the project folder as the working directory:

```text
quant-portfolio/
├── README.md                          this file
├── requirements.txt                   Python dependencies (projects 1, 3, 5, 6, 9, 11)
├── 01-returns-fat-tails/              Python, with an R version in r/
├── 02-volatility-var-backtesting/     R
├── 03-treasury-curve/                 Python
├── 04-yield-curve-pca/                R
├── 05-option-pricing/                 Python
├── 06-mini-risk-engine/               Python
├── 07-pairs-cointegration/            R
├── 08-selic-ipca-taylor/              R
├── 09-ml-volatility-forecast/         Python
├── 10-soybean-hedge-var/              R
└── 11-delinquency-scr-forecast/       Python
```

Inside a Python project (the R projects have the same shape, with helper functions in `R/` and, in
projects 2 and 10, a `99_tests.R`):

```text
11-delinquency-scr-forecast/
├── 00_run_all.py        runs the tests, then the numbered scripts in order
├── 01_get_data.py ...   one step per script: data, models, evaluation, robustness, figures
├── src/                 helper modules, one file per topic
├── tests/               pytest checks on known answers and on past mistakes
├── inputs/              the data used in the run (project 11 only, see Data sources)
├── data/                raw and processed data, created on the first run, not versioned
├── tabs/                result tables as .csv, .tex and .html
└── figs/                figures, 300 dpi
```

## Data sources

- Yahoo Finance (`yfinance` in Python, `quantmod` and `yfR` in R): Ibovespa, USD/BRL, Brazilian stocks, SPY options, CBOT soybean futures
- Tesouro Transparente: Tesouro Direto prices and yields (LTN, NTN-F), used in projects 3, 4 and 6
- Banco Central do Brasil, SGS API: Selic, IPCA, IBC-Br, exchange rate (projects 8 and 10)
- CEPEA/ESALQ: Paranagua soybean spot index, downloaded by hand from the CEPEA site (project 10)
- Banco Central do Brasil, SCR.data (open data on credit operations, aggregated by state, credit type and borrower size), plus monthly Selic, IPCA, unemployment, GDP and exchange-rate series (project 11)

Raw downloads are cached in each project's `data/` folder (not versioned); the
scripts fetch them on first run. Tables and figures are versioned in `tabs/` and
`figs/`. Project 11 is the exception: the monthly SCR.data files are about 300 MB each, so
the aggregate and the macro series used in the run are versioned in its `inputs/` folder.

## Setup

Python 3.12:

```bash
conda create -n quant python=3.12
conda activate quant
pip install -r requirements.txt
```

The requirements are not pinned. The tests of all six Python projects pass with Python 3.12, pandas 3.1,
scikit-learn 1.10 and plotnine 0.15.

R 4.5 or later:

```r
install.packages(c("quantmod", "moments", "tseries", "urca", "sandwich", "lmtest",
                   "car", "strucchange", "ggplot2", "dplyr", "tidyr", "jsonlite",
                   "cli", "purrr", "readr", "readxl", "tibble", "janitor", "lubridate",
                   "broom", "texreg",
                   "knitr", "yfR", "GetBCBData"))
```

## Running a project

Python projects (1, 3, 5, 6, 9, 11) follow one layout: numbered scripts in the project root,
helper modules in `src/` (one file per topic), tests in `tests/`, raw data in `data/raw/`,
processed data in `data/processed/` (parquet), tables in `tabs/` and figures in `figs/`
(plotnine, 300 dpi). Open the project folder in your IDE as the working directory and run
`00_run_all.py`, which runs the tests first and then the scripts in order.

R projects (2, 4, 7, 8, 10 and the R version of 1, in `01-returns-fat-tails/r/`) follow one
layout: numbered scripts in the project root, helper functions in `R/` (one file per
topic), raw data in `data/raw/`, processed data in `data/processed/`, tables in `tabs/`
and figures in `figs/`. Open the project folder in your IDE as the working directory
and run `00_run_all.R`. Projects 2 and 10 also have `99_tests.R` with checks on known answers.

Test counts: project 1: 17, project 3: 13, project 5: 24, project 6: 15,
project 9: 8, project 11: 8 (pytest); project 2: 8 checks, project 10: 17 checks (`99_tests.R`).

## How the projects are built

1. Write the method from scratch, with the formulas in the docstring.
2. Test it against a known answer (textbook values, closed forms, simulated data
   with known parameters) before looking at any real data.
3. Apply it to real data with a design that separates estimation from
   evaluation (rolling windows, formation/trading split, walk-forward).
4. Report the result as found. Several projects end with a finding that is
   not flattering to the method, and the README says so.
