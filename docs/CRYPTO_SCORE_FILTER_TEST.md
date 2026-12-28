# Does the signal score predict trade outcomes?

**EXECUTED.** `tools/score_filter_test.py`, commit `ded7c78`. Raw rows:
`validation/score_filter_test.json` (3,223 candidates).

The question the whole architecture argument rested on, and which had never
been tested: the score rejects setups below a family bar — do the rejected
setups actually do worse?

## Method

For every bar where a strategy's entry conditions trigger **and** the regime
permits the family, the score is computed and the trade is then simulated
**regardless of that score**. The counterfactual is the point: the accepted
cohort is visible in any backtest, the rejected cohort is not.

Each candidate is a standalone single position — entry at the next bar's open,
the real `StopLossEngine` stop checked against each bar's low, the real
`LADDERS` targets, the spec's own `check_invalidation` exit, its
`max_holding_days` time stop, 12 bps charged each way. Every component comes
from the production objects. An earlier tool in this project reimplemented one
line of the stop rules and moved its own headline number 8.6×; that is why.

Data is the Binance venue archive, 50 days stale at time of running, which does
not bear on a historical question.

## Result 1 — the gate is not selective, it is shut

| family | bar | candidates | max score ever seen | reached the bar |
|---|---:|---:|---:|---:|
| momentum | 75 | 2,950 | **74.2** | **0 (0.00%)** |
| breakout | 75 | 247 | **73.7** | **0 (0.00%)** |
| pullback | 65 | 6 | 58.4 | 0 (0.00%) |
| reversal | 60 | 20 | 63.7 | 3 (15.00%) |

Across all 3,223 candidates the score ranges 30.6 → **74.2**, with p99.9 at
74.0. **The momentum and breakout bars sit above the score's observed
ceiling.** Of 3,223 candidates the score would accept **3**.

So the earlier finding — "the score rejects the best rule on 100% of bars" — is
confirmed and explained. It is not that those setups scored badly. It is that
no setup of any kind has ever reached 75.

The accepted cohort is **n = 3**. Nothing is concluded from accepted-versus-
rejected, and the three-trade comparison the tool prints is reported only
because suppressing it would be worse.

## Result 2 — pooled, the score looks like a working filter

| cohort | n | mean return | win rate | PF |
|---|---:|---:|---:|---:|
| bottom 10% by score | 321 | **−1.20%** | 46.4% | 0.74 |
| bottom 25% | 805 | +0.33% | 51.8% | 1.08 |
| all candidates | 3,223 | +1.63% | 55.4% | 1.54 |
| top 25% | 806 | +2.23% | 54.6% | 1.76 |
| top 10% | 325 | +2.93% | 56.6% | 2.09 |
| top 5% | 163 | **+4.21%** | 60.1% | 2.96 |

Monotone across the whole range. Spearman rank correlation +0.0441 — positive,
and very weak per unit of score.

(Choosing a percentile from this same data is in-sample threshold fitting. The
table is a hypothesis, not a result.)

## Result 3 — within strategies, it falls apart

This is the finding. Pooled monotonicity can come from the score ranking
*strategies* rather than *setups*, so each large sample was tested on its own.

**STRATEGY_014, trend-to-cash (n = 1,593) — the score works:**

| cohort | n | mean return | win rate | PF |
|---|---:|---:|---:|---:|
| bottom 10% | 159 | **−1.72%** | 49.1% | 0.69 |
| bottom 25% | 398 | −0.68% | 52.0% | 0.86 |
| all | 1,593 | +2.37% | 66.3% | 1.65 |
| top 25% | 399 | +3.68% | 68.9% | 2.15 |
| top 10% | 160 | **+4.60%** | 71.2% | 2.53 |

A 6.3-point spread between the top and bottom decile, monotone throughout.

**STRATEGY_012, trend (n = 1,357) — the score is inverted:**

| cohort | n | mean return | win rate | PF |
|---|---:|---:|---:|---:|
| top 10% | 136 | +0.96% | 41.9% | 1.34 |
| all | 1,357 | +0.84% | 44.2% | 1.35 |
| **bottom 10%** | 135 | **+1.83%** | 53.3% | **1.82** |

**STRATEGY_013, Donchian (n = 247) — also inverted:**

| cohort | n | mean return | win rate | PF |
|---|---:|---:|---:|---:|
| top 10% | 25 | +1.29% | 52.0% | 1.58 |
| all | 247 | +1.41% | 47.8% | 1.58 |
| **bottom 25%** | 61 | **+3.54%** | 57.4% | **3.03** |

Within-strategy Spearman: `014` **+0.129**, `012` −0.022, `013` −0.067,
`004` −0.017.

So the pooled result is **composition-driven**. STRATEGY_014 is both the
best-performing strategy and the one where the score ranks correctly, and it is
the largest sample, so it carries the pooled table.

## Verdict

**Neither "filter" nor "confound". A rubric that measures something different
in each family, with a gate set above its own ceiling.**

Three separable facts:

1. **The thresholds are unreachable.** Momentum and breakout are gated at 75
   against a ceiling of 74.2. This alone accounts for the system taking 5
   trades in 30,710 bar-evaluations, and it is a straightforward defect.
2. **For STRATEGY_014 the score has real predictive power.** Top decile
   +4.60% against bottom decile −1.72%, monotone, n=1,593. For the one
   strategy that showed any promise, the score is a genuine enhancement.
3. **For STRATEGY_012 and STRATEGY_013 it is inverted.** The lowest-scoring
   setups outperformed. A single rubric cannot be applied across families.

### This revises the earlier recommendation

`docs/CRYPTO_COMPLEXITY_VERDICT.md` concluded "consolidate to the simpler
system" partly because the score rejected the best rule. It does — but **not
because the score is wrong about that rule**. It ranks STRATEGY_014's setups
well. The rejection is a threshold defect, not a scoring defect.

The score cannot serve as a **global** gate. It can plausibly serve as a
**per-strategy** one, and for STRATEGY_014 the evidence says it would add
value. That is a different and more useful conclusion than deleting it.

### Caveats, stated rather than buried

- The top/bottom cohorts are in-sample. A percentile threshold chosen here must
  be predeclared and tested on an untouched window before it means anything.
- Three strategies were tested and one worked. That is a multiple-comparison
  risk, tempered by n=1,593 and a clean monotone gradient across five cohorts.
- These are standalone single positions: no position limits, no capital
  constraint, overlapping trades permitted. They measure the score's
  relationship to a setup's own outcome, not portfolio performance.
- STRATEGY_002 (n=6), STRATEGY_009 (n=0) and the pullback family (n=6) are too
  small to say anything about. `009` produced no candidate at all.

## Next measurement

Predeclare a per-strategy percentile threshold — the natural candidate is the
median of each strategy's own observed score distribution — freeze it, and test
it once on the reserved 365-bar holdout. For STRATEGY_014 that is a real
hypothesis with a mechanism behind it. For STRATEGY_012 and STRATEGY_013 the
honest move is to drop the score from their authorisation path entirely, since
it is actively anti-predictive for both.
