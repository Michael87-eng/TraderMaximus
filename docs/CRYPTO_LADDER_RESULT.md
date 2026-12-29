# Profit-target ladder: tested across four cells, all worse, reverted

**EXECUTED.** Predeclared at `d69fca5`. Every cell lost to the baseline, the
revert condition was tripped, and both the ladder change and the stop change are
reverted.

## The factorial

| cell | configuration | net P&L | PF | per-bar Sharpe |
|---|---|---:|---:|---:|
| **A** | baseline | **+8,311.61** | **2.04** | **0.82** |
| B | declared ladders honoured, 014 on `scale_out` | +5,830.31 | 1.73 | 0.69 |
| C | 014 on `trend_hold` (no targets) | +5,655.88 | 1.70 | 0.66 |
| D | 014 on `trend_hold` **and** the 200DMA stop | **+4,974.00** | 1.57 | 0.58 |

**Monotonically worse at every step.** The hypothesis is dead.

## What each step cost

**`B − A` = −$2,481.** Honouring the ladder each spec declares made things
much worse, and not because of STRATEGY_014. `scale_out` takes 50% off at +5%
where the momentum ladder waits until +10%: STRATEGY_012 fell from +5,976 to
+3,943 and STRATEGY_013 from +3,021 to +2,047 — **$3,007 between them**. The
specs declared a worse ladder than the one the engine was accidentally applying.
The bug was helping.

**`C − B` = −$174.** As predicted: STRATEGY_014 takes 2 trades at a 5% stop, and
removing targets from 2 trades cannot move a 95-trade result.

**`D − C` = −$682.** The decisive cell, and the hypothesis failed in it. With no
profit target *and* a stop at the 200DMA, STRATEGY_014 held for a median of 27
days (max 57) and lost **−919**.

## The finding that matters

**STRATEGY_014 has never produced a single winning trade in any configuration
tested:**

| configuration | trades | median hold | P&L | best win |
|---|---:|---:|---:|---:|
| baseline (5% stop, momentum ladder) | 2 | 4 days | −250 | — |
| 200DMA stop, momentum ladder | 4 | 28 days | −805 | — |
| 200DMA stop, no targets | 3 | 27 days | −919 | **+0** |

Standalone, the same 200-day-MA rule earns **Sharpe 1.88** on these exact
windows. Inside this system it has gone 0-for-9 across three configurations.

So the cause is not the stop, not the ladder, and not the score. The one fact
that survives all three tests: **014 gets 2–4 entries where the raw rule would
take roughly 22 over five years** — about a seventh. Whatever is wrong is
upstream of exit management entirely, in whether the trade is taken at all.

Three candidates remain, **untested**: its score bar of 53.4, the regime
permission, and slot competition — `max_positions=3` against STRATEGY_012's
86–89 trades.

## What is kept

**The wiring fix.** `StrategySpec.target_ladder` now reaches the engine. This
is the third field in this project found declared on a spec and read by nothing,
after the dead risk limits and the never-passed `StopSpec`. Kept, as that one
was.

**The specs now declare the ladder they were validated on** — `momentum` for
012 and 014, `breakout` for 013. Every result in this project's history was
produced with those, because the engine selected by `strategy_type`;
`scale_out` was never actually run until cell B. Correcting the spec to the
validated ladder makes it truthful and keeps the configuration the entire
validation history refers to, instead of silently adopting an untested one.
Verified: the baseline returns to **+8,311.61 / PF 2.04 / Sharpe 0.81 /
bootstrap 98.8% / 95 trades** — identical to cell A, so the fix costs nothing.

`trend_hold` is kept as an available, tested ladder even though it lost.

## The conclusion the predeclaration committed to

*"If every cell fails, the conclusion is stated plainly: a 200-day moving
average beats this architecture, and the remaining question is not which
parameter to change but whether the architecture is the right one."*

Every cell failed. Four authorised changes have now each been measured —
score thresholds, the stop, the ladder, and the comparison method itself — and
the gap to B5 has not narrowed once. It went 0.86 → 0.82 → 0.81 against a
steady 1.88.

**On the evidence, a 200-day moving average on BTC is the better use of
capital, and this system does not beat it.** The next question worth asking is
not which parameter to move. It is why a nine-strategy, regime-gated,
score-ranked pipeline cannot reproduce a rule that fits on one line.

## Unchanged

`max_risk_per_trade` 0.5%, `max_exposure_per_trade` 5%, portfolio and
asset-class exposure, ES_95, the V4 reject-don't-tighten rule, every acceptance
gate P1–P12 and E2, and the reserved 365-bar holdout.
