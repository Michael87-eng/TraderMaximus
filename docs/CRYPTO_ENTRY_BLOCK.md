# The entry block: STRATEGY_014 loses 805 of 807 contests on a tie

**EXECUTED.** `tools/entry_funnel_014.py`, production objects only, both pairs,
5,938 bars. Diagnostic only — nothing was changed.

## The funnel

| stage | bars |
|---|---:|
| bars evaluated | 5,938 |
| **raw 200DMA would be long** | **3,253** |
| STRATEGY_014 triggers | **3,253** (identical — its entry *is* `close > ma200`) |
| regime permits nothing | −832 |
| momentum family vetoed | −828 |
| regime OK | 1,593 |
| below its own 53.4 score bar | −786 |
| **qualifies** | **807** |
| **wins selection** | **2** |
| **loses selection** | **805 — 100% to STRATEGY_012** |

**014 wins 2 of the 3,253 bars the raw rule would be long: 0.06%.**

## The mechanism is a tie-break

The margin of defeat across all 805 losses: **median 0.0 points, mean 0.0.**
014 scores 59.6. STRATEGY_012 scores 59.6. **Every contest is an exact tie.**

```python
best = max(qualifying, key=lambda c: c.total)   # strategy/engine.py
```

Python's `max` returns the **first** maximal element. `STRATEGY_012` sits at
index 11 of `ALL_STRATEGIES` and `STRATEGY_014` at index 13, so **012 wins every
tie by its position in a tuple literal.** Reversing the list would reverse the
outcome, and nothing about either strategy's merit would have changed.

**Why they tie is not an accident.** The nine-component score is a function of
the features, the regime and the *family*. A strategy's identity is not an
input — `SignalScoringEngine.score()` takes no `strategy_id`. Two momentum
strategies triggering on the same bar therefore **must** score identically;
there is no component in the rubric that could separate them. The tie is
structural, so the tuple ordering decides every same-family contest in the
system, silently and deterministically.

## The adverse selection this creates

This is the part that explains 0-for-9.

| strategy | entry conditions |
|---|---|
| STRATEGY_012 | `close_above_ma50` **and** `adx_above_25` |
| STRATEGY_014 | `close_above_ma200` |

014 only reaches the book on bars where 012 did **not** qualify — that is,
where price is above its 200-day average but **below its 50-day average, or ADX
is under 25.** Price above the long trend while short-term momentum has already
failed.

**For a trend-following entry that is the worst available moment, and it is the
only moment 014 is permitted to act.** The strategy is not merely starved of
trades; the 2 it gets are adverse-selected against its own thesis.

That is a complete explanation of a result that three parameter changes could
not touch:

| configuration | trades | P&L | best win |
|---|---:|---:|---:|
| baseline | 2 | −250 | — |
| 200DMA stop | 4 | −805 | — |
| 200DMA stop, no targets | 3 | −919 | **+0** |

0-for-9. Not because the stop was wrong, the ladder was wrong, or the score was
too high — all three were tested and reverted — but because the only bars it is
allowed to trade are the bars its own strategy says not to.

## What this is and is not

**It is not a tuning problem.** No threshold produces a different answer: at any
score bar, 014 ties with 012 and loses on list order.

**It is a category error in the architecture.** A 200-day trend-to-cash rule and
a one-day momentum scalp are different *products* with different horizons, not
two candidates competing for one slot. Forcing them to compete on a single
family-level score, then breaking the inevitable tie by declaration order, is
the design mistake. The score was never built to rank strategies against each
other — only setups of one kind against the same kind.

**It is the fourth instance of the same defect class**, after the dead risk
limits, the never-passed `StopSpec`, and the ignored `target_ladder`: behaviour
determined by something nobody chose, with nothing raising an error. Here it is
worse than the others, because the deciding input is the order of lines in a
file.

## Options, none taken

Fixing this changes behaviour, so it is the user's decision:

1. **Let a symbol hold more than one strategy's position at a time.** The engine
   returns one signal per symbol by design; `max_positions=3` already exists to
   bound concurrency, so the single-candidate rule is belt-and-braces. Most
   direct fix, largest blast radius.
2. **Break ties deliberately** — by horizon, by the strategy's own validated
   track record, or by refusing to rank across horizons at all. Smaller change
   than (1) but still picks one winner per bar.
3. **Run STRATEGY_014 in its own sleeve**, with its own capital, not competing
   for a slot. Architecturally the most honest: it is the benchmark's rule, it
   has a different horizon, and it has independently validated out of sample
   (pooled OOS PF 3.29 BTC, 9.33 ETH standalone).
4. **Drop STRATEGY_014 from the system** and run the 200DMA separately.

(3) and (4) converge on the same practical arrangement and are the two I would
put forward. (1) and (2) keep a long-horizon trend rule inside a pipeline built
to rank short-horizon setups, which is the arrangement that produced this.

## Caveat on what was measured

The funnel reconstructs the selection contest from production objects. It does
**not** run the portfolio, so it does not account for slots already filled by
open positions — the true win count could be lower still, never higher. The
2-of-3,253 figure is an upper bound on 014's access.
