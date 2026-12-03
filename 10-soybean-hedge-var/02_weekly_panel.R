# 02: weekly panel of spot, futures and exchange rate, weekly log returns, descriptives.

source("R/params.R")
source("R/get_data.R")
source("R/hedge.R")
source("R/tables.R")
source("R/plots.R")

cli::cli_h1("02 Weekly panel")

cbot  <- read_cbot(raw_cbot)
ptax  <- read_ptax(raw_ptax)
cepea <- read_cepea(find_cepea_file())

coverage <- dplyr::bind_rows(
  "CEPEA Paranagua spot (BRL/bag)" = cepea,
  "CBOT ZS=F (USc/bu)"             = cbot,
  "PTAX selling rate (BRL/USD)"    = ptax,
  .id = "series"
) |>
  dplyr::summarise(start = min(date), end = max(date), n = dplyr::n(), .by = series)
save_table(coverage, "coverage")

# Keep days quoted in all three markets, then the last such day of each week.
daily <- cepea |>
  dplyr::inner_join(cbot, by = "date") |>
  dplyr::inner_join(ptax, by = "date") |>
  dplyr::filter(date >= start_date, date <= end_date)

weekly <- daily |>
  dplyr::mutate(week = lubridate::floor_date(date, "week", week_start = 1)) |>
  dplyr::slice_max(date, n = 1, by = week) |>
  dplyr::arrange(week) |>
  dplyr::mutate(
    fut_brl_bag   = fut_usc_bu / 100 * bu_per_bag * ptax,
    basis_brl_bag = spot_brl_bag - fut_brl_bag
  )

returns <- weekly |>
  dplyr::transmute(
    week,
    r_spot    = log(spot_brl_bag / dplyr::lag(spot_brl_bag)),
    r_fut     = log(fut_usc_bu / dplyr::lag(fut_usc_bu)),
    r_fx      = log(ptax / dplyr::lag(ptax)),
    r_fut_brl = r_fut + r_fx
  ) |>
  tidyr::drop_na()

# First 70% of the weeks estimate (calibration), the rest test. Chronological split.
n_calib <- round(calib_share * nrow(returns))
returns <- returns |>
  dplyr::mutate(sample = dplyr::if_else(dplyr::row_number() <= n_calib, "calibration", "test"))

dir.create("data/processed", showWarnings = FALSE, recursive = TRUE)
saveRDS(weekly, "data/processed/weekly_panel.rds")
saveRDS(returns, "data/processed/weekly_returns.rds")

funnel <- tibble::tibble(
  step = c("CEPEA days in window", "CBOT days in window", "PTAX days in window",
           "Days quoted in all three", "Weeks in panel", "Weekly returns",
           "Calibration weeks", "Test weeks"),
  n = c(
    sum(cepea$date >= start_date & cepea$date <= end_date),
    sum(cbot$date >= start_date & cbot$date <= end_date),
    sum(ptax$date >= start_date & ptax$date <= end_date),
    nrow(daily), nrow(weekly), nrow(returns),
    sum(returns$sample == "calibration"), sum(returns$sample == "test")
  )
)
save_table(funnel, "funnel")

descriptives <- returns |>
  tidyr::pivot_longer(r_spot:r_fut_brl, names_to = "series", values_to = "ret") |>
  dplyr::summarise(
    n = dplyr::n(), mean = mean(ret), median = stats::median(ret), sd = stats::sd(ret),
    min = min(ret), max = max(ret), excess_kurtosis = excess_kurtosis(ret),
    ann_vol = sd * sqrt(52), cor_with_spot = stats::cor(ret, returns$r_spot),
    .by = series
  )
save_table(descriptives, "descriptives")

# Correlations by sample: they explain why hedge effectiveness changes out of sample.
correlations <- returns |>
  dplyr::summarise(
    spot_fut = stats::cor(r_spot, r_fut),
    spot_fx  = stats::cor(r_spot, r_fx),
    fut_fx   = stats::cor(r_fut, r_fx),
    .by = sample
  )
save_table(correlations, "correlations")

cli::cli_h2("Funnel from daily data to the weekly panel")
print(funnel)
cli::cli_h2("Weekly log returns")
print(round_numeric(descriptives, 4), width = Inf)
cli::cli_h2("Correlations by sample")
print(round_numeric(correlations, 2))

save_fig(plot_prices(weekly), "01_prices", 9, 5)
save_fig(plot_basis(weekly), "02_basis", 9, 5)
save_fig(plot_scatter(returns), "03_scatter_returns", 6, 4.5)
