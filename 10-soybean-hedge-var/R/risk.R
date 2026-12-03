# VaR, expected shortfall, bootstrap and the Kupiec backtest.
# VaR and ES are positive losses, as a fraction of the position.

var_historical <- function(r, conf) {
  -stats::quantile(r, probs = 1 - conf, names = FALSE)
}

es_historical <- function(r, conf) {
  cut <- stats::quantile(r, probs = 1 - conf, names = FALSE)
  -mean(r[r <= cut])
}

#' Normal VaR: -(mu + z * sigma), with z the (1 - conf) normal quantile.
var_normal <- function(r, conf) {
  -(mean(r) + stats::qnorm(1 - conf) * stats::sd(r))
}

#' Normal ES: -(mu - sigma * phi(z) / (1 - conf)).
es_normal <- function(r, conf) {
  z <- stats::qnorm(1 - conf)
  -(mean(r) - stats::sd(r) * stats::dnorm(z) / (1 - conf))
}

#' Kupiec proportion-of-failures test. Returns the p-value of
#' LR = -2 * [logL(p) - logL(x/n)], chi-squared with 1 df.
kupiec_pvalue <- function(breaches, n, conf) {
  p <- 1 - conf
  loglik <- function(q) {
    (n - breaches) * log(1 - q) + if (breaches > 0) breaches * log(q) else 0
  }
  lr <- -2 * (loglik(p) - loglik(breaches / n))
  stats::pchisq(lr, df = 1, lower.tail = FALSE)
}

#' Bootstrap: draw whole calibration weeks with replacement, so the spot,
#' futures and exchange rate returns of a week stay together.
bootstrap_portfolios <- function(calibration, ratios, n_boot) {
  calibration[sample(nrow(calibration), n_boot, replace = TRUE), ] |>
    build_portfolios(ratios)
}

#' VaR and ES of one portfolio, level and method, estimated on the calibration
#' weeks (or the bootstrap draws), with breaches counted on the test weeks.
risk_one <- function(portfolio, conf, method, portfolios, simulated) {
  calib <- portfolios$ret[portfolios$portfolio == portfolio & portfolios$sample == "calibration"]
  test  <- portfolios$ret[portfolios$portfolio == portfolio & portfolios$sample == "test"]
  sim   <- simulated$ret[simulated$portfolio == portfolio]

  if (method == "Normal") {
    var <- var_normal(calib, conf)
    es  <- es_normal(calib, conf)
  } else {
    base <- if (method == "Bootstrap") sim else calib
    var  <- var_historical(base, conf)
    es   <- es_historical(base, conf)
  }

  breaches <- sum(test < -var)

  tibble::tibble(
    portfolio = portfolio,
    conf      = conf,
    method    = method,
    var       = var,
    es        = es,
    n_test    = length(test),
    expected  = (1 - conf) * length(test),
    breaches  = breaches,
    p_kupiec  = kupiec_pvalue(breaches, length(test), conf)
  )
}
