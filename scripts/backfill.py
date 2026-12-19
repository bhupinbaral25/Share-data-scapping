"""Backfill missed trading days into newdata/<SYMBOL>.csv.

Uses ShareSansar's own date-search endpoint (the "Search" button on
today-share-price), so no browser is needed:

    python scripts/backfill.py 2026-11-07 2026-12-19

Every date in the range that is not already saved is requested. Market
holidays come back as an empty table and are skipped. Rows are merged into
each symbol's CSV in date order, with values written exactly as the site
shows them (the same format app.py saves). Stdlib only.
"""

from __future__ import annotations

import csv
import html
import http.cookiejar
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "newdata"
BASE = "https://www.sharesansar.com/"
COLUMNS = ["Symbol", "Open", "High", "Low", "Vol", "Close", "Prev. Close", "Turnover", "Date"]
DELAY_SECONDS = 2
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def clean(cell: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split())


class ShareSansar:
    def __init__(self) -> None:
        self.connect()

    def connect(self) -> None:
        """Start a fresh session; the form token expires after a while (HTTP 419)."""
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.opener.addheaders = [("User-Agent", UA)]
        page = self.opener.open(BASE + "today-share-price", timeout=60).read().decode("utf-8", "ignore")
        match = re.search(r'name="_token" value="([^"]+)"', page)
        if not match:
            raise RuntimeError("Could not find the form token on today-share-price")
        self.token = match.group(1)

    def day(self, day: date) -> tuple[str | None, list[dict]]:
        """Return (date shown by the site, rows) for one trading day."""
        try:
            return self._day(day)
        except urllib.error.HTTPError as e:
            if e.code != 419:
                raise
            print("  session expired, reconnecting")
            time.sleep(DELAY_SECONDS)
            self.connect()
            return self._day(day)

    def _day(self, day: date) -> tuple[str | None, list[dict]]:
        body = urllib.parse.urlencode({"_token": self.token, "sector": "all_sec", "date": day.isoformat()}).encode()
        req = urllib.request.Request(
            BASE + "ajaxtodayshareprice",
            data=body,
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "today-share-price"},
        )
        page = self.opener.open(req, timeout=60).read().decode("utf-8", "ignore")
        as_of = re.search(r"As of\s*:\s*<span[^>]*>\s*([\d-]+)", page)
        header = [clean(th) for th in re.findall(r"(?is)<th[^>]*>(.*?)</th>", page)]
        rows = []
        for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
            cells = [clean(td) for td in re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)]
            if header and len(cells) == len(header):
                rows.append(dict(zip(header, cells)))
        return (as_of.group(1) if as_of else None), rows


def saved_dates() -> set[str]:
    dates = set()
    for path in DATA_DIR.glob("*.csv"):
        with path.open(newline="") as fh:
            dates.update(row["Date"] for row in csv.DictReader(fh))
    return dates


def merge(day: date, rows: list[dict]) -> int:
    stamp = day.strftime("%d-%m-%Y")
    by_symbol: dict[str, dict] = {}
    for row in rows:
        missing = [c for c in COLUMNS[:-1] if c not in row]
        if missing:
            raise RuntimeError(f"Site table is missing expected columns: {missing}")
        by_symbol.setdefault(row["Symbol"], {c: row[c] for c in COLUMNS[:-1]} | {"Date": stamp})

    for symbol, new_row in by_symbol.items():
        file_name = re.sub(r"[^A-Z0-9]", "", symbol.upper())
        if not file_name:
            continue
        path = DATA_DIR / f"{file_name}.csv"
        existing = []
        if path.exists():
            with path.open(newline="") as fh:
                existing = [r for r in csv.DictReader(fh) if r["Date"] != stamp]
        existing.append(new_row)
        # Stable sort keeps any same-day rows in their original order.
        existing.sort(key=lambda r: datetime.strptime(r["Date"], "%d-%m-%Y"))
        with path.open("w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(existing)
    return len(by_symbol)


def main(start: date, end: date) -> None:
    have = saved_dates()
    site = ShareSansar()
    day = start
    filled, closed = [], []
    while day <= end:
        stamp = day.strftime("%d-%m-%Y")
        if stamp in have:
            print(f"{day}  already saved")
        else:
            as_of, rows = site.day(day)
            if as_of != day.isoformat() or not rows:
                print(f"{day}  no trading (site returned {as_of or 'nothing'}, {len(rows)} rows)")
                closed.append(day)
            else:
                count = merge(day, rows)
                print(f"{day}  saved {count} symbols")
                filled.append(day)
            time.sleep(DELAY_SECONDS)
        day += timedelta(days=1)
    print(f"\nBackfilled {len(filled)} trading days; {len(closed)} days had no trading.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/backfill.py START_DATE END_DATE   (YYYY-MM-DD)")
    main(date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2]))
