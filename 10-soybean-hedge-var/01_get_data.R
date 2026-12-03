# 01: raw CBOT futures and PTAX (downloaded once) and the CEPEA spot file (manual download).

source("R/params.R")
source("R/get_data.R")

cli::cli_h1("01 Data")

dir.create("data/raw", showWarnings = FALSE, recursive = TRUE)

if (!file.exists(raw_cbot)) {
  cli::cli_alert_info("Downloading CBOT soybean futures (ZS=F) from Yahoo Finance")
  download_cbot(start_date, end_date) |> readr::write_csv(raw_cbot)
}

if (!file.exists(raw_ptax)) {
  cli::cli_alert_info("Downloading PTAX (SGS 1) from Banco Central")
  download_ptax(start_date, end_date) |> readr::write_csv(raw_ptax)
}

raw_cepea <- find_cepea_file()

cli::cli_alert_success("Raw files: {basename(c(raw_cbot, raw_ptax, raw_cepea))}")
