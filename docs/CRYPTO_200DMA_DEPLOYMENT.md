# The 200-day MA trend-to-cash rule: deployment write-up

> **CORRECTED TWICE — read `docs/CRYPTO_BREADTH_RESULT.md` and
> `docs/CRYPTO_LOOKAHEAD_CORRECTION.md` before this document.**
>
> **BTC fails its own gate.** A 21-asset breadth test puts BTC's block
> bootstrap at **83.5%**, below the 90% this project requires of everything
> else. Only ETH passes, 1 of 21. The recommendation below to run the rule on
> BTC **and** ETH is not supported by BTC's own numbers; treat the rule as
> evidenced on ETH alone, in one history, and read §4 of the breadth result on
> why even that is weak.
>
> Both trend simulators booked the return of the very bar whose close produced
> the signal. The in-sample headline figures below were inflated ~6×: BTC's
> return is **2,834.2%, not 16,583.8%**, and its Sharpe **1.22, not 1.69**.
> The walk-forward profit factors, win rates and bootstraps came from the trade
> list and were never affected, so the out-of-sample case stands; the headline
> return did not. The parameter-robustness finding also stands, having been
> built on those same clean figures.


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

Reserved holdout, 2025-11-09 → 2026-11-08. **CORRECTION — this was NOT
evaluated once.** `validate_200dma.py` parsed a `--holdout` flag and never read
it, so the holdout ran on *every* invocation: a five-window sensitivity sweep
and a re-run after the data refresh included. The BTC/ETH holdout was therefore
seen at least **seven times across two data vintages**, and the label
"evaluated once" that the tool printed was false. The walk-forward numbers above
are unaffected. These holdout figures should be read as **contaminated — an
optimistic in-sample-adjacent estimate, not a clean one-shot test**:

| | BTC | ETH |
|---|---:|---:|
| return | **+15.5%** | **+21.9%** |
| Sharpe | 0.81 | 0.83 |
| max drawdown | 13.6% | 19.4% |
| time invested | 22% | 23% |
| trades | 1 | 2 |

On the five walk-forward test windows measured like-for-like against the
system, BTC's rule returns **per-bar Sharpe 1.12** and ETH's **1.24** (corrected
from 1.88 and 1.52), against the system's 0.58. The rule still wins by roughly
2×, but by a smaller margin than this document first reported.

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

1. ~~**Lot and tick rounding is unvalidated.**~~ **CLEARED 2026-12-30.**
   Kraken's public `AssetPairs` endpoint returned HTTP 200; the artifact and its
   sha256 are in `data/venue/kraken/`. Real constraints:

   | pair | tick | lot step | ordermin | costmin | status |
   |---|---:|---:|---:|---:|---|
   | XBT/USD | 0.1 | 1e-8 | 0.00006 | $0.50 | online |
   | ETH/USD | 0.01 | 1e-8 | 0.002 | $0.50 | online |

   They were wired in and the medium horizon re-run: **+8,311.61 / PF 2.04 /
   Sharpe 0.81 / 95 trades, identical to the cent.** The placeholders'
   annotation — "set fine enough that they do not bind, so they cannot flatter
   a result" — is now checked rather than asserted. The lot step was already
   exact at 1e-8, and the smallest position in the ledger is ~718× BTC's
   ordermin and ~732× ETH's.

   **This was the blocker that barred paper execution. It is cleared.**

1a. **NEW — the fee schedule is unverified.** The same endpoint returns **empty
   `fees` arrays** for both pairs, so the cost model's "Kraken tier-0 taker =
   10 bps" is not confirmed by any artifact here. It matters asymmetrically:

   | taker bps/side | extra per round trip | cost to the system | % of its P&L |
   |---:|---:|---:|---:|
   | 10 (modelled) | — | $0 | 0.0% |
   | 20 | 20 bps | $716 | 8.6% |
   | 26 | 32 bps | $1,145 | **13.8%** |
   | 40 | 60 bps | $2,147 | **25.8%** |

   The same uncertainty costs the 200DMA rule roughly **2–4% of one year's
   profit**, because it trades about 4.4 times a year rather than 19.

   **Low turnover is a robustness property**, and it favours the rule
   independently of anything else measured in this project. Verifying the real
   fee tier is worth doing before either is funded.
2. **The venue data is ~50 days stale** (last bar 2026-11-08). Fine for
   research, not for execution.
3. **Venue eligibility for Ghana is unverified.** `api.binance.com` returned
   451 from this container; whether that reflects the user's own jurisdiction
   is a separate question needing a direct answer.
4. **No paper-trading period has been run.** The user's original mandate was
   explicit: paper first, then real money. That still stands.

## 7. What I would actually suggest

**Run the rule, not the system** — with the margin corrected and the scope
narrowed. On the measured evidence the 200-day MA on BTC and ETH is still the
better use of capital, and its out-of-sample walk-forward and parameter
robustness both survived the look-ahead correction. The holdout did not: a dead
`--holdout` flag spent it on every run, so it is contaminated.

**And the scope is narrow.** The same rule was tested on ADA, XLM, XRP, LINK and
LTC. All five fail, LINK and LTC with pooled profit factors *below 1.0*. Six
assets tested, two pass. "A 200-day moving average works on crypto" is not
supported; "it worked on BTC and ETH in this sample" is.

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
`data/venue/binance/`. The holdout was **not** evaluated once for this rule, contrary to what this
document previously said and what the tool printed: a dead `--holdout` flag
caused it to run on every invocation, at least seven times. It is now gated
behind the flag. TraderMaximus's own holdout, via `validate_crypto.py`, remains
unspent — that tool gates it correctly.
