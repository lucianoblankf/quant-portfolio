# 04: VaR and ES by three methods on the calibration weeks, Kupiec backtest on the test weeks.

source("R/params.R")
source("R/hedge.R")
source("R/risk.R")
source("R/tables.R")
source("R/plots.R")

cli::cli_h1("04 VaR and backtest")

set.seed(seed)

returns    <- readRDS("data/processed/weekly_returns.rds")
weekly     <- readRDS("data/processed/weekly_panel.rds")
portfolios <- readRDS("data/processed/portfolios.rds")
ratios     <- readRDS("tabs/hedge_ratios.rds")

calibration <- dplyr::filter(returns, sample == "calibration")
simulated <- bootstrap_portfolios(calibration, ratios, n_boot)

var_results <- tidyr::expand_grid(
  portfolio = portfolio_names,
  conf      = conf_levels,
  method    = c("Historical", "Normal", "Bootstrap")
) |>
  purrr::pmap(\(portfolio, conf, method) risk_one(portfolio, conf, method, portfolios, simulated)) |>
  purrr::list_rbind()

# Position value: n_bags at the last spot price of the panel.
position_brl <- n_bags * dplyr::last(weekly$spot_brl_bag)
var_results <- var_results |>
  dplyr::mutate(var_brl = var * position_brl, es_brl = es * position_brl)
save_table(var_results, "var_backtest")

cli::cli_alert_info("Position: {format(n_bags, big.mark = ',', scientific = FALSE)} bags, BRL {format(round(position_brl), big.mark = ',')}")
cli::cli_h2("Weekly VaR and ES (BRL thousand) and Kupiec backtest on the test weeks")
var_results |>
  dplyr::transmute(portfolio, conf, method, var_brl_k = round(var_brl / 1000), es_brl_k = round(es_brl / 1000),
                   breaches, expected = round(expected, 1), p_kupiec = round(p_kupiec, 3)) |>
  print(n = Inf, width = Inf)

# When did the historical 95% VaR breach? Clustered dates point to a common cause.
breach_weeks <- portfolios |>
  dplyr::filter(sample == "test") |>
  dplyr::mutate(portfolio = as.character(portfolio)) |>
  dplyr::inner_join(
    dplyr::filter(var_results, method == "Historical", conf == 0.95) |> dplyr::select(portfolio, var),
    by = "portfolio"
  ) |>
  dplyr::filter(ret < -var) |>
  dplyr::select(week, portfolio, ret, var)
save_table(breach_weeks, "breach_weeks_hist95")

cli::cli_h2("Test weeks breaching the historical 95% VaR")
print(round_numeric(breach_weeks, 4), n = Inf)

save_fig(plot_backtest(portfolios, var_results), "06_backtest", 8, 8)
