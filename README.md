# NEPSE Share Data Scraper

**📈 Live dashboard: https://bhupinbaral25.github.io/Share-data-scapping/**

Automated daily scraper for Nepal Stock Exchange (NEPSE) share prices.
A GitHub Actions workflow scrapes [ShareSansar's today share price page](https://www.sharesansar.com/today-share-price)
every trading day and commits the data to this repository — one CSV file per stock symbol.

## How it works

1. A scheduled GitHub Actions workflow runs four times a day (17:00, 20:00, 00:00 and 08:00 NPT), because GitHub often starts scheduled runs hours late.
2. The scraper opens the ShareSansar share-price table in headless Chrome (Selenium).
3. The trading date is read from the page itself, not the clock. If that date is already saved (weekend, holiday, or an earlier run got it), it exits without committing.
4. Otherwise it appends one row per symbol to `newdata/<SYMBOL>.csv` and pushes the commit.

Re-running on the same day is safe: that day's rows are replaced, never duplicated.

## Data

Each file in `newdata/` holds the full daily history for one symbol:

| Column | Description |
|--------|-------------|
| `Symbol` | Stock ticker (e.g. `NABIL`) |
| `Open` | Opening price |
| `High` | Day high |
| `Low` | Day low |
| `Vol` | Traded volume (shares) |
| `Close` | Closing price |
| `Prev. Close` | Previous day's close |
| `Turnover` | Traded value (NPR) |
| `Date` | Trading date, `DD-MM-YYYY` |

Example (`newdata/NABIL.csv`):

```csv
Symbol,Open,High,Low,Vol,Close,Prev. Close,Turnover,Date
NABIL,640.00,640.00,621.00,"103,484.00",623.60,639.00,"65,026,439.50",25-07-2023
```

### Backfilling missed days

If runs were missed, recover past trading days from ShareSansar's date search
(no browser needed; holidays are skipped, already-saved dates are left alone):

```bash
python scripts/backfill.py 2026-11-07 2026-12-19
```

## Dashboard (GitHub Pages)

Interactive charts for every symbol are published at
**https://bhupinbaral25.github.io/Share-data-scapping/**:

- Market overview: advancers/decliners, turnover, top gainers/losers/most active, and a
  sortable, searchable table with 30-day sparklines.
- Per-symbol page (`#/NABIL`): candlestick or line chart with SMA 20/50, volume, time ranges
  (1M–All), trend signals (SMA position, RSI, volatility, 52-week position), full history table.
- Compare up to 5 symbols, rebased to 0% at the start of the range (`#/NABIL?vs=NIMB,GBIME`).

`.github/workflows/pages.yml` rebuilds and deploys the site after every successful scrape run
(and on changes to `site/`). `scripts/build_site.py` turns `newdata/*.csv` into cleaned JSON
(deduplicated by date, sorted) for the frontend in `site/`.

Preview locally:

```bash
python scripts/build_site.py _site && python -m http.server -d _site 8000
```

## Project structure

```text
.
├── app.py                                  # Entry point: scrape, clean, save per-symbol CSVs
├── utils/
│   ├── __init__.py                         # Exposes DataScrapper and required_columns
│   └── scapper.py                          # Selenium scraper for ShareSansar
├── newdata/                                # One CSV per symbol (the dataset)
├── requirements.txt
└── .github/workflows/data_scrape_action.yaml
```

## Running locally

Requires Python 3.12 and Google Chrome (Selenium Manager downloads the matching
chromedriver automatically).

```bash
pip install -r requirements.txt
python app.py
```

The scraper only saves data when ShareSansar has a floorsheet for the current
date in Nepal (Asia/Kathmandu). On non-trading days it prints a notice and exits.

You can also trigger the workflow manually from the **Actions** tab
(`Nepse data auto scraping` → *Run workflow*).

## Future plans

With a growing daily history per symbol, this dataset can feed a machine
learning pipeline to forecast share prices.

## Contributing

Fork the project, add a feature, and open a pull request.

## Author

Bhupin Baral — bhupinbaral.729@gmail.com
