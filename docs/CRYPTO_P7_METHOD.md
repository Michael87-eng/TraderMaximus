# P7: making the benchmark comparison like-for-like

**Committed before the change and before any run.** P7's *definition* is
unchanged — "beat the best benchmark on risk-adjusted terms". What changes is
that both sides are now measured the same way. The result can flip PASS/FAIL,
so the method is written down first and both the old and new numbers are
reported.

## What was wrong

P7 compared **1.11 against 1.69**. Three mismatches, any one of which
invalidates the comparison:

| | system | benchmark |
|---|---|---|
| sample | 5 **out-of-sample** folds | the **whole research span**, in-sample |
| estimator | pooled **per-trade** returns, annualised by trade frequency | **per-bar** equity returns, annualised at 365 |
| span | 5 × 365 test bars | 3,006 continuous bars |

The benchmark had the easier sample, a different estimator and a longer span.
Comparing those two numbers to two decimal places was not meaningful in either
direction.

## The fix

**Both sides, identical treatment:**

1. **Same folds.** Every benchmark is evaluated on each fold's **test window
   only**. The train window is used solely to form the moving average — exactly
   as it is used as warm-up for the system — and is never scored. The system's
   equity curve is trimmed to the test window for the same reason: the
   backtester marks equity on every bar of the slice, and leaving the flat
   warm-up bars in would deflate its own volatility and inflate nothing.
2. **Same estimator, stated.** The primary is **per-bar Sharpe on the equity
   curve, annualised at 365**. Reasons it is the primary rather than per-trade:
   it is the standard definition; it is computable for a continuous strategy
   and an event-driven one alike, so it does not privilege either; and it
   charges a strategy for the capital it ties up, which is the question a
   person with $100,000 is actually asking.
3. **Pooled the same way.** Per-bar returns are concatenated across the five
   non-overlapping test windows into one series, for the system and for each
   benchmark, then Sharpe is taken once. Non-overlapping windows make
   concatenation legitimate.
4. **Per-trade Sharpe is still reported**, as a secondary, for both sides. If
   the two estimators disagree about the ranking, that is itself worth seeing
   and will be said plainly.

## Benchmark set, unchanged except for one addition

B1 cash, B2 buy-and-hold BTC, B3 buy-and-hold ETH, B4 50/50 monthly rebalance,
B5 BTC 200-day MA to cash, and **B6 ETH 200-day MA to cash** — added because
the system trades both pairs, so restricting the trend benchmark to BTC gave it
an arbitrary advantage or handicap depending on which pair happened to do
better. P7 takes the **best** Sharpe of the set, as predeclared.

## What this does not change

No hard risk limit, no other gate, no threshold, no entry condition, no cost
assumption, and not the reserved holdout. Only how two numbers are computed so
they can be compared.

## Expected outcome, written in advance

The benchmark's Sharpe should **fall** when it is restricted to out-of-sample
test windows and measured per-bar, because its 1.69 came from a continuous
in-sample run across a period containing two large bull markets. The system's
should **change little**, since it was already out-of-sample — though trimming
the warm-up bars out of its curve may move it either way.

If the benchmark still wins after this, P7 is a genuine failure and the system
does not beat a moving average. If the system wins, P7 passes and the earlier
reading was an artifact of comparing two different measurements.
