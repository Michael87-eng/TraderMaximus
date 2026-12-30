# Expanding the universe: twelve requested assets, measured

The user asked to trade: XRP, XLM, ADA, HBAR, QNT, ALGO, XDC, MIOTA, AVAX, SUI,
SLX, CREPE. All were checked against the venues and tested where testable.

## 1. Venue availability — four cannot be traded here at all

| asset | Binance spot | Kraken | verdict |
|---|---|---|---|
| XRP, XLM, ADA, HBAR, QNT, ALGO | listed | — | fetched |
| AVAX, SUI | listed | also listed | fetched |
| **XDC** | **404** | — | **not tradeable on either venue** |
| **MIOTA** | **404** | — | ticker is `IOTA`, not `MIOTA`; `IOTAUSDT` is listed |
| **SLX** | 404 | **SLX/USD** | tradeable, but see §2 |
| **CREPE** | **404** | **not listed** | **not tradeable on either venue** |

## 2. History — only three of the new assets can be tested at all

The predeclared fold geometry needs 730 train + 5×365 test + 200 bars of MA
warmup = **2,755 bars**. All data ends 2026-12-29, checksum-verified.

| pair | bars | from | testable |
|---|---:|---|---|
| ADAUSDT | 3,179 | 2018-04-17 | **yes** |
| XRPUSDT | 3,162 | 2018-05-04 | **yes** |
| XLMUSDT | 3,135 | 2018-05-31 | **yes** |
| ALGOUSDT | 2,748 | 2019-06-22 | short by **7 bars** |
| HBARUSDT | 2,649 | 2019-09-29 | short by 106 |
| AVAXUSDT | 2,290 | 2020-09-22 | short by 465 |
| QNTUSDT | 1,980 | 2021-07-29 | short by 775 |
| SUIUSDT | 1,337 | 2023-05-03 | short by 1,418 |
| **SLX/USD** | **220** | 2026-05-25 | **20 usable bars after warmup** |

ALGO misses by 7 bars and will qualify in a week. **The geometry was not
shrunk to admit it** — that is how a gate becomes a formality.

**SLX cannot be assessed.** 220 bars total, 20 after the moving average warms
up. That is not "it failed the test"; there is no test to run.

## 3. Results, walk-forward, 34 bps costs

| pair | pooled OOS PF | folds PF>1.3 | folds positive | **bootstrap** | win rate | in-sample Sharpe |
|---|---:|---:|---:|---:|---:|---:|
| **BTC** | 2.26 | 2/5 | 4/5 | **83.5%** | 23.3% | 1.64 |
| **ETH** | 7.55 | 3/5 | 4/5 | **99.2%** | 44.4% | — |
| ADA | 4.01 | 3/5 | 4/5 | **61.0%** | 16.7% | 1.54 |
| XLM | 2.70 | 2/5 | 4/5 | **59.5%** | 17.2% | 1.20 |
| XRP | 1.84 | **1/5** | 5/5 | **46.4%** | **13.0%** | 1.43 |

**None of the three new assets clears the 90% bootstrap gate, and none comes
close.** XRP at 46.4% means more than half of block-resampled histories lose
money — that is indistinguishable from no edge. ADA's 61.0% and XLM's 59.5% are
not much better.

Their headline in-sample returns are enormous (ADA +73,560%, XRP +51,698%) and
mean nothing: that is the 2018–2021 altcoin cycle, in-sample, and it is exactly
the kind of number this project retired a 1.75 profit factor for.

Note the win rates: **13–17%**, against BTC's 23% and ETH's 44%. Six or seven
trades in eight lose. A rule with a 13% win rate needs its few winners to be
enormous, and that is precisely the profile that depends on one cycle repeating.

## 4. What this says about trading the requested list

**On the evidence, no.** Not as a basket and not individually:

- **4 of 12 cannot be bought** on either venue (XDC, CREPE, and MIOTA under that
  ticker).
- **5 more lack the history** to be tested under the geometry every other result
  here was held to (HBAR, AVAX, QNT, SUI, ALGO-by-7).
- **SLX has 20 usable bars**, which is not a sample.
- **The 3 that could be tested all fail the bootstrap gate**, two of them by a
  wide margin, with win rates well below BTC's.

The "ISO 20022" framing does not survive contact with this either. The grouping
mixes assets that cannot be traded, assets with no history, and assets that
measurably fail — which is what one expects from a list assembled by theme
rather than by property. **The label is not a property a trading rule can act
on.**

## 5. The honest version of what would help

If the goal is diversifying the trend rule beyond two assets, the selection
criterion should be **liquidity and history**, not narrative. On that basis the
candidates worth testing next are the largest-cap, longest-listed pairs —
SOL, LINK, LTC, BCH, DOT — several of which have both. That is a different
request from this one, and I have not run it.

A caution that applies to any such expansion, measured earlier in this project:
adding instruments to a trend rule raises turnover, and the cost model's 10 bps
taker assumption is **unverified** for the execution venue. At 26 bps the system
lost 13.8% of its profit and at 40 bps, 25.8%. Thinner alts have wider spreads
than BTC/ETH, so the real drag on an expanded universe is larger than the
backtest shows, in a direction the backtest cannot see.
