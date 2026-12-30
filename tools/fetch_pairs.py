"""Bulk-fetch daily klines for additional pairs from the Binance monthly archive.

Read-only public archive. Monthly ZIPs rather than daily, because a pair needs
roughly seven years of history to support the predeclared fold geometry (730
train + 5 x 365 test) and fetching that a day at a time is ~2,900 requests.

Every ZIP is verified against its published .CHECKSUM before a bar is trusted,
the same rule the BTC/ETH refresh uses. A missing or mismatched checksum
refuses the month.

Run:  python tools/fetch_pairs.py XRPUSDT XLMUSDT ...
"""

from __future__ import annotations

import csv
import hashlib
import io
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://data.binance.vision/data/spot/monthly/klines"
OUT = Path("data/venue/binance")
INTERVAL = "1d"


def get(url: str, timeout: int = 60) -> bytes | None:
    p = subprocess.run(["curl", "-sS", "--max-time", str(timeout),
                        "-w", "\n%{http_code}", url], capture_output=True)
    if p.returncode != 0:
        return None
    body, _, code = p.stdout.rpartition(b"\n")
    return body if code.strip() == b"200" else None


def month_bars(pair: str, ym: str) -> list[list[str]] | None:
    url = f"{BASE}/{pair}/{INTERVAL}/{pair}-{INTERVAL}-{ym}.zip"
    blob = get(url)
    if blob is None:
        return None
    chk = get(url + ".CHECKSUM")
    if chk is None:
        return None
    if chk.split()[0].decode() != hashlib.sha256(blob).hexdigest():
        print(f"      {ym} CHECKSUM MISMATCH — refused")
        return None
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        text = zf.read(zf.namelist()[0]).decode()
    out = []
    for rec in csv.reader(io.StringIO(text)):
        if not rec or rec[0].startswith("open_time"):
            continue
        raw = int(rec[0])
        secs = raw / 1_000_000 if raw > 10**14 else raw / 1_000
        ts = datetime.fromtimestamp(secs, tz=timezone.utc)
        out.append([ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    rec[1], rec[2], rec[3], rec[4], rec[5]])
    return out


def months(start_year: int = 2017) -> list[str]:
    now = datetime.now(timezone.utc)
    ys = []
    for y in range(start_year, now.year + 1):
        for m in range(1, 13):
            if (y, m) > (now.year, now.month):
                break
            ys.append(f"{y:04d}-{m:02d}")
    return ys


def main(pairs: list[str]) -> int:
    for pair in pairs:
        path = OUT / f"{pair}_{INTERVAL}.csv"
        if path.exists():
            print(f"  {pair}: already present, skipped")
            continue
        rows: list[list[str]] = []
        gaps = 0
        for ym in months():
            bars = month_bars(pair, ym)
            if bars is None:
                gaps += 1
                continue
            rows.extend(bars)
        if not rows:
            print(f"  {pair}: NO DATA")
            continue
        rows.sort(key=lambda r: r[0])
        seen, dedup = set(), []
        for r in rows:
            if r[0] not in seen:
                seen.add(r[0]); dedup.append(r)
        with path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["timestamp", "open", "high", "low", "close", "volume"])
            w.writerows(dedup)
        print(f"  {pair}: {len(dedup):,} bars  {dedup[0][0][:10]} .. "
              f"{dedup[-1][0][:10]}  ({gaps} month(s) absent)  "
              f"sha256 {hashlib.sha256(path.read_bytes()).hexdigest()[:12]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
