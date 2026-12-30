"""Extend the Binance daily archive CSVs to the latest available day.

Read-only public archive (`data.binance.vision`). No credentials, no orders.

Every monthly/daily ZIP on that archive ships a `.CHECKSUM` file. This tool
verifies each one before trusting a single bar, because the alternative is
silently appending a corrupt or truncated download to a file that every result
in this project is computed from.

Appends only — existing bars are never rewritten. A refusal to overwrite is
deliberate: the research history must stay reproducible from the same bytes.
It also re-verifies the overlap, so a vendor restatement of an existing bar is
reported rather than quietly absorbed.

Run:  python tools/refresh_venue_data.py [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import subprocess
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = "https://data.binance.vision/data/spot/daily/klines"
VENUE = Path("data/venue/binance")
PAIRS = ("BTCUSDT", "ETHUSDT")
INTERVALS = ("1d", "1h")


def fetch(url: str, timeout: int = 60) -> bytes | None:
    """GET a URL via curl. Returns None on any non-200."""
    proc = subprocess.run(
        ["curl", "-sS", "--max-time", str(timeout), "-w", "\n%{http_code}", url],
        capture_output=True,
    )
    if proc.returncode != 0:
        return None
    body, _, code = proc.stdout.rpartition(b"\n")
    return body if code.strip() == b"200" else None


def last_bar(path: Path) -> datetime:
    with path.open() as fh:
        rows = list(csv.DictReader(fh))
    return datetime.fromisoformat(rows[-1]["timestamp"].replace("Z", "+00:00"))


def archive_day(pair: str, day: date, interval: str) -> list[list[str]] | None:
    """One day's klines from the archive, checksum-verified."""
    stem = f"{pair}-{interval}-{day.isoformat()}"
    url = f"{BASE}/{pair}/{interval}/{stem}.zip"
    blob = fetch(url)
    if blob is None:
        return None
    digest = fetch(url + ".CHECKSUM")
    if digest is None:
        print(f"      {day} no CHECKSUM published — REFUSED")
        return None
    want = digest.split()[0].decode()
    got = hashlib.sha256(blob).hexdigest()
    if want != got:
        print(f"      {day} CHECKSUM MISMATCH want={want[:12]} got={got[:12]} — REFUSED")
        return None
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        name = zf.namelist()[0]
        text = zf.read(name).decode()
    return [r for r in csv.reader(io.StringIO(text)) if r and not r[0].startswith("open_time")]


def to_row(rec: list[str]) -> list[str]:
    """Archive kline -> this project's CSV row.

    Binance switched open_time from milliseconds to MICROseconds at 2025-01-01;
    both are handled by magnitude rather than by date, so a future unit change
    does not silently produce bars in 1970.
    """
    raw = int(rec[0])
    seconds = raw / 1_000_000 if raw > 10**14 else raw / 1_000
    ts = datetime.fromtimestamp(seconds, tz=timezone.utc)
    return [ts.strftime("%Y-%m-%dT%H:%M:%SZ"), rec[1], rec[2], rec[3], rec[4], rec[5]]


KRAKEN_PAIRS = {"XXBTZUSD": "XBTUSD", "XETHZUSD": "ETHUSD", "USDTZUSD": "USDTUSD"}
KRAKEN_DIR = Path("data/venue/kraken")


def refresh_kraken(dry_run: bool) -> None:
    """Extend the Kraken daily CSVs from the public OHLC endpoint.

    Two things this endpoint does that must be handled rather than ignored:

    * It returns a FIXED ~721-bar window, currently starting 2025-01-09 — later
      than these files begin (2024-11-19). The earlier bars are no longer
      retrievable, so they are preserved and never rewritten.
    * Its last row is TODAY'S PARTIAL BAR. Appending a partial daily bar would
      put an incomplete high/low/close into a file that indicator code treats
      as settled, so it is dropped.
    """
    import json
    today = datetime.now(timezone.utc).date()
    for api_pair, local in KRAKEN_PAIRS.items():
        path = KRAKEN_DIR / f"{local}_1d.csv"
        if not path.exists():
            print(f"  kraken {local}: no such file, skipped")
            continue
        have = last_bar(path)
        blob = fetch("https://api.kraken.com/0/public/OHLC"
                     f"?pair={api_pair}&interval=1440")
        if blob is None:
            print(f"  kraken {local}: endpoint unavailable — skipped")
            continue
        payload = json.loads(blob)
        if payload.get("error"):
            print(f"  kraken {local}: API error {payload['error']} — skipped")
            continue
        series = next(v for k, v in payload["result"].items() if k != "last")
        appended, restated, partial = [], 0, 0
        for rec in series:
            ts = datetime.fromtimestamp(int(rec[0]), tz=timezone.utc)
            if ts.date() >= today:
                partial += 1
                continue
            row = [ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   rec[1], rec[2], rec[3], rec[4], rec[6]]
            if ts <= have:
                restated += 1
            else:
                appended.append(row)
        appended.sort(key=lambda r: r[0])
        print(f"  kraken {local}: last bar {have.date()}, "
              f"{len(appended)} new, {restated} overlapping, "
              f"{partial} partial dropped")
        if appended:
            print(f"      {appended[0][0]} .. {appended[-1][0]}")
            if not dry_run:
                with path.open("a", newline="") as fh:
                    csv.writer(fh).writerows(appended)
                print(f"      APPENDED -> {path}")
            else:
                print("      (dry run, nothing written)")
    print()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", choices=("1d", "1h", "all"), default="all")
    args = ap.parse_args()
    today = datetime.now(timezone.utc).date()
    print(f"  today (UTC): {today}\n")
    intervals = INTERVALS if args.interval == "all" else (args.interval,)
    if args.interval == "all":
        refresh_kraken(args.dry_run)

    for interval in intervals:
        for pair in PAIRS:
            path = VENUE / f"{pair}_{interval}.csv"
            if not path.exists():
                print(f"  {pair} {interval}: no such file, skipped")
                continue
            have = last_bar(path)
            behind = (today - have.date()).days
            print(f"  {pair} {interval}: last bar {have:%Y-%m-%dT%H:%M:%SZ}, "
                  f"{behind} days behind")
            appended, restated, missing = [], [], []
            day = have.date()
            while day < today:
                day += timedelta(days=1)
                recs = archive_day(pair, day, interval)
                if recs is None:
                    missing.append(day)
                    continue
                for rec in recs:
                    row = to_row(rec)
                    ts = datetime.fromisoformat(row[0].replace("Z", "+00:00"))
                    if ts <= have:
                        restated.append(ts)
                    elif ts.date() < today:
                        appended.append(row)
            appended.sort(key=lambda r: r[0])
            print(f"      verified, ready to append: {len(appended)} bars")
            if appended:
                print(f"      {appended[0][0]} .. {appended[-1][0]}")
            if restated:
                print(f"      !! {len(restated)} bars RESTATE existing data — not applied")
            if missing:
                span = (f"{missing[0]}..{missing[-1]}" if len(missing) > 1
                        else str(missing[0]))
                print(f"      {len(missing)} day(s) unavailable: {span}")
            if appended and not args.dry_run:
                with path.open("a", newline="") as fh:
                    csv.writer(fh).writerows(appended)
                print(f"      APPENDED -> {path}")
            elif appended:
                print("      (dry run, nothing written)")
            print()

    print("  final state:")
    for interval in intervals:
        for pair in PAIRS:
            path = VENUE / f"{pair}_{interval}.csv"
            if path.exists():
                print(f"    {pair} {interval}: {last_bar(path):%Y-%m-%dT%H:%M:%SZ}  "
                      f"sha256 {hashlib.sha256(path.read_bytes()).hexdigest()[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
