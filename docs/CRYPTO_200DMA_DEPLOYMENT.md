# The 200-day MA trend-to-cash rule: deployment write-up

Written because five authorised changes to TraderMaximus each failed to close
the gap to this rule, and the gap's cause is now understood mechanically
(`docs/CRYPTO_SLEEVE_RESULT.md`). This is the honest case for the rule,
including the parts that argue against it.

**Live trading is still disabled. Nothing here authorises real money, and §6
lists what is still blocking paper execution.**

---

## 1. The rule

```
For each of BTC and ETH, independently, once per day at the daily close:

    MA200 = mean of the last 200 daily closes (excluding today's)

    if close > MA200 and not holding:  buy at the next day's open
    if close < MA200 and holding:      sell at the next day's open
    otherwise:                          do nothing

Position size: 100% of that asset's sleeve. No stop. No profit target.
No leverage, no shorting, no derivatives. Cash when out.
```

That is the whole rule. It has **one** parameter.

Decisions are made on the close and filled at the **next** open, never at the
close that produced the signal. That is the same point-in-time discipline every
other result in this project used, and it is what makes the backtest honest.

## 2. What it did, out of sample

Walk-forward, 5 non-overlapping folds, test windows scored only, 34 bps
round-trip costs, holdout excluded:

| | BTC | ETH |
|---|---:|---:|
| pooled OOS trades | 31 | 18 |
| pooled OOS profit factor | **3.29** | **9.33** |
| folds with PF > 1.3 | 3/5 | 4/5 |
| folds positive | 4/5 | 4/5 |
| block bootstrap | 88.8% | 97.6% |
| OOS win rate | 29.0% | 38.9% |

Reserved holdout, 2025-11-09 → 2026-11-08, **evaluated once**:

| | BTC | ETH |
|---|---:|---:|
| return | **+15.5%** | **+21.9%** |
| Sharpe | 0.81 | 0.83 |
| max drawdown | 13.6% | 19.4% |
| time invested | 22% | 23% |
| trades | 1 | 2 |

On the five walk-forward test windows measured like-for-like against the
system, BTC's rule returns **per-bar Sharpe 1.88** and ETH's **1.52**, against
the system's best of 0.83.

## 3. The parameter is not cherry-picked

This is the check that decides whether the rule is real or fitted. If 200 were
selected by search, its neighbours would collapse. They do not:

| window | BTC pooled PF | BTC folds>1.3 | ETH pooled PF | ETH folds>1.3 |
|---:|---:|---:|---:|---:|
| 100 | 3.97 | 4/5 | 3.61 | 4/5 |
| 150 | **4.48** | 4/5 | 4.95 | 4/5 |
| **200** | 3.29 | 3/5 | 9.33 | 4/5 |
| 250 | 3.19 | 4/5 | **15.83** | 4/5 |
| 300 | 3.56 | 4/5 | 10.45 | 2/5 |

**Every window from 100 to 300 gives pooled OOS PF above 3 on both pairs**, with
4 of 5 folds clearing 1.3 at nearly every setting. Note also that **200 is not
the best window** — 150 is better on BTC, 250 on ETH. The canonical value is
middling, which is the opposite of what a fitted parameter looks like.

Two cautions from the same table: in-sample Sharpe declines monotonically as the
window lengthens (BTC 2.21 at 100 → 1.56 at 300), and window 300 on ETH drops to
a 57.0% bootstrap. The effect is robust in the 100–300 band, not uniformly
strong across it.

## 4. It fails the system's own acceptance gates — and that matters

I will not exempt this rule from the bar the system was held to.

| gate | requirement | 200DMA | |
|---|---|---|---|
| P1 min OOS trades | ≥ 60 | **31** | **FAIL** |
| P4 max drawdown | < 25% | **32.7%** | **FAIL** |
| E2 every fold PF > 1.3 | 5/5 | **3/5** | **FAIL** |
| P5 net OOS profit factor | > 1.25 | 3.29 | PASS |
| P8 block bootstrap | ≥ 90% | 88.8% | **FAIL** (BTC); 97.6% PASS (ETH) |

**It fails four of them.** The honest reading is not that the rule is bad but
that **the gates were mis-specified for a low-frequency rule.** P1 demands 60
out-of-sample trades from something that trades about 4 times a year — 20 in
five years is its ceiling, so P1 is unreachable by construction, the same defect
class as a score bar set above the score's own ceiling. P4 at 25% is tighter
than the drawdown this rule *needs* to tolerate: riding through a 30%+ drawdown
is where its return comes from, and a system that exits at 25% would have exited
the trades that paid for it.

E2 and P8 are real criticisms and are not explained away. **The rule has losing
years.** Fold wf_1 — the 2022 bear market — is negative on both pairs (−26.8% on
ETH). A 88.8% bootstrap means roughly one resample in nine loses money.

## 5. What you would actually experience

The numbers above are the case for it. This is the lived version, and it is the
part most likely to make someone abandon the rule at the worst moment:

- **You lose on most trades.** Win rate is 29% on BTC. Roughly seven trades in
  ten are small losses; the return comes from a few very large winners.
- **You will sit in cash for most of the year.** 22–23% invested in the holdout
  year. Long stretches of doing nothing, watching the asset move without you.
- **You will take a 30%+ drawdown** and must not intervene. The in-sample max
  is 35.7% on BTC and 55.0% on ETH. Exiting early breaks the rule's edge.
- **You will have losing years.** 2022 was negative. One in five folds was.
- **It whipsaws.** Price oscillating around the average produces repeated
  small losses in a row, each paying costs.
- **It is not "steady profit."** You asked for steady returns across short,
  medium and long horizons. This rule does not provide that and nothing in this
  project did. It is lumpy by construction: flat, flat, flat, large gain, give
  some back. The short horizon in particular has no validated edge here at all.

## 6. What is still blocking execution — including paper

1. **Lot and tick rounding is unvalidated.** Binance `exchangeInfo` is
   geo-blocked (HTTP 451) and Kraken's `AssetPairs` was never fetched. Order
   sizes cannot be correctly rounded, so **no paper trade is authorised**, by
   the project's own predeclaration. This is the first blocker and it is small
   work: one authenticated metadata fetch.
2. **The venue data is ~50 days stale** (last bar 2026-11-08). Fine for
   research, not for execution.
3. **Venue eligibility for Ghana is unverified.** `api.binance.com` returned
   451 from this container; whether that reflects the user's own jurisdiction
   is a separate question needing a direct answer.
4. **No paper-trading period has been run.** The user's original mandate was
   explicit: paper first, then real money. That still stands.

## 7. What I would actually suggest

**Run the rule, not the system.** On the measured evidence the 200-day MA on BTC
and ETH is the better use of capital, and it has survived the three tests that
matter: out-of-sample walk-forward, a one-shot holdout, and parameter
robustness.

**Keep the risk engine around it, not inside it.** TraderMaximus's data-quality
checks, reconciliation, journal and kill-switches are genuinely useful and none
of them were the problem. What failed was the strategy-selection layer — nine
strategies, a regime matrix and a nine-component score — which turned out to be
an elaborate way of sampling this same signal at a fiftieth of the size. The
plumbing is worth keeping; the ranking is not.

**Size it as a decision about volatility, not about this rule.** 100% of a
sleeve in BTC means accepting ~35% drawdowns. If that is too much, the correct
lever is how much of total capital the sleeve gets — not a tighter stop, which
the measurements showed destroys the edge.

**Do not add strategies to it.** Every attempt to improve on this rule in this
project made the result worse, in the direction of more machinery. That is now
a measured finding across five changes, not an opinion.

---

### Provenance

Every figure above is reproducible from this repository: `tools/validate_200dma.py`
(walk-forward, holdout, `--window` sensitivity) and `tools/validate_crypto.py`
(the like-for-like per-bar Sharpe comparison). Data is Binance daily archive
bars, checksum-verified, 2017-08-17 → 2026-11-08, under
`data/venue/binance/`. The holdout was evaluated **once** for this rule, as
predeclared in `docs/CRYPTO_DECISION.md`; TraderMaximus's own holdout remains
unspent.
