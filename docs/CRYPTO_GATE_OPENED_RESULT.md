# Result: opening the score gate

**EXECUTED.** Thresholds predeclared at `ea1c346`, **before** the code change
and before any run. Logs: `tools/validate_crypto.py --horizon {short,medium,long}`.

## Headline

| horizon | trades | net PF | Sharpe | max DD | net P&L | gates passed | verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| Short (1h) | 98 | 1.58 | 1.09 | 0.9% | +$1,446 | 3/11 | INSUFFICIENT EVIDENCE |
| Medium (1d) | 95 | 2.13 | 1.11 | 2.7% | **+$8,747** | **9/11** | FAIL |
| Long (1d) | 95 | 2.13 | 1.11 | 2.7% | **+$8,747** | **10/11** | FAIL |

Medium went from **1 trade and +$304** to **95 trades and +$8,747 (+8.7%)** on
$100,000, across five non-overlapping out-of-sample years. Block bootstrap
99.2%. That is the first measurable, positive, out-of-sample result this
project has produced.

Every one of the three predictions written down in advance held: the trade
count rose sharply, per-trade quality fell against the top-decile figures, and
some gates still fail for reasons unrelated to the score.

## A second measurement defect, found and fixed

The first run reported **aggregate Sharpe 0.00** while individual folds
reported 1.51, 0.87 and 1.08. `compute_metrics(trades)` derives Sharpe from an
equity curve, and the aggregate call passed none — so **gates P6 and P7 were
testing a number nobody had computed**.

Fixed in `validate_crypto.py` (not in `compute_metrics`, whose per-fold
behaviour is correct and tested) by pooling per-trade returns and annualising
by the *observed* trade frequency rather than by calendar bars, since a
strategy in cash half the time does not hold a position continuously. With it
computed, P6 passes at **1.11**.

That is the third time in this project a headline number turned out to be a
measurement artifact rather than a result. The pattern is consistent: every one
was found by checking an internal inconsistency, never by the number looking
implausible on its own.

## Medium / long walk-forward

| fold | trades | win rate | net PF | Sharpe | max DD |
|---|---:|---:|---:|---:|---:|
| wf_0 | 31 | 35.5% | 3.18 | 1.51 | 1.0% |
| wf_1 | 4 | 25.0% | **0.31** | −0.43 | 0.7% |
| wf_2 | 19 | 42.1% | 3.29 | 0.87 | 0.9% |
| wf_3 | 21 | 42.9% | 2.56 | 1.08 | 1.5% |
| wf_4 | 20 | 20.0% | **0.92** | −0.11 | 2.7% |

Six distinct calendar years traded (2020–2025). Largest single year 33% of
P&L, largest single trade 16% — both inside the concentration limits.

## What still fails, and whether each is real

**P7 — beat the best benchmark Sharpe: 1.11 against 1.69. This is the real
one,** and it is the gate that matters most for the stated goal.

One caveat on its precision, in both directions: 1.69 is a *continuous,
fully-invested, in-sample* run of the 200DMA across the whole research span,
while 1.11 is *pooled per-trade across five out-of-sample folds*. Those are not
like-for-like. The benchmark's own walk-forward folds were 2.87, −0.83, 2.23,
2.26 and 1.51, so it very likely still wins — but P7 as currently computed
compares two different things and should be put on a common footing before
either number is trusted to two decimal places.

**E2 — every fold PF > 1.3: 3/5.** wf_1 (PF 0.31, 4 trades) and wf_4 (PF 0.92)
fail. wf_1 is a bear-market window. This gate demands a strategy that never has
a flat year, which no trend-following strategy satisfies, and the 200DMA fails
it too (3/5 and 4/5).

**P3 — at least 3 distinct regimes traded: 2.** Structurally impossible as
configured. After the regime recalibration only RANGE and TREND_UP are
tradeable at all — TREND_DOWN, UNKNOWN, MARKET_CORRECTION and BEAR_MARKET
permit nothing for a long-only system. A gate asking for 3 of 2 is the same
class of defect as a score bar set above the score's ceiling, and it is noted
rather than quietly relaxed.

**Short horizon — positive but not an edge.** +$1,446 and PF 1.58 look
encouraging and the concentration numbers refuse them: the largest single trade
is **46% of all profit**, the largest year is **93%**, and the block bootstrap
is **59.7%** — four resamples in ten lose money. wf_4 alone (PF 6.53) carries
the result. One good trade is not a strategy. INSUFFICIENT EVIDENCE is the
correct verdict and the trade count (98 of a required 200) could not support a
positive claim anyway.

## One thing the horizon split is not testing

Medium and long produced **identical trades** — 95, +$8,747, the same folds.
Their geometry differs only in the length of the training window, and the
training window is warm-up that is never scored. At daily resolution the two
"horizons" are the same strategies on the same test bars with different
warm-up. They are not two independent results and must not be counted as two.

## Status against the goal

For the first time there is a crypto configuration with a real out-of-sample
sample and a positive result: **95 trades, PF 2.13, Sharpe 1.11, 2.7% maximum
drawdown, 99.2% of bootstrap resamples profitable, over six calendar years.**

It is not yet deployable and the honest reasons are:

1. It does not beat a 200-day moving average on risk-adjusted terms.
2. Two of five one-year folds were flat to negative (PF 0.31 and 0.92).
3. Lot rounding remains unvalidated — `exchangeInfo` is geo-blocked, so no
   paper trade is authorised regardless of performance.
4. The holdout is untouched and must stay that way until a configuration
   clears walk-forward.
