# Venue data refreshed to 2026-12-29 — and what the new bars contain

**EXECUTED.** `tools/refresh_venue_data.py`. Read-only public sources, no
credentials, no orders.

## 1. What was fetched

| source | files | bars added | now ends |
|---|---|---:|---|
| Binance daily archive | BTCUSDT_1d, ETHUSDT_1d | 51 each | 2026-12-29 |
| Binance hourly archive | BTCUSDT_1h, ETHUSDT_1h | 1,224 each | 2026-12-29T23:00Z |
| Kraken public OHLC | XBTUSD, ETHUSD, USDTUSD daily | 51 each | 2026-12-29 |

**Integrity, verified rather than assumed:**

- Every Binance ZIP was checked against its published `.CHECKSUM` before a
  single bar was trusted. A missing or mismatched checksum **refuses** the day
  rather than warning about it.
- **Append-only, confirmed byte-for-byte**: the first 3,372 / 80,774 / 721
  lines of every file are identical to the pre-refresh copies. Research history
  stays reproducible from the same bytes.
- Kraken's OHLC endpoint returns **today's partial bar** as its last row. A
  partial daily bar has an unsettled high/low/close, and indicator code treats
  every row as settled, so it is dropped — 1 per pair.
- The 1,224 new hourly bars sit on an exact 1-hour grid with **0 off-grid
  gaps**, which matters because the archive has had both millisecond and
  microsecond timestamps and 43 off-grid bars in Feb 2018.
- Binance's ms→µs switch is handled by **magnitude, not by date**, so a future
  unit change cannot silently produce bars in 1970.

`verify_data.py` went from **9 failures to 2**. Both remaining are the
Alpha Vantage reference CSVs, which are git-ignored by design and vanish with
the container. Worth noting: the tool cannot currently distinguish "absent by
design" from "absent unexpectedly", and fails hard on both. Not changed here,
because that alters a gate's semantics.

## 2. A real problem the refresh exposed: the holdout window drifts

The holdout is defined as **"the last 365 bars"**. Extending the data therefore
*moves* it:

| | window | status |
|---|---|---|
| before | 2025-11-09 → 2026-11-08 | **already spent once** |
| after | 2025-12-30 → 2026-12-29 | 314 of 365 bars (**86%**) are the same bars |

**Re-running `--holdout` would not be a clean one-shot test.** It would re-use
86% of a window whose result is already known and has already influenced
decisions here. That is precisely how a reserved holdout quietly degrades into
a validation set.

**So it was not run.** Everything below is walk-forward only.

The underlying defect is that a holdout defined by *position* is not a fixed
window. It should be pinned to **fixed dates**, so that refreshing data extends
the research span and leaves the holdout alone. That is a correctness fix, not
a tuning change, and it is left for authorisation rather than slipped in.

## 3. Both candidates got worse on genuinely fresh data

These 51 bars had never been evaluated by any configuration in this project.

**The system** (medium horizon):

| | before | after |
|---|---:|---:|
| per-bar Sharpe | 0.81 | **0.58** |
| net profit factor | 2.04 | **1.63** |
| block bootstrap | 98.8% | **95.0%** |
| net P&L | +8,311.61 | **+5,201.43** |
| trades | 95 | 109 |
| E2 folds PF>1.3 | 3/5 | 4/5 *(improved)* |

**The 200DMA rule**, walk-forward:

| | BTC before | BTC after | ETH before | ETH after |
|---|---:|---:|---:|---:|
| pooled OOS PF | 3.29 | **2.26** | 9.33 | **7.55** |
| folds PF>1.3 | 3/5 | **2/5** | 4/5 | **3/5** |
| block bootstrap | 88.8% | **83.5%** | 97.6% | 99.2% |

The benchmark's per-bar Sharpe on the test windows fell from 1.88 to **1.64**.
The *gap* is essentially unchanged — 1.06 against 1.07 — so the refresh did not
change the verdict, only lowered both sides.

**This is the appropriate kind of humbling.** Fresh data made both candidates
look worse, which is what fresh data usually does, and it is the strongest
argument for not having spent the holdout.

## 4. What is actually in those 51 bars

| | BTC | ETH |
|---|---:|---:|
| open → close | **−35.8%** | **−27.7%** |
| peak to trough | **−46.0%** | **−42.5%** |
| days above MA200 | 3 of 51 | **0 of 51** |

**A major crypto drawdown happened in the refreshed window.** And the rule did
what it exists to do:

| in the 51 new bars | buy and hold | 200DMA rule | saved |
|---|---:|---:|---:|
| BTC | −35.8% | **−5.4%** (2 switches) | **+30.4%** |
| ETH | −27.7% | **0.0%** (never long) | **+27.7%** |

This is a live, out-of-sample demonstration of the rule's entire purpose, on
bars no configuration here had seen. It is **one observation** — the rule is
designed to do this, and doing it once confirms rather than proves — but it is
the first time in this project that anything was tested against a real crash
rather than a resampled one.

## 5. The current signal

On the latest verified bar, **2026-12-29**:

| pair | close | MA200 | signal |
|---|---:|---:|---|
| BTC | 48,075 | 68,307 | **CASH** (−29.6%) |
| ETH | 1,538 | 2,036 | **CASH** (−24.5%) |

**The rule says cash, on both pairs, right now.**

Two things follow. First, if the rule were being run today it would hold no
position, so there is no urgency to deploy anything — the correct action today
is the one requiring no infrastructure. Second, price is ~30% below its average;
re-entry requires a substantial recovery, so **expect to sit in cash for a
while**, possibly many months. That is the rule working, not the rule failing,
and it is exactly the stretch in which a person abandons it.

## 6. Still blocking paper execution

1. ~~Lot and tick rounding~~ — cleared 2026-12-30.
2. ~~Stale venue data~~ — cleared here; daily and hourly now at 2026-12-29.
3. **Fee tier unverified.** Kraken's public endpoint returns empty `fees`
   arrays; the real tier depends on 30-day volume and needs the account page.
4. **Venue eligibility for Ghana unverified.**
5. **No paper-trading period has been run.**
