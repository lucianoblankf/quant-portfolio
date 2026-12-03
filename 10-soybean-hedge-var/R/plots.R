# Figures (ggplot2), saved to figs/ at 300 dpi.

save_fig <- function(plot, name, width, height) {
  dir.create("figs", showWarnings = FALSE)
  ggplot2::ggsave(file.path("figs", paste0(name, ".png")), plot, width = width, height = height, dpi = 300)
}

plot_prices <- function(weekly) {
  ggplot2::ggplot(weekly, ggplot2::aes(x = week)) +
    ggplot2::geom_line(ggplot2::aes(y = spot_brl_bag, colour = "Paranagua spot")) +
    ggplot2::geom_line(ggplot2::aes(y = fut_brl_bag, colour = "CBOT futures in BRL")) +
    ggplot2::labs(x = NULL, y = "BRL per 60 kg bag", colour = NULL) +
    ggplot2::theme_minimal() +
    ggplot2::theme(legend.position = "bottom")
}

plot_basis <- function(weekly) {
  ggplot2::ggplot(weekly, ggplot2::aes(x = week, y = basis_brl_bag)) +
    ggplot2::geom_hline(yintercept = 0, colour = "grey50") +
    ggplot2::geom_line() +
    ggplot2::labs(x = NULL, y = "Spot minus futures (BRL per bag)") +
    ggplot2::theme_minimal()
}

plot_scatter <- function(returns) {
  ggplot2::ggplot(returns, ggplot2::aes(x = r_fut_brl, y = r_spot)) +
    ggplot2::geom_point(alpha = 0.4) +
    ggplot2::geom_smooth(method = "lm", formula = y ~ x, se = FALSE) +
    ggplot2::labs(x = "Weekly return, CBOT futures in BRL", y = "Weekly return, Paranagua spot") +
    ggplot2::theme_minimal()
}

plot_qq <- function(portfolios) {
  portfolios |>
    dplyr::filter(sample == "calibration") |>
    ggplot2::ggplot(ggplot2::aes(sample = ret)) +
    ggplot2::stat_qq(alpha = 0.5) +
    ggplot2::stat_qq_line(colour = "red") +
    ggplot2::facet_wrap(~portfolio) +
    ggplot2::labs(x = "Normal quantiles", y = "Weekly return quantiles") +
    ggplot2::theme_minimal()
}

plot_density <- function(portfolios) {
  portfolios |>
    dplyr::mutate(sample = dplyr::recode(sample, calibration = "Calibration 2016-2022", test = "Test 2023-2025")) |>
    ggplot2::ggplot(ggplot2::aes(x = ret, colour = portfolio, fill = portfolio)) +
    ggplot2::geom_density(alpha = 0.2) +
    ggplot2::facet_wrap(~sample, ncol = 1) +
    ggplot2::labs(x = "Weekly log return", y = "Density", colour = NULL, fill = NULL) +
    ggplot2::theme_minimal() +
    ggplot2::theme(legend.position = "bottom")
}

plot_backtest <- function(portfolios, var_results) {
  limits <- var_results |>
    dplyr::filter(method == "Historical") |>
    dplyr::mutate(
      portfolio = factor(portfolio, levels = portfolio_names),
      level = factor(conf, labels = paste0("VaR ", sort(unique(conf)) * 100, "%"))
    )

  test <- portfolios |>
    dplyr::filter(sample == "test") |>
    dplyr::left_join(dplyr::filter(limits, level == "VaR 95%"), by = "portfolio") |>
    dplyr::mutate(breach = ret < -var)

  ggplot2::ggplot(test, ggplot2::aes(x = week, y = ret)) +
    ggplot2::geom_line(colour = "grey40") +
    ggplot2::geom_point(ggplot2::aes(colour = breach), size = 1.5) +
    ggplot2::geom_hline(data = limits, ggplot2::aes(yintercept = -var, linetype = level)) +
    ggplot2::scale_colour_manual(values = c("FALSE" = "grey40", "TRUE" = "red"), guide = "none") +
    ggplot2::facet_wrap(~portfolio, ncol = 1) +
    ggplot2::labs(x = NULL, y = "Weekly log return", linetype = NULL) +
    ggplot2::theme_minimal() +
    ggplot2::theme(legend.position = "bottom")
}
