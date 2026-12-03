# 99: sanity checks with known answers (hedge ratio algebra, VaR/ES formulas, test behaviour).

source("R/params.R")
source("R/hedge.R")
source("R/risk.R")

cli::cli_h1("Tests")

check <- function(condition, message) {
  if (!isTRUE(condition)) {
    cli::cli_abort("FAILED: {message}")
  }
  cli::cli_alert_success(message)
}

set.seed(1)

# 1. The minimum-variance hedge ratio is cov(spot, fut) / var(fut), and the hedged
#    variance falls by exactly R2 in sample.
n <- 5000
r_fut <- stats::rnorm(n, sd = 0.03)
r_fx <- -0.3 * r_fut + stats::rnorm(n, sd = 0.02)
r_spot <- 0.5 * r_fut + 0.7 * r_fx + stats::rnorm(n, sd = 0.015)
fit <- stats::lm(r_spot ~ r_fut)
h <- stats::coef(fit)[["r_fut"]]
check(abs(h - stats::cov(r_spot, r_fut) / stats::var(r_fut)) < 1e-12, "Hedge ratio = cov / var")
check(
  abs(1 - stats::var(r_spot - h * r_fut) / stats::var(r_spot) - summary(fit)$r.squared) < 1e-12,
  "In-sample variance reduction = R2"
)

# 2. Two-instrument regression recovers known ratios, and omitting the exchange
#    rate biases the futures ratio when futures and FX are correlated.
fit2 <- stats::lm(r_spot ~ r_fut + r_fx)
check(
  abs(stats::coef(fit2)[["r_fut"]] - 0.5) < 0.02 && abs(stats::coef(fit2)[["r_fx"]] - 0.7) < 0.03,
  "Regression on futures and FX recovers 0.5 and 0.7"
)
check(abs(h - (0.5 - 0.3 * 0.7)) < 0.03, "Futures-only ratio absorbs the FX effect (0.5 - 0.3 * 0.7)")

# 3. Portfolios are built as spot minus ratio times the hedge legs.
toy <- tibble::tibble(week = as.Date("2020-01-06"), sample = "calibration",
                      r_spot = 0.02, r_fut = 0.01, r_fx = -0.01)
toy_ratios <- tibble::tibble(h_fut_1 = 0.4, h_fut_2 = 0.5, h_fx_2 = 0.7)
p <- build_portfolios(toy, toy_ratios)
check(
  isTRUE(all.equal(p$ret, c(0.02, 0.02 - 0.4 * 0.01, 0.02 - 0.5 * 0.01 + 0.7 * 0.01))),
  "Portfolio returns follow the hedge formulas"
)

# 4. VaR and ES formulas.
z <- stats::rnorm(1e6)
check(abs(var_normal(c(-1, 1), 0.95) - stats::qnorm(0.95) * stats::sd(c(-1, 1))) < 1e-12,
      "Normal VaR = 1.645 sigma at 95% with zero mean")
check(abs(var_historical(z, 0.99) - 2.326) < 0.01, "Historical VaR of N(0,1) at 99% is 2.326")
check(abs(es_historical(z, 0.975) - es_normal(z, 0.975)) < 0.01, "Historical ES of N(0,1) matches the closed form")
check(abs(es_normal(z, 0.975) - stats::dnorm(stats::qnorm(0.975)) / 0.025) < 0.01, "Normal ES at 97.5% is 2.338")
check(es_historical(z, 0.95) > var_historical(z, 0.95), "ES exceeds VaR")

# 5. Kupiec behaves as the theory says.
check(abs(kupiec_pvalue(10, 1000, 0.99) - 1) < 1e-9, "Kupiec p = 1 when the breach rate equals 1 - conf")
check(kupiec_pvalue(30, 1000, 0.99) < 0.001, "Kupiec rejects 3% breaches at a 99% VaR")
check(kupiec_pvalue(0, 156, 0.95) < 0.001, "Kupiec rejects zero breaches when 7.8 are expected")

# 6. Jarque-Bera accepts normal data and rejects fat tails.
check(jarque_bera(stats::rnorm(5000))$p_value > 0.01, "Jarque-Bera accepts normal data")
check(jarque_bera(stats::rt(5000, df = 4))$p_value < 0.001, "Jarque-Bera rejects Student-t with 4 df")

# 7. Statistics on a series with a known path.
r <- log(c(1.1, 0.8, 1.2))  # value path 1 -> 1.1 -> 0.88 -> 1.056
s <- portfolio_stats(r)
check(abs(s$cum_return - 0.056) < 1e-12, "Cumulative return of 1.1 * 0.8 * 1.2")
check(abs(s$max_drawdown - (-0.2)) < 1e-12, "Max drawdown from 1.1 to 0.88 is -20%")

cli::cli_alert_success("All tests passed")
