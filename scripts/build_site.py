"""Build the static GitHub Pages site from newdata/*.csv.

Writes into an output directory (default: _site):
  - a copy of site/ (index.html, app.js, style.css)
  - data/summary.json   one row per symbol: latest price, change, 52w range, sparkline
  - data/<SYMBOL>.json  full cleaned history (deduplicated by date, sorted)

Stdlib only, so the Pages workflow needs no pip install.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "newdata"
SITE_SRC = ROOT / "site"
SPARK_POINTS = 30


def num(value: str) -> float | None:
    value = (value or "").replace(",", "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def load_symbol(path: Path) -> dict:
    by_date: dict[date, list] = {}
    with path.open(newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                day = datetime.strptime(row["Date"].strip(), "%d-%m-%Y").date()
            except (KeyError, ValueError):
                continue
            close = num(row.get("Close", ""))
            if close is None:
                continue
            # Later rows for the same date win (matches the scraper's replace-on-rerun).
            by_date[day] = [
                num(row.get("Open", "")) or close,
                num(row.get("High", "")) or close,
                num(row.get("Low", "")) or close,
                close,
                num(row.get("Vol", "")) or 0,
                num(row.get("Turnover", "")) or 0,
                num(row.get("Prev. Close", "")),
            ]
    days = sorted(by_date)
    rows = [by_date[d] for d in days]
    return {
        "d": [d.isoformat() for d in days],
        "o": [r[0] for r in rows],
        "h": [r[1] for r in rows],
        "l": [r[2] for r in rows],
        "c": [r[3] for r in rows],
        "v": [r[4] for r in rows],
        "t": [r[5] for r in rows],
        "p": [r[6] for r in rows],
    }


def pct(a: float | None, b: float | None) -> float | None:
    if a is None or not b:
        return None
    return round((a - b) / b * 100, 2)


def summarize(symbol: str, s: dict) -> dict | None:
    if not s["d"]:
        return None
    last = len(s["d"]) - 1
    close = s["c"][last]
    prev = s["p"][last] if s["p"][last] else (s["c"][last - 1] if last else None)

    last_day = date.fromisoformat(s["d"][last])
    year_ago = (last_day - timedelta(days=365)).isoformat()
    month_ago = (last_day - timedelta(days=30)).isoformat()
    in_year = [i for i, d in enumerate(s["d"]) if d >= year_ago]
    month_base = next((s["c"][i] for i, d in enumerate(s["d"]) if d >= month_ago), None)

    return {
        "s": symbol,
        "date": s["d"][last],
        "close": close,
        "chg": round(close - prev, 2) if prev else None,
        "pct": pct(close, prev),
        "pct1m": pct(close, month_base),
        "hi52": max(s["h"][i] for i in in_year),
        "lo52": min(s["l"][i] for i in in_year),
        "vol": s["v"][last],
        "turnover": s["t"][last],
        "n": len(s["d"]),
        "first": s["d"][0],
        "spark": s["c"][-SPARK_POINTS:],
    }


def main(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE_SRC, out)
    data_out = out / "data"
    data_out.mkdir()

    summary = []
    for path in sorted(DATA_DIR.glob("*.csv")):
        symbol = path.stem
        series = load_symbol(path)
        row = summarize(symbol, series)
        if row is None:
            continue
        summary.append(row)
        (data_out / f"{symbol}.json").write_text(json.dumps(series, separators=(",", ":")))

    latest = max((r["date"] for r in summary), default=None)
    (data_out / "summary.json").write_text(
        json.dumps({"updated": latest, "symbols": summary}, separators=(",", ":"))
    )
    print(f"Built {len(summary)} symbols into {out} (latest trading day: {latest})")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site")
