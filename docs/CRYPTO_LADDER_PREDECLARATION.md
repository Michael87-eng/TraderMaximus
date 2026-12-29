# Profit-target ladder: predeclared test

**Committed before the code change and before any run.** Unlike the stop, a
profit-target ladder is **not a risk control** — it decides when to take gains,
not how much can be lost — so nothing is being relaxed here. Every hard limit
stays exactly where it is.

## 1. A third piece of dead configuration

The hypothesis was "`scale_out` caps trend-following's fat-tail winners".
Checking it first found that **`StrategySpec.target_ladder` never reaches the
engine either.** The backtester selects by `strategy_type`:

```python
ladder = self.targets.ladder_for(
    str(signal.features.get("strategy_type", "momentum")), ...)
```

So STRATEGY_014, type `momentum`, has been getting the **momentum** ladder
(+10% for 33%, +15% for 33%) and not the `scale_out` ladder (+5% for 50%, +10%
for 30%) its spec declares. The hypothesis survives — 014 does take profits
that cap winners — but the mechanism is a different ladder than the one named.

This is the third instance of the same defect class in this project, after the
dead risk limits and the never-passed `StopSpec`. The pattern is consistent:
a field is declared on the spec, read by nothing, and the engine silently
substitutes a default. Nothing errors, so nothing surfaces.

**Blast radius, measured:** only STRATEGY_012, _013 and _014 declare a ladder
that differs from their type. All eleven equity and FX strategies already have
`target_ladder == strategy_type`, so honouring the field changes nothing for
them.

## 2. The design

A 2×2 would confound the wiring fix with the hypothesis, so this is a three-run
ladder of changes, each isolating one effect. Cell A is already measured.

| run | wiring | 014's ladder | 014's stop | isolates |
|---|---|---|---|---|
| **A** (have) | by type | momentum | 5% | baseline: **+8,311.61 / PF 2.04 / Sharpe 0.82** |
| **B** | honoured | scale_out | 5% | the wiring fix alone |
| **C** | honoured | **trend_hold** | 5% | removing 014's targets |
| **D** | honoured | **trend_hold** | 200DMA | targets removed *and* the stop that lets a trend run |

`B − A` is the cost of honouring the declared ladders for 012/013/014.
`C − B` is the scale-out hypothesis proper.
`D − C` is whether the two only work together.

**D re-introduces the reverted trend stop deliberately.** The revert condition
said do not re-tune the stop *on its own*, and this is not that: with a 5% stop
014 is stopped out in a median of 4 days and never holds a winner long enough to
reach a target, so testing target removal at a 5% stop is close to a null
experiment. D is the only cell where the hypothesis can express itself. If D
loses, both are reverted.

## 3. The new ladder

```python
TREND_HOLD = TargetLadder(targets=(), hold_rule="no profit target; exit on
                          invalidation or stop")
```

No rungs. A trend-to-cash rule exits when its trend ends, which is what
`close_below_ma200` already says. This is what B5 does, and B5's Sharpe of 1.88
is the number every result here is measured against.

## 4. Predictions, recorded in advance

1. **B is close to A, and may be slightly worse.** `scale_out`'s first rung is
   +5% against the momentum ladder's +10%, so honouring it takes profits
   *earlier* on 012 and 013 — the two strategies that currently produce all the
   profit. A small loss here would not be surprising.
2. **C is close to B.** 014 takes 2 trades at a 5% stop; removing targets from
   2 trades cannot move a 95-trade result much.
3. **D is the real test.** 014's holding period should lengthen as it did in the
   stop test (4 → 28 days) and its winners should no longer be truncated.
4. **P7 probably still fails.** 014 at 1.41% notional across ~4 trades cannot
   lift a pooled per-bar Sharpe from 0.82 to past 1.88, whatever its own
   profit factor does.

## 5. Revert condition

Each cell is compared against the best result so far, not against the cell
before it. **If D is worse than +8,311.61 / PF 2.04 / Sharpe 0.82, the ladder
change and the stop change are both reverted** and recorded as failed, not
re-tuned. The wiring fix is a bug fix and is kept either way, as the `StopSpec`
wiring was, with its cost reported separately.

If every cell fails, the conclusion is stated plainly: a 200-day moving average
beats this architecture, and the remaining question is not which parameter to
change but whether the architecture is the right one.

## 6. Unchanged

`max_risk_per_trade` 0.5%, `max_exposure_per_trade` 5%, portfolio and
asset-class exposure, ES_95, the V4 reject-don't-tighten rule, every acceptance
gate P1–P12 and E2, and the reserved 365-bar holdout.
