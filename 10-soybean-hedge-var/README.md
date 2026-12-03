# Project 10: Hedging Brazilian soybeans in Chicago, and the VaR of the hedge

**Question:** a producer holds 100,000 bags of soybeans at the port of
Paranagua and is paid in BRL. The BRL price is roughly the Chicago (CBOT)
price in USD times the exchange rate. How much of the price risk does a short
CBOT futures hedge remove, how much does adding a short USD position add, and
does a VaR estimated on the past hold in the following years?

**Short answer:** in the calibration sample the CBOT hedge removes 21% of the
variance and the CBOT + FX hedge removes 56%. The 95% weekly VaR falls 9% and
33%, and the expected shortfall falls 16% and 38%. Out of sample
(2023-2025) effectiveness drops to 14% and 28%, close to the 15% and 30% of a
hedge refitted on those same weeks with hindsight. The frozen VaR passes the
Kupiec test for the unhedged and CBOT portfolios, but the 99% VaR of the
CBOT + FX hedge fails (5 breaches vs 1.6 expected, p = 0.03). The breaches
cluster in weeks when the local port premium fell: basis risk, which no
CBOT or FX hedge covers.

Built as the final project of a graduate course on financial data analysis
with R.

## What this project covers

- Daily-to-weekly panel of three markets with different calendars and closing times
- Minimum-variance hedge ratios by OLS, with Newey-West (HAC) standard errors
- Chronological split: first 70% of weeks estimate (calibration), last 30% test,
  with ratios and VaR frozen at their calibration values
- Normality: Jarque-Bera, Shapiro-Wilk, QQ plots
- Return and risk statistics: annual return and volatility, Sortino, maximum
  drawdown, hedge effectiveness
- VaR and expected shortfall by three methods (historical, normal, bootstrap of
  whole weeks) at 95% and 99%, in BRL for the producer's position
- Backtest: breach counts on the test weeks, Kupiec proportion-of-failures test

## Files

| Path | Purpose |
|------|---------|
| `00_run_all.R` | Runs everything in order |
| `99_tests.R` | Checks with known answers (hedge ratio algebra, omitted FX bias, VaR/ES closed forms, Kupiec and Jarque-Bera behaviour, drawdown on a known path) |
| `01_get_data.R` | Raw CBOT futures and PTAX (downloaded once) and the CEPEA spot file |
| `02_weekly_panel.R` | Weekly panel, log returns, calibration/test split, descriptives, correlations |
| `03_hedge_ratios.R` | Hedge regressions, portfolios, normality, return and risk statistics |
| `04_var_backtest.R` | VaR and ES by three methods, Kupiec backtest, breach dates |
| `R/params.R` | Dates, split, confidence levels, bootstrap size, position, seed |
| `R/get_data.R`, `R/hedge.R`, `R/risk.R`, `R/plots.R`, `R/tables.R` | Helper functions by topic |
| `tabs/` | Result tables as `.rds`, `.csv` and `.tex` |
| `figs/` | Figures (300 dpi) |

Open this folder as the working directory in your IDE and run `00_run_all.R`.
Packages: cli, dplyr, tidyr, purrr, tibble, readr, readxl, janitor, lubridate,
ggplot2, sandwich, lmtest, broom, texreg, knitr, and yfR and GetBCBData for
the downloads.

**Data.**
- CBOT soybean futures, front month `ZS=F`, US cents per bushel (Yahoo Finance via `yfR`).
- PTAX selling rate, BRL per USD (Banco Central SGS series 1, via `GetBCBData`).
- CEPEA/ESALQ Paranagua soybean index, BRL per 60 kg bag. CEPEA does not offer
  an API: download the daily series as Excel from
  <https://www.cepea.org.br/br/indicador/soja.aspx> and save it in `data/raw/`
  (any file name starting with `CEPEA`).

The two downloads run on the first execution and are cached in `data/raw/`.
Weeks end on the last day quoted in all three markets. Futures are converted
to BRL per bag with 60 / 27.2155 bushels per bag. Sample: 521 weekly returns,
2016 to 2025. Calibration: 365 weeks (2016-01-11 to 2023-01-02). Test: 156
weeks (2023-01-09 to 2025-12-29).

## Results

**Hedge ratios** (calibration, Newey-West standard errors, all p < 0.001).

| Portfolio | Futures ratio | FX ratio | R2 | Size for 100,000 bags |
|---|---:|---:|---:|---|
| CBOT hedge | 0.38 | | 0.21 | about 17 contracts of 5,000 bu |
| CBOT + FX hedge | 0.53 | 0.72 | 0.56 | about 23 contracts and BRL 10 million of USD |

The futures ratio rises from 0.38 to 0.53 once the exchange rate enters the
regression. CBOT futures and BRL/USD move in opposite directions (correlation
-0.28): when soybeans rise in Chicago the real tends to appreciate, so the
futures-only slope absorbs part of the FX effect. `99_tests.R` checks this
omitted variable algebra on simulated data. Ratios stay below one because
Paranagua carries a port premium and closes at a different time.

**Normality** (calibration). The hedge lowers excess kurtosis from 1.32 to
0.68 and 0.51, but normality is still rejected at 5% except by Shapiro-Wilk
for the CBOT hedge (p = 0.076). In the hedged portfolios the remaining
departure comes from large gains, not large losses (skewness 0.18 and 0.30).

**Return and risk.**

| Sample | Portfolio | Annual return | Volatility | Sortino | Max drawdown | Effectiveness |
|---|---|---:|---:|---:|---:|---:|
| Calibration | Unhedged | 10.9% | 18.1% | 0.92 | -33.5% | |
| Calibration | CBOT hedge | 8.0% | 16.1% | 0.76 | -28.2% | 21% |
| Calibration | CBOT + FX hedge | 4.1% | 12.1% | 0.53 | -21.5% | 56% |
| Test | Unhedged | -8.0% | 14.1% | -0.69 | -35.3% | |
| Test | CBOT hedge | -3.4% | 13.1% | -0.33 | -28.2% | 14% |
| Test | CBOT + FX hedge | -2.6% | 12.0% | -0.28 | -21.8% | 28% |

The hedge behaves like insurance. Soybeans more than doubled in 2016-2022 and
the short legs cost return. Prices fell in 2023-2025 and the hedge cut the
cumulative loss from -21.3% to -7.6%. The CBOT + FX portfolio kept the same
volatility (12.1% and 12.0%) and drawdown in both samples. Effectiveness fell
because the unhedged position became calmer and because spot decoupled from
the exchange rate (correlation 0.44 to 0.24; spot and futures only 0.45 to
0.39). A hedge refitted on the test weeks reaches R2 of 0.15 and 0.30, so the
frozen ratios were close to the best static hedge available ex post.

**VaR and ES**, weekly, BRL thousand, position of BRL 14.1 million
(historical / normal / bootstrap).

| Portfolio | VaR 95% | VaR 99% | ES 95% | ES 99% |
|---|---|---|---|---|
| Unhedged | 525 / 552 / 511 | 809 / 793 / 879 | 742 / 700 / 727 | 1,069 / 913 / 1,080 |
| CBOT hedge | 478 / 497 / 474 | 745 / 711 / 747 | 626 / 628 / 614 | 813 / 818 / 809 |
| CBOT + FX hedge | 354 / 376 / 353 | 534 / 537 / 562 | 461 / 475 / 461 | 589 / 617 / 593 |

The three methods agree at 95% and keep the same ranking at 99%. ES falls
more than VaR (38% and 45% at 95% and 99% for the CBOT + FX hedge), so the
hedge cuts mostly the extreme losses. At 99% unhedged the normal ES is
BRL 913 thousand against more than BRL 1 million for the historical and
bootstrap ES: the normal model understates the tail.

**Backtest** on the 156 test weeks, historical method.

| Portfolio | 95%: breaches (exp. 7.8) | Kupiec p | 99%: breaches (exp. 1.6) | Kupiec p |
|---|---:|---:|---:|---:|
| Unhedged | 8 | 0.94 | 2 | 0.73 |
| CBOT hedge | 7 | 0.77 | 3 | 0.30 |
| CBOT + FX hedge | 11 | 0.27 | 5 | 0.03 |

The normal method gives the same rejection; the bootstrap VaR is slightly
larger and has 4 breaches (p = 0.10). The breaches of the three portfolios fall
in the same weeks (`tabs/breach_weeks_hist95.csv`): March and April 2023,
when the record Brazilian crop pushed the port premium negative, and January
2024 and January 2025. In those weeks Paranagua fell for local reasons, not
because of Chicago or the dollar. The CBOT + FX portfolio has the smallest VaR
(2.5% a week), so the same basis shock crosses its line more often. Its worst
test week was still the mildest (-6.3% vs -7.7% unhedged): the hedge did not
make risk worse, the 2016-2022 estimate of it was too optimistic.

## Answers

1. **Why Newey-West?** Soybean volatility was much higher in 2020-2022, and
   CEPEA and CBOT close at different times, so part of a week's move shows up
   the next week. OLS slopes are unbiased either way; the HAC errors (4 lags,
   about a month) make the inference valid.
2. **Why a chronological split instead of the full sample?** The producer
   picks the ratio knowing only the past. In sample, effectiveness equals R2 by
   construction and overstates protection (56% vs 28% realised), and a VaR
   tested on its own estimation weeks has about the right breach rate by
   definition.
3. **Why three VaR methods?** Historical assumes no distribution but sees only
   3 or 4 weeks beyond the 99% quantile. Normal is stable but normality is
   rejected. The bootstrap resamples whole weeks and keeps the joint move of
   spot, futures and FX. Agreement across them makes the ranking robust.
4. **Why sell USD if the producer is paid in BRL?** Because the BRL price is
   the USD price times the exchange rate. When the dollar falls, the BRL price
   falls with it.
5. **Limits.** Static ratios (a yearly re-estimated window is the natural
   extension). Only 156 test weeks, so the Kupiec test has little power at 99%.
   `ZS=F` is the front month with no roll adjustment, and roll jumps (July and
   August 2022) add noise that lowers the ratios and R2. The bootstrap draws
   weeks independently and ignores volatility clustering (block bootstrap or
   GARCH). Weekly rebalancing instead of a crop-season hedge, and no
   brokerage, margin or daily settlement costs. No portfolio covers basis risk.
