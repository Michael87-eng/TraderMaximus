# TraderMaximus: final summary

**Status: not deployed, and not recommended for deployment.** Live trading was
disabled throughout and never enabled. No order was ever placed, on any venue,
with real or paper money.

This is the honest account of what was asked, what was built, what was measured,
and what survived measurement.

---

## 1. What was asked

A risk-first crypto trading system, under a mandate the user set out plainly:

> *Profit is secondary to survival. Survival is secondary to system integrity.
> No parameter, strategy, or AI judgment may override a hard risk control.*

And a goal:

> *I expect a steady profit from it, in the short, medium and long term periods.*

**The goal was not achieved, and the evidence says it was not achievable with
this approach.** The mandate, on the other hand, held: no hard risk control was
ever relaxed to make a number look better, and the two that were tested under
explicit authorisation were reverted when they failed.

## 2. What was built

| | |
|---|---:|
| library modules | 57 |
| lines of library code | 15,534 |
| research tools | 18 |
| tests, all passing | **318** |
| commits | 41 |
| strategies (6 crypto-eligible) | 14 |
| venue data files, checksum-verified | 38 |

A complete deterministic pipeline: market data → quality gates → features →
regime classification → strategy selection → nine-component scoring → risk
authorisation → position sizing → execution → reconciliation → journal. Plus
walk-forward validation with purge and embargo, block-bootstrap significance
testing, and a reserved holdout.

**The engineering is sound. The strategy layer is not.**

## 3. The verdict on the system

Final gate scorecard, medium horizon, corrected data, walk-forward only:

| gate | result | |
|---|---|:--|
| P1 min OOS trades | 109 vs ≥60 | PASS |
| P2 min calendar years | 5 vs ≥4 | PASS |
| P3 min distinct regimes | 2 vs ≥3 | **FAIL** |
| P4 max drawdown | 2.2% vs <25% | PASS |
| P5 net OOS profit factor | 1.63 vs >1.25 | PASS |
| P6 net OOS Sharpe | 0.73 vs >0.6 | PASS |
| **P7 beats best benchmark** | **0.58 vs 1.24** | **FAIL** |
| P8 block bootstrap | 95.0% vs ≥90% | PASS |
| P9 no year > 50% of P&L | 33% | PASS |
| P10 no trade > 25% of P&L | 26% | **FAIL** |
| E2 every fold PF > 1.3 | 4/5 | **FAIL** |

**7 of 11 pass. It fails the one that decides where capital goes.**

### Why it fails, mechanically

The system trades **the same asset, in the same direction, during the same
regime** as a 200-day moving average — 100% of its active days fall inside
200DMA-long periods — at **1–5% notional** under a 0.5% risk-per-trade budget,
paying fees on every entry and exit.

**It is a low-exposure, higher-cost sampler of the benchmark's own signal.**
Capital deployed on an average bar: **0.84% against the benchmark's 57%**, a
68× gap, of which position sizing is 21.7× and time-in-market 3.1×.

Five authorised changes were measured. **The gap never narrowed:**

| change | per-bar Sharpe |
|---|---:|
| score thresholds opened (1 trade → 95) | 0.86 |
| comparison made like-for-like | 0.82 |
| trend stop relaxed → reverted | 0.81 |
| profit ladder removed → reverted (4 cells) | 0.81 |
| sleeve for STRATEGY_014 → reverted | 0.75 |
| **the benchmark, throughout** | **1.24** |

## 4. The verdict on the alternative

A 200-day moving average, long above / cash below, was the benchmark. It beat
the system on every measurement. So it was tested as a candidate in its own
right — and held to the same bar:

**1 of 21 assets passes.** Only ETH. **BTC fails at 83.5% bootstrap.** The rule
loses money outright on 8 of 21. Median bootstrap across the set: 18.7%.

So the honest conclusion is not "run the moving average instead". It is that
**neither candidate clears the bar this project set**, and the bar was not
unreasonable — it was a profit factor above 1.25 and a bootstrap above 90%.

## 5. Six bugs, and the pattern they share

Every headline number this project produced that turned out to be wrong was
caught the same way: **an internal inconsistency, never a number looking
implausible.**

| # | defect | how it was caught |
|---|---|---|
| 1 | Dead risk limits — `max_exposure_total`, `max_leverage` defined, never read | FOREX's 30% cap silently overridden |
| 2 | `StopSpec` never passed to the stop engine — every declared stop ignored | STRATEGY_014 stopped out in 4 days |
| 3 | `target_ladder` never read — engine selected by `strategy_type` | 014 ran a ladder its spec didn't name |
| 4 | `--holdout` flag parsed, never read — holdout spent on **every** run | the label said "evaluated once" |
| 5 | Exit commission never charged — all 5 exit paths omitted it | 14 trades with entry == exit showed P&L of **exactly 0.00** |
| 6 | **Look-ahead in both trend simulators** — booked the signal bar's own return | LTC fold showed **0% win rate with +79.4% return** |

Bug 6 was the worst: it inflated the benchmark's headline return **5.9×**, from
16,583.8% to **2,834.2%**, and Sharpe from 1.69 to **1.22**. That figure had
been declared the binding reference standard for the whole project.

Also found and corrected: a Journal falsiness bug, a degenerate concentration
metric, regime slope miscalibration, a short-equity double-count, a
strategy/risk threshold disagreement that rejected every passed signal one layer
later, an aggregate Sharpe of 0.00 that P6 and P7 were testing, and a
crypto scoring hole that capped every score at 97.22/100.

**The lesson generalises beyond this project:** a declared-but-unread
configuration field raises no error. Five of these six bugs were silent by
construction. The only defence that worked was cross-checking outputs that
should agree against each other.

## 6. What actually survives

**One finding, and it is real:**

> **A 200-day moving average goes to cash before a major drawdown.**

Verified live, not resampled. In the 51 bars fetched on 2026-12-30 — never seen
by any configuration here — BTC fell **−35.8%** with a **−46.0%** peak-to-trough.
The rule lost **−3.4%**. ETH fell −27.7%; the rule returned **0.0%**, never long.

**It is in cash on both pairs today** (BTC 48,075 against an MA200 of 68,307).

That is a **risk-management property, not a return-generating one.** It is worth
having. It is not the "steady profit in short, medium and long term" the project
was asked for, and nothing in nine years of data delivered that.

## 7. What I would tell you plainly

**Do not fund the system.** It fails the comparison that matters, for reasons
now understood mechanically rather than suspected.

**Do not fund the moving average on BTC either.** It fails its own gate at 83.5%.

**Be suspicious of ETH's pass.** One of 21 correlated assets clearing a 90%
threshold is roughly what noise delivers. It is the strongest number in the set
and it was not cherry-picked — and it is still one asset, in one history,
containing two bull markets that may not repeat.

**The useful residue is the risk machinery, not the alpha.** The data-quality
gates, the checksum verification, the reconciliation, the journal, the
walk-forward harness and the predeclaration discipline all did their jobs — they
are what caught six bugs that would otherwise have been deployed. If any of this
is reused, reuse that.

**And if you take one habit from this:** every time a number here looked good, it
was wrong, and the way it was caught was by checking it against another number
that should have agreed with it. Not by judgment about plausibility. Build the
second number.

## 8. Still blocking execution, if it is ever resumed

1. ~~Lot and tick rounding~~ — cleared, real Kraken constraints fetched.
2. ~~Stale venue data~~ — cleared, all pairs at 2026-12-29.
3. **Fee tier unverified** — Kraken's public endpoint returns empty `fees`
   arrays; the real tier depends on 30-day volume. At 26 bps the system loses
   13.8% of its profit; at 40 bps, 25.8%.
4. **Venue eligibility for Ghana unverified** — `api.binance.com` returned
   HTTP 451 from this container.
5. **No paper-trading period has been run.**
6. **The system's reserved holdout is unspent** — 365 bars, never evaluated,
   still available for a configuration that earns it. The 200DMA rule's holdout
   is contaminated (bug 4) and should not be trusted.

---

### Reproducing any figure here

Every number is reproducible from this repository at commit `16388df`.
`tools/validate_crypto.py` (system, gates, like-for-like benchmarks),
`tools/validate_200dma.py` (the rule, `--pairs`, `--window`),
`tools/validate_sleeves.py`, `tools/entry_funnel_014.py`,
`tools/score_filter_test.py`, `tools/refresh_venue_data.py`,
`tools/fetch_pairs.py`, `tools/verify_data.py`. Data is the Binance public
archive and Kraken public endpoints, every file checksum-verified, recorded in
`data/venue/MANIFEST.json`.
