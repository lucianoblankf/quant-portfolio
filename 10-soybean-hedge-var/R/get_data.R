# Download and read the three raw series.

#' CBOT soybean futures, front month (ZS=F), in US cents per bushel.
download_cbot <- function(start_date, end_date) {
  yfR::yf_get(tickers = "ZS=F", first_date = start_date, last_date = end_date, do_cache = FALSE)
}

#' PTAX selling rate, BRL per USD (Banco Central SGS series 1).
download_ptax <- function(start_date, end_date) {
  GetBCBData::gbcbd_get_series(
    id = c(ptax = 1), first_date = start_date, last_date = end_date, use_memoise = FALSE
  )
}

read_cbot <- function(path) {
  readr::read_csv(path, show_col_types = FALSE) |>
    janitor::clean_names() |>
    dplyr::transmute(date = as.Date(ref_date), fut_usc_bu = price_close) |>
    dplyr::filter(!is.na(fut_usc_bu))
}

read_ptax <- function(path) {
  readr::read_csv(path, show_col_types = FALSE) |>
    janitor::clean_names() |>
    dplyr::transmute(date = as.Date(ref_date), ptax = value)
}

#' CEPEA/ESALQ Paranagua soybean index, BRL per 60 kg bag. The spreadsheet
#' downloaded from the CEPEA site has three title lines and a header before the data.
read_cepea <- function(path) {
  readxl::read_excel(path, skip = 4, col_names = c("date", "spot_brl_bag", "spot_usd_bag")) |>
    dplyr::mutate(date = lubridate::dmy(date))
}

#' The CEPEA file name carries its download time, so look it up by pattern.
find_cepea_file <- function(dir = "data/raw") {
  files <- list.files(dir, pattern = "^CEPEA.*\\.xls$", full.names = TRUE)
  if (length(files) == 0) {
    cli::cli_abort(c(
      "CEPEA file not found in {dir}.",
      "i" = "Download the Paranagua soybean daily series (Excel) from https://www.cepea.org.br/br/indicador/soja.aspx and save it in {dir}."
    ))
  }
  sort(files, decreasing = TRUE)[1]
}
