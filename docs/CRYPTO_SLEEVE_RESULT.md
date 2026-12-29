# Sleeve result: the entry block was real, and fixing it still loses to a moving average

**EXECUTED.** Predeclared at `782a5fd`. `tools/validate_sleeves.py`, same folds,
same costs, same like-for-like Sharpe as every other result here.

## The prediction I got wrong — and it is the good news

The predeclaration said *"014 probably still loses, because the 5% stop still
truncates it. Being wrong here would be the good outcome."*

I was wrong. Given its own sleeve, STRATEGY_014 went from **2 trades and −$250**
to **80 trades and +$2,951.93 on $50,000 — +5.9%**, profitable in 3 of 5 folds.
It had been 0-for-9 across three configurations with a best winning trade of
**+0**.

**So the entry block was the cause.** It was not the stop, the ladder, or the
score — all three were tested and reverted. STRATEGY_014 was losing because the
only bars it could trade were the bars its own thesis said to avoid, and
removing the contest with STRATEGY_012 fixed it. The diagnosis in
`docs/CRYPTO_ENTRY_BLOCK.md` is confirmed by the repair.

## And the combination still fails

| series | bars | **Sharpe** | mean/bar | trades |
|---|---:|---:|---:|---:|
| trend sleeve (014 alone) | 1,825 | **0.57** | 0.0030% | 80 |
| system sleeve (13 strategies) | 1,825 | **0.83** | 0.0044% | 97 |
| **COMBINED 50/50** | 1,825 | **0.75** | 0.0037% | 177 |
| baseline, one pool, no sleeves | 1,825 | 0.81 | 0.0043% | 95 |
| **B5 BTC 200-bar MA to cash** | 1,825 | **1.88** | 0.2346% | — |

**0.75 against a baseline of 0.81.** The predeclared revert condition was
"below 0.82 → reverted, not re-tuned". **Reverted.**

Prediction 4 held exactly: *"the combination diversifies less than a naive
reading suggests."* A pure weighted average of 0.57 and 0.83 is 0.70; the
measured 0.75 is slightly above it, so there is a small real diversification
benefit — just nowhere near enough, because the two sleeves are strongly
positively correlated. That correlation was already measured: **100% of both
sleeves' active days fall inside 200DMA-long periods.**

## The allocation question is closed analytically, not by searching

The predeclaration forbade adjusting the split to find a number that passes. It
does not need adjusting, because the answer is bounded:

| split | Sharpe |
|---|---:|
| 100% trend | 0.57 |
| 50/50 | 0.75 |
| **100% system (best case)** | **0.83** |
| **needed to pass P7** | **1.88** |

Both sleeves sit below the benchmark and they are positively correlated, so no
blend of them can exceed the better one by much — and the better one is **1.05
short**. No split of these two sleeves passes P7. The option is ruled out
without a search.

## What was actually changed in the repository

**Nothing in production.** No strategy, limit, gate, stop or ladder moved. The
sleeve was a research configuration, so "reverted" means the 50/50 architecture
is not adopted — there is no code change to undo.

Kept: `run_segment` now accepts `strategies`, `equity` and `max_positions`. The
defaults are the whole library at full capital, so every existing caller behaves
identically; it is a capability addition that made the test possible.
`tools/validate_sleeves.py` is kept as the evidence.

**The entry block itself is still unfixed**, and it is still a real bug — a
same-family tie decided by position in a tuple literal. The sleeve demonstrated
what fixing it is worth to STRATEGY_014 (+$3,200 swing on that strategy) without
being the right way to fix it.

## Where five authorised changes have left this

| change | result | per-bar Sharpe |
|---|---|---:|
| score thresholds opened | 1 trade → 95, +8.7% | 0.86 |
| comparison made like-for-like | revealed a wider gap | 0.82 |
| trend stop relaxed | failed, reverted | 0.81 |
| profit ladder removed | failed, reverted (4 cells) | 0.81 |
| **sleeve for 014** | **014 fixed; blend worse** | **0.75** |
| B5 200-day MA, throughout | — | **1.88** |

The gap has never narrowed. Each change either did nothing, made it worse, or —
in this one case — genuinely fixed a component without moving the portfolio.

## The synthesis, stated plainly

The reason is now mechanical rather than mysterious. Both sleeves trade **the
same asset, in the same direction, during the same regime** as the benchmark —
100% overlap with 200DMA-long periods — at **1–5% notional** under a 0.5%
risk-per-trade budget, paying fees on every entry and exit. B5 trades those same
periods at **100% notional** and pays almost no fees, because it trades 35 times
in eight years.

**This system is a low-exposure, higher-cost sampler of the benchmark's own
signal.** That is why it tracks below it no matter which component is repaired:
the components were never the problem. A pipeline of nine strategies, a regime
engine, a scoring engine and a risk engine is reproducing a one-line rule at a
fiftieth of the size and a multiple of the cost.

**On the evidence, a 200-day moving average on BTC is the better use of
capital.** I said last turn I would stop proposing changes if this came back
like the previous four. It did, so I am stopping. The remaining honest options
are architectural, not parametric, and they belong to the user.

## Unchanged

`max_risk_per_trade` 0.5%, `max_exposure_per_trade` 5%, portfolio and
asset-class exposure, ES_95, the V4 reject-don't-tighten rule, every acceptance
gate P1–P12 and E2, and the reserved 365-bar holdout — still unspent, as it has
been throughout.
