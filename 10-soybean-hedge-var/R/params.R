# Parameters shared by every script of project 10.

start_date  <- as.Date("2016-01-01")
end_date    <- as.Date("2025-12-31")
bu_per_bag  <- 60 / 27.2155   # one 60 kg bag in bushels (1 bushel of soybeans = 27.2155 kg)
calib_share <- 0.7            # first 70% of the weeks estimate, last 30% test
conf_levels <- c(0.95, 0.99)
n_boot      <- 10000
n_bags      <- 100000         # the producer's physical position
seed        <- 123

portfolio_names <- c("Unhedged", "CBOT hedge", "CBOT + FX hedge")

raw_cbot <- "data/raw/cbot_soybean_zsf.csv"
raw_ptax <- "data/raw/ptax_sgs1.csv"
