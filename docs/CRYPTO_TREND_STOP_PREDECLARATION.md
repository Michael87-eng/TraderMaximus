# Relaxing the trend stop — predeclared

**Authorised by the user**, who was told plainly this is a hard risk control
and chose to relax it. Committed **before** the code change and before any run.

## 1. The naive version of this change makes things worse

STRATEGY_014 declares `max_stop_pct=0.99` — no stop. The obvious
implementation is to honour that. It is wrong, and the reason is arithmetic
in `sizing.py`:

```
raw_quantity = risk_budget / stop_distance
```

Stop distance is the **denominator** of position size. A wider stop makes each
position *smaller*, not larger:

| stop width | raw size | position after the 5% cap | what binds |
|---|---:|---:|---|
| 5% (today, clamped) | 10.00% | **5.00%** | exposure cap |
| 15% (at the 200DMA) | 3.33% | **3.33%** | risk budget |
| 35% | 1.43% | 1.43% | risk budget |
| **99% (the spec's literal value)** | 0.51% | **0.51%** | risk budget |

Capital deployed is time in market × position size:

| | time | size | deployed |
|---|---:|---:|---:|
| today | 18.3% | 5.00% | 0.92% |
| **MA stop, held like B5** | 55% | 3.33% | **1.83%** |
| spec's literal 0.99, held like B5 | 55% | 0.51% | **0.28%** |
| B5 200DMA | 57% | 100% | **57.00%** |

**Honouring `0.99` literally would cut exposure to a third of what it is now.**
The holding period would lengthen and the position would shrink faster than the
holding period grew.

## 2. What is actually being changed

Not "remove the stop". **Put the stop where the strategy's real invalidation
is.**

STRATEGY_014 exits on `close_below_ma200`. That is its risk control, it is
tested, and it is what B5 uses. The 200-day MA in an uptrend sits roughly
10–20% below price — wide enough that daily noise does not touch it (crypto's
median ATR is 4.9%, so a 5% stop is inside one day's range), and narrow enough
to permit a sensible position.

Three changes, narrowly scoped:

1. **`StopSpec.structure_source`** — a new optional field. When a strategy sets
   it, `structure_level()` reads that feature instead of the pivot-based
   `nearest_support()`. STRATEGY_014 sets `structure_source="ma200"`.
2. **STRATEGY_014's stop becomes structural**: `use_structure=True`,
   `atr_multiplier=2.0` (down from the sentinel 99.0),
   `max_stop_pct=0.35`.
3. **The crypto 5% cap is overridden for this strategy only**, via the
   per-strategy override `StopLossEngine` already accepts
   (`max_stop_pct` parameter, line 176). STRATEGY_012, STRATEGY_013 and every
   other strategy keep the 5% cap.

**0.35 is chosen** because B5's own maximum drawdown over the research span is
35.7%: a stop tighter than that would have exited the benchmark during a
drawdown it survived and profited from. It is not chosen by scanning for the
value that produces the best result.

## 3. What is NOT changed

- `max_risk_per_trade = 0.005` — untouched
- `max_exposure_per_trade = 0.05` — untouched
- `max_portfolio_exposure`, `max_asset_class_exposure`, ES_95 — untouched
- The V4 rule that a structure distance beyond `max_pct` **REJECTS** the trade
  rather than tightening the stop — untouched, and now actually load-bearing:
  if the 200DMA is more than 35% away, the trade is refused.
- Every acceptance gate, P1–P12 and E2 — untouched
- STRATEGY_012 and STRATEGY_013 stops — untouched at 5%
- The reserved 365-bar holdout — untouched

## 4. Predictions, recorded in advance

1. **STRATEGY_014's trade count rises and its holding period lengthens
   sharply** — from 2 trades held 4 days toward something like B5's ~4 round
   trips a year held for months.
2. **Per-position size falls**, from 4.61% to roughly 3.3% of equity. This is
   expected and is not a regression.
3. **Capital deployed roughly doubles**, from ~0.92% to ~1.8% of equity on an
   average bar. **This still leaves a ~30× gap to B5's 57%.**
4. **Drawdown rises.** A stop 15–35% away loses more when hit. P4 allows 25%
   and currently reads 2.7%, so there is room, but this is the gate most
   likely to move.
5. **P7 very probably still fails.** Doubling 0.82 would not reach 1.88, and
   Sharpe does not scale with exposure anyway.

## 5. The honest limit of this change

Even done correctly, this cannot close the gap, and the reason should be
stated before the result rather than after it: **with 0.5% risk per trade, no
stop placement produces a large position.** B5 risks roughly 35% of capital in
a drawdown; this system risks 0.5% per trade. That is a ~70× difference in risk
appetite, and it is the real binding constraint once the stop is placed
correctly.

So this change is worth making because the stop is currently in the wrong place
— it is better engineering regardless of the outcome. It is **not** expected to
make the system beat a moving average. If the user wants that, the decision
that matters is `max_risk_per_trade`, and that is a much larger decision than
this one.

**Revert condition:** if walk-forward comes back worse than
`+8,324.20 / PF 2.04 / Sharpe 0.82`, the change is reverted and recorded as a
failed hypothesis, not re-tuned.
