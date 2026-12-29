# Trend stop relaxation: tested, failed, reverted

**EXECUTED.** Predeclared at `b9e6827`. The revert condition written there was
tripped, so the change is reverted and recorded as a failed hypothesis rather
than re-tuned.

## The result

| | baseline | with the trend stop | verdict |
|---|---:|---:|---|
| net P&L | +8,324.20 | **+7,764.24** | worse |
| net profit factor | 2.04 | **1.89** | worse |
| per-bar Sharpe | 0.82 | **0.75** | worse |
| pooled Sharpe | 1.06 | 0.92 | worse |
| trades | 95 | 100 | — |

The predeclared condition was: *worse than +8,324.20 / PF 2.04 / Sharpe 0.82 →
reverted, not re-tuned.* All three are worse. Reverted.

## The mechanism worked. The hypothesis was still wrong.

This is the part worth keeping. Every mechanical prediction came true:

| STRATEGY_014 | before | after | predicted? |
|---|---:|---:|---|
| median holding period | 4 days | **28 days** (max 57) | yes — "lengthens sharply" |
| position size | 4.61% | **1.41%** of equity | yes — "falls to roughly 3.3%" |
| trades | 2 | 4 | yes |
| **P&L** | −250 | **−805** | **no** |

The stop went where it belonged, the rule held for a month at a time instead of
four days, and it **lost more than twice as much**. Three of its four exits were
still stops — even a 35% stop got hit.

So the diagnosis was right that the stop was in the wrong place, and wrong that
the stop was what stood between this system and the benchmark. A correctly
placed stop is better engineering and did not help.

The other two strategies barely moved: STRATEGY_012 −362, STRATEGY_013 −66,
consistent with their declared specs already matching the asset-class default.

## A real bug, found and KEPT fixed

Separate from the hypothesis, and the reason the revert is not a clean
`git revert`:

**`RiskEngine` called `StopLossEngine.compute()` with no stop overrides at all.**
`atr_multiplier`, `max_stop_pct` and `min_stop_pct` were never passed, so
**every strategy's declared `StopSpec` was dead configuration** and every stop
in the system fell back to the asset-class default.

This corrects something stated in `docs/CRYPTO_EXPOSURE_DIAGNOSIS.md`:
STRATEGY_014's `max_stop_pct=0.99` was described there as *clamped* to 5%. It
was not clamped — the engine takes a strategy override as a **replacement**, not
a minimum, so 0.99 would have been honoured had it ever arrived. It never
arrived. The effect on 014 was the same either way; the mechanism was not what
that document said.

The wiring is fixed and stays fixed: `Signal` now carries the three stop
parameters, the strategy engine populates them from the spec, and the risk
engine passes them through. Pinned by tests, including one that fails if the
risk engine drops any of the three.

Cost of keeping it: **$12.59** across 95 trades (+8,324.20 → +8,311.61), from
`atr_multiplier=2.0` now being honoured instead of the volatility-percentile
default. PF, bootstrap and trade count are unchanged.

Consequence worth noting: STRATEGY_014's spec now reads
`max_stop_pct=0.05, use_structure=False` rather than the old `99.0/0.99`
sentinel. Those numbers meant "no stop" and were silently discarded; writing
them back now that the spec is honoured would place a 99% stop, size the
position at **0.51%** of equity, and cut exposure to a third. The spec now
states what the engine actually applies.

## What this leaves

The 200-day MA rule earns Sharpe 1.88 standalone and loses money inside this
system even with a month-long holding period and its stop in the right place.
The gap is therefore **not** the stop. Three candidate causes, **none tested**,
because the revert condition says do not re-tune:

1. **`target_ladder="scale_out"`.** STRATEGY_014 takes profit at targets. A
   trend follower must not — its entire edge is a few very large winners, and
   scaling out caps exactly those. B5 never takes a profit target; it exits on
   the MA cross and nothing else. This is the most likely cause by some margin.
2. **It has a stop at all.** B5 has none. Any stop can fire during a drawdown
   the benchmark rides through and profits from.
3. **Slot competition.** `max_positions=3`, and STRATEGY_012 opens 86 trades to
   014's 4. The trend rule may simply not get a slot when it wants one.

Each is a separate authorisation, and (1) in particular is not a risk control at
all — it is a profit-taking rule, so testing it relaxes nothing.

## Unchanged throughout

`max_risk_per_trade` 0.5%, `max_exposure_per_trade` 5%, portfolio and
asset-class exposure, ES_95, the V4 reject-don't-tighten rule, every acceptance
gate P1–P12 and E2, STRATEGY_012 and STRATEGY_013's stops, and the reserved
365-bar holdout.
