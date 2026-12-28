# Predeclared per-strategy score thresholds

**Committed BEFORE the code change and BEFORE any run.** Git history is the
evidence of that ordering. A threshold chosen after seeing the result it
produces is not a threshold.

Basis: `docs/CRYPTO_SCORE_FILTER_TEST.md`, `validation/score_filter_test.json`
(3,223 candidates, commit `ded7c78`).

---

## 1. The test this change has to pass first

**Is this lowering a bar to manufacture trades, or correcting a bar set outside
the metric's range?**

It has to be answered before the numbers, because the two are indistinguishable
from the trade count alone, and the first is the failure mode this whole
project exists to catch.

Measured, per family, across every candidate that triggered and was permitted:

| family | bar | candidates | **highest score ever observed** | reached the bar |
|---|---:|---:|---:|---:|
| momentum | 75 | 2,950 | **74.2** | **0 (0.00%)** |
| breakout | 75 | 247 | **73.7** | **0 (0.00%)** |
| pullback | 65 | 6 | 58.4 | 0 (0.00%) |
| reversal | 60 | 20 | 63.7 | 3 (15.00%) |

The momentum and breakout bars are **above the score's ceiling**. No setup of
any kind, in nine years of BTC and ETH, has reached 75. A gate that nothing can
pass is not strict — it is closed, and closing it was not a decision anybody
made deliberately.

So: correcting a bar set outside the metric's range. Any replacement at or
below 74.2 is numerically a reduction, which is why the justification has to
rest on the ceiling and not on the resulting trade count.

**What this change does NOT touch:** no hard risk limit, no acceptance gate
(P1–P12 and E2 stand exactly as predeclared at `a086730`), no entry condition,
no position size, no cost assumption.

---

## 2. The thresholds

### STRATEGY_014 — trend to cash — **bar = 53.4** (its own median)

The only strategy where the score demonstrably ranks setups. Within its 1,593
candidates, monotone across five cohorts:

| cohort | n | mean return | PF |
|---|---:|---:|---:|
| bottom 10% | 159 | −1.72% | 0.69 |
| bottom 25% | 398 | −0.68% | 0.86 |
| all | 1,593 | +2.37% | 1.65 |
| top 25% | 399 | +3.68% | 2.15 |
| top 10% | 160 | +4.60% | 2.53 |

**Why the median and not a higher percentile.** The top decile performed best,
and choosing it *because* it performed best would be fitting this data. The
median is the least aggressive use of a weakly-predictive signal
(within-strategy Spearman +0.129), and it preserves sample size — and sample
size is already the binding constraint, since P1 requires 60 out-of-sample
trades and the rule only makes about 4.4 round trips a year. Picking p90 would
trade a gate it can pass for a gate it cannot.

### STRATEGY_012 (trend) and STRATEGY_013 (Donchian) — **no score gate**

Within-strategy Spearman: `012` **−0.022** (n=1,357), `013` **−0.067** (n=247).

Both are indistinguishable from zero. The bottom-decile outperformance those
strategies showed (+1.83% and +3.54%) is **not** read as the score being
backwards — at a rank correlation of −0.02 the honest reading is that the score
carries **no information** about these setups, and the decile ordering is noise.

So the gate is removed, not inverted. Inverting it would be fitting to noise,
which is the same error as fitting to the top decile, in the other direction.
Authorisation for these two rests on their entry conditions, the regime, the
stop engine and the risk engine — all unchanged.

### STRATEGY_002, 004, 009 — **unchanged, INSUFFICIENT EVIDENCE**

n = 6, 20 and 0 candidates. Nothing can be concluded, so nothing is changed.
`STRATEGY_009` produced no candidate in nine years and is a separate problem.

### Summary

| strategy | family | bar before | bar after | basis |
|---|---|---:|---:|---|
| STRATEGY_012 | momentum | 75 | **none** | ρ −0.022, no information |
| STRATEGY_013 | breakout | 75 | **none** | ρ −0.067, no information |
| STRATEGY_014 | momentum | 75 | **53.4** | ρ +0.129, monotone deciles; median of its own distribution |
| STRATEGY_002 | pullback | 65 | 65 | n=6, insufficient |
| STRATEGY_004 | reversal | 60 | 60 | n=20, insufficient |
| STRATEGY_009 | institutional | 65 | 65 | n=0, insufficient |

---

## 3. What is expected to happen, written down in advance

So that the outcome can be checked against the prediction rather than
rationalised after it.

1. **The trade count rises sharply.** Roughly half of STRATEGY_014's candidates
   now clear its bar, and 012/013 clear unconditionally. This is the intended
   effect of unclosing a closed gate, and it is **not** evidence of anything on
   its own.
2. **Per-trade quality falls relative to the top-decile figures above.** A
   median bar admits median setups. The top-decile +4.60% is not what a
   median-gated 014 should be expected to produce.
3. **The acceptance gates may still fail.** P4 (drawdown), E2 (every fold PF >
   1.3) and P7 (beat the benchmark) are untouched and were failing for reasons
   unrelated to the score. If they still fail, the score was not the binding
   constraint either, and that is a finding.

**If the walk-forward result is worse than before this change, the change is
reverted and recorded as a failed hypothesis.** It is not re-tuned.

---

## 4. The holdout stays reserved

The final 365 bars (2025-11-09 → 2026-11-08) are **not** touched by this work.
They are spent once, after a configuration clears walk-forward, and not before.
Running them against a configuration with a known defect in it would consume
the only clean test left to buy nothing.
