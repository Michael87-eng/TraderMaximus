# Sleeve architecture for STRATEGY_014 — predeclared

**Authorised by the user.** Committed before the code and before any run.

## What a sleeve means here

Two **independent** backtests over the same bars, each with its own capital and
its own position slots, their equity curves summed:

| sleeve | strategies | capital | slots |
|---|---|---:|---:|
| **trend** | STRATEGY_014 only | 50% | 2 (one per pair) |
| **system** | every other crypto-eligible strategy | 50% | 3 (unchanged) |

They never compete. That is the entire point: `docs/CRYPTO_ENTRY_BLOCK.md`
established that 014 qualified on 807 bars, won 2, and lost all 805 others to
STRATEGY_012 on an exact score tie broken by position in a tuple literal.
Separating the sleeves removes the contest rather than rigging it.

**50/50 is the neutral prior.** No information is claimed about which sleeve is
better. Any other split would encode a preference read off the data this test is
meant to produce. The trend sleeve gets 2 slots because it is a
position-per-asset rule on two pairs, which is what the benchmark does.

## What this fixes, and what it does NOT

**Fixes: access.** 014 should now see its ~807 qualifying bars instead of 2.

**Does not fix: holding.** 014 still has crypto's 5% stop and a median ATR of
4.9%, so it will still be stopped out in a handful of days. The sleeve addresses
*whether it trades*, not *how long it holds*. Those are two separate blocks and
this clears only one.

That matters for reading the result. The 200DMA stop was tested and reverted in
`docs/CRYPTO_TREND_STOP_RESULT.md` — but it was tested on a strategy that took
2 to 4 trades, which could not support a conclusion about holding behaviour. If
the sleeve restores access and 014 still loses, the next question is whether the
stop test deserves re-running *with* access. That would be a new authorisation,
not something to slip in here.

## Predictions, recorded in advance

1. **014's trade count rises sharply** — from 2 toward the tens, bounded by its
   807 qualifying bars and a holding period of a few days.
2. **014 probably still loses**, because the 5% stop still truncates it. Being
   wrong here would be the good outcome.
3. **The system sleeve earns roughly half its current P&L** (~+4,150 of
   +8,311.61) at **unchanged Sharpe**, since Sharpe is scale-free.
4. **The combination diversifies less than a naive reading suggests.** Sharpe of
   a 50/50 blend is not the average of two Sharpes — it depends on correlation,
   and that correlation is already measured: 100% of STRATEGY_012's active days
   and 100% of 014's fall inside 200DMA-long periods
   (`docs/CRYPTO_EXPOSURE_DIAGNOSIS.md` §6). Two positively correlated sleeves
   blend to roughly their weighted Sharpe, not better.
5. **P7 probably still fails.** Halving the system sleeve changes none of its
   risk-adjusted return, and 014's own Sharpe is the only unknown.

## Revert condition

Absolute P&L is not comparable across this change, because each sleeve runs on
half the capital. **Sharpe is**, being scale-free, and it is what P7 tests.

**If the combined per-bar Sharpe is below 0.82, the sleeve is reverted** and
recorded as a failed hypothesis, not re-tuned — no adjusting the split to find a
number that passes.

## Unchanged

`max_risk_per_trade` 0.5%, `max_exposure_per_trade` 5%, portfolio and
asset-class exposure, ES_95, the V4 reject-don't-tighten rule, every acceptance
gate P1–P12 and E2, every strategy's stop and ladder, and the reserved 365-bar
holdout. No strategy's parameters change; only which pool of capital it draws
from.
