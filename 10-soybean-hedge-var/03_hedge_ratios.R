# 03: hedge ratios on the calibration weeks, producer portfolios, normality, return and risk statistics.

source("R/params.R")
source("R/hedge.R")
source("R/tables.R")
source("R/plots.R")

cli::cli_h1("03 Hedge ratios")

returns <- readRDS("data/processed/weekly_returns.rds")
calibration <- dplyr::filter(returns, sample == "calibration")
test <- dplyr::filter(returns, sample == "test")

cli::cli_alert_info("Calibration: {nrow(calibration)} weeks, {min(calibration$week)} to {max(calibration$week)}")
cli::cli_alert_info("Test: {nrow(test)} weeks, {min(test$week)} to {max(test$week)}")

# Minimum-variance hedge ratios: the slope of spot on the hedge instruments.
m_fut    <- stats::lm(r_spot ~ r_fut, data = calibration)
m_fut_fx <- stats::lm(r_spot ~ r_fut + r_fx, data = calibration)
nw_fut    <- newey_west(m_fut)
nw_fut_fx <- newey_west(m_fut_fx)

dir.create("tabs", showWarnings = FALSE)
texreg::texreg(
  list(m_fut, m_fut_fx),
  override.se      = list(nw_fut[, 2], nw_fut_fx[, 2]),
  override.pvalues = list(nw_fut[, 4], nw_fut_fx[, 4]),
  custom.model.names = c("CBOT hedge", "CBOT + FX hedge"),
  custom.coef.names  = c("Constant", "CBOT futures return (USD)", "BRL/USD return"),
  caption = "Hedge ratios on the calibration sample (Newey-West standard errors, 4 lags)",
  label   = "tab:hedge_regressions",
  file    = "tabs/hedge_regressions.tex"
)

regressions <- dplyr::bind_rows(
  "CBOT hedge"      = broom::tidy(nw_fut),
  "CBOT + FX hedge" = broom::tidy(nw_fut_fx),
  .id = "model"
)
save_table(regressions, "hedge_regressions_nw")

ratios <- tibble::tibble(
  h_fut_1 = stats::coef(m_fut)[["r_fut"]],
  h_fut_2 = stats::coef(m_fut_fx)[["r_fut"]],
  h_fx_2  = stats::coef(m_fut_fx)[["r_fx"]],
  r2_1    = summary(m_fut)$r.squared,
  r2_2    = summary(m_fut_fx)$r.squared
)
save_table(ratios, "hedge_ratios")

# Ex-post benchmark: the same regressions fitted on the test weeks. Nobody
# could know these ratios in advance; they bound what any static hedge could achieve.
oracle <- tibble::tibble(
  model = c("CBOT hedge", "CBOT + FX hedge"),
  r2_calibration = c(ratios$r2_1, ratios$r2_2),
  r2_test_refit  = c(
    summary(stats::lm(r_spot ~ r_fut, data = test))$r.squared,
    summary(stats::lm(r_spot ~ r_fut + r_fx, data = test))$r.squared
  )
)

cli::cli_alert_success("CBOT only: h = {round(ratios$h_fut_1, 2)}, R2 = {round(ratios$r2_1, 2)}")
cli::cli_alert_success("CBOT + FX: h_fut = {round(ratios$h_fut_2, 2)}, h_fx = {round(ratios$h_fx_2, 2)}, R2 = {round(ratios$r2_2, 2)}")

# Portfolios: ratios frozen at their calibration values and applied to every week.
portfolios <- build_portfolios(returns, ratios)
saveRDS(portfolios, "data/processed/portfolios.rds")

normality <- portfolios |>
  dplyr::filter(sample == "calibration") |>
  dplyr::summarise(
    skewness        = skewness(ret),
    excess_kurtosis = excess_kurtosis(ret),
    jb              = jarque_bera(ret)$statistic,
    p_jb            = jarque_bera(ret)$p_value,
    p_shapiro       = stats::shapiro.test(ret)$p.value,
    .by = portfolio
  )
save_table(normality, "normality")

stats_tbl <- portfolios |>
  dplyr::reframe(portfolio_stats(ret), .by = c(sample, portfolio)) |>
  dplyr::mutate(effectiveness = 1 - ann_vol^2 / ann_vol[portfolio == "Unhedged"]^2, .by = sample)
save_table(stats_tbl, "portfolio_stats")

# Realised effectiveness next to the ex-post refit.
stats_test <- dplyr::filter(stats_tbl, sample == "test")
oracle$effectiveness_test <- stats_test$effectiveness[match(oracle$model, stats_test$portfolio)]
save_table(oracle, "effectiveness_vs_refit")

cli::cli_h2("Normality on the calibration weeks")
print(round_numeric(normality, 3))
cli::cli_h2("Return and risk by sample")
print(round_numeric(dplyr::select(stats_tbl, sample, portfolio, ann_return, cum_return, ann_vol,
                                  sortino, max_drawdown, effectiveness), 3), width = Inf)
cli::cli_h2("Test effectiveness vs a hedge refitted on the test weeks")
print(round_numeric(oracle, 3))

save_fig(plot_qq(portfolios), "04_qqplot", 9, 4)
save_fig(plot_density(portfolios), "05_density", 8, 6)
