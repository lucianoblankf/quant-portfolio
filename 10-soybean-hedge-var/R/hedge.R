# Hedge regressions, producer portfolios and their statistics.

#' Coefficient table with Newey-West (HAC) standard errors, 4 weekly lags.
newey_west <- function(model, lag = 4) {
  lmtest::coeftest(model, vcov. = sandwich::NeweyWest(model, lag = lag, prewhite = FALSE))
}

#' Weekly log return of the three producer portfolios.
#'   Unhedged:        r_spot
#'   CBOT hedge:      r_spot - h * r_fut
#'   CBOT + FX hedge: r_spot - h1 * r_fut - h2 * r_fx
#' `ratios` holds h (h_fut_1) from the futures-only regression and h1, h2
#' (h_fut_2, h_fx_2) from the regression on futures and the exchange rate.
build_portfolios <- function(returns, ratios) {
  returns |>
    dplyr::transmute(
      week,
      sample,
      "Unhedged"        = r_spot,
      "CBOT hedge"      = r_spot - ratios$h_fut_1 * r_fut,
      "CBOT + FX hedge" = r_spot - ratios$h_fut_2 * r_fut - ratios$h_fx_2 * r_fx
    ) |>
    tidyr::pivot_longer(-c(week, sample), names_to = "portfolio", values_to = "ret") |>
    dplyr::mutate(portfolio = factor(portfolio, levels = portfolio_names))
}

skewness <- function(x) mean((x - mean(x))^3) / mean((x - mean(x))^2)^1.5

excess_kurtosis <- function(x) mean((x - mean(x))^4) / mean((x - mean(x))^2)^2 - 3

#' Jarque-Bera normality test: JB = n/6 * (S^2 + K^2/4), chi-squared with 2 df.
jarque_bera <- function(x) {
  jb <- length(x) / 6 * (skewness(x)^2 + excess_kurtosis(x)^2 / 4)
  list(statistic = jb, p_value = stats::pchisq(jb, df = 2, lower.tail = FALSE))
}

#' Return and risk statistics of a weekly log return series (52 weeks a year).
#' Sortino uses the downside deviation with a zero target. Drawdown is measured
#' on the cumulative log return and reported as a simple return.
portfolio_stats <- function(r) {
  m <- mean(r)
  s <- stats::sd(r)
  cum <- c(0, cumsum(r))
  tibble::tibble(
    n               = length(r),
    ann_return      = m * 52,
    cum_return      = exp(sum(r)) - 1,
    ann_vol         = s * sqrt(52),
    return_to_risk  = m * 52 / (s * sqrt(52)),
    sortino         = m * 52 / (sqrt(mean(pmin(r, 0)^2)) * sqrt(52)),
    max_drawdown    = exp(min(cum - cummax(cum))) - 1,
    worst_week      = min(r),
    skewness        = skewness(r),
    excess_kurtosis = excess_kurtosis(r)
  )
}
