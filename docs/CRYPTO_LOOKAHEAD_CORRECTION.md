# Look-ahead in the trend benchmark: the headline figure was ~6× too high

**The most consequential error found in this project.** It inflated the
benchmark that every result here has been measured against, including the
"reference standard" the user declared binding.

## 1. The bug

Both `validate_crypto.ma_trend_to_cash` (the B5/B6 benchmark P7 judges against)
and `validate_200dma.simulate` (the rule's own simulator) contained:

```python
want = closes[i] > mean(closes[i-window:i])   # decide on bar i's close
if want != held:
    equity *= (1 - cost); held = want
if held:
    equity *= closes[i] / closes[i-1]          # <-- books bar i's own move
```

The equity curve compounds the return of **the very bar whose close produced
the signal**. That move had already happened when the decision was made. For a
trend rule the crossing bar is typically strongly positive, so the bias is
**systematic, not noise**.

**Proof, on a synthetic series** — flat at 100, one +100% bar, then flat at 200.
A rule deciding on that close can only buy *at* 200, so its return must be ~0:

| | result |
|---|---:|
| the old code | **+99.5%** |
| corrected | **−0.2%** |

## 2. How it was caught

Not by a number looking implausible. By an **internal contradiction**: LTC fold
`wf_4` reported a **0% win rate with a +79.4% return**. With no winning round
trip there is no source of gain, so the two outputs could not both be right.

The trade list was honest — it recorded `px[exit]/entry` with `entry = px[i]`,
correctly excluding the signal bar. The equity curve was not. That split is
exactly why the contradiction was visible at all.

This is the fifth defect of the same family here, after the dead risk limits,
the never-passed `StopSpec`, the ignored `target_ladder` and the dead
`--holdout` flag. Every one was found from an inconsistency rather than from
intuition about plausibility.

## 3. What changed, and what did not

**Affected — anything derived from the equity curve:**

| figure | before | after |
|---|---:|---:|
| BTC 200DMA in-sample return | **16,583.8%** | **2,834.2%** |
| BTC 200DMA in-sample Sharpe | 1.69 | **1.22** |
| ETH 200DMA in-sample return | 23,629.8% | **7,297.5%** |
| ETH 200DMA in-sample Sharpe | 1.48 | **1.23** |
| B5 per-bar Sharpe, test windows | 1.64 | **1.12** |
| B6 per-bar Sharpe, test windows | — | **1.24** |

**The user's declared reference standard was wrong.** The Phase 1 mandate fixed
"BTC 200-day MA to cash: 16,583.8% return, Sharpe 1.69" as the figure every
subsequent result must be compared against. The honest numbers are **2,834.2%
and Sharpe 1.22** — the return was inflated **5.9×**.

**Unaffected — anything derived from the trade list:**

| figure | value | status |
|---|---:|---|
| BTC pooled OOS PF | 2.26 | unchanged |
| BTC block bootstrap | 83.5% | unchanged |
| ETH pooled OOS PF | 7.55 | unchanged |
| ETH block bootstrap | 99.2% | unchanged |

So **the deployment case rests on numbers that were always honest.** The
walk-forward profit factors, win rates and bootstraps never contained the bias.
Only the headline return and Sharpe did.

**Also unaffected:**
- **The window-sensitivity robustness finding stands.** It was built on pooled
  PF and bootstrap, both clean. Every window from 100 to 300 still gives pooled
  OOS PF above 3 on both pairs.
- **The crash-window result stands**, and improves slightly under a stricter
  fill. Re-verified with next-open entry in separate code that earns only from
  `open[i+1]` forward: BTC buy-and-hold **−35.8%** against the rule's **−3.4%**,
  saving **+32.4%**; ETH −27.7% against 0.0%.

## 4. P7 after the correction

| | before | after |
|---|---:|---:|
| the system | 0.58 | 0.58 |
| best benchmark | 1.64 | **1.24** (B6 ETH) |
| **gap** | **−1.06** | **−0.66** |

**P7 still fails.** The benchmark is still roughly double the system, and the
*ranking* is unchanged — the trend rule beats the system, which beats nothing.
But the margin is substantially smaller than reported, and every statement in
this repository that quantified "how far behind" the system was overstated it.

Buy-and-hold also fell (BTC 0.91 → 0.68, ETH 0.86 → 0.75) because those figures
came from the same corrected run after the data refresh, not from this fix —
buy-and-hold never switches, so it never had the bug.

## 5. The liquid five

Requested as a non-narrative alternative to the ISO 20022 list. Selected on
liquidity and history rather than theme — and it did not help.

| pair | bars | pooled OOS PF | folds PF>1.3 | **bootstrap** | win rate |
|---|---:|---:|---:|---:|---:|
| LINKUSDT | 2,905 | **0.90** | 2/4 | **22.6%** | 13.3% |
| LTCUSDT | 3,304 | **0.52** | 1/5 | **2.1%** | 14.3% |
| SOLUSDT | 2,332 | — | — | — | short by 423 bars |
| BCHUSDT | 2,589 | — | — | — | short by 166 bars |
| DOTUSDT | 2,325 | — | — | — | short by 430 bars |

**LINK and LTC are worse than the ISO 20022 names, not better.** A pooled PF
below 1.0 means the rule *loses* money on them out of sample, and LTC's 2.1%
bootstrap means 98 of 100 resampled histories lose. SOL, BCH and DOT launched
too recently to test under the predeclared geometry, which was not shrunk to
admit them.

Selecting by liquidity instead of narrative produced a *worse* result than the
narrative list did. That is worth saying plainly: **the trend rule's edge does
not generalise across crypto.** It is specific to BTC and ETH in this sample,
which is a much narrower claim than "trend-following works on crypto".

## 6. Where this leaves the deployment case

Weaker in magnitude, unchanged in direction:

- The rule still beats the system (1.12–1.24 against 0.58) and still beats
  buy-and-hold (0.68–0.75).
- Its out-of-sample evidence — PF 2.26 and 7.55, bootstrap 83.5% and 99.2% —
  was never contaminated.
- Its headline return is **2,834%, not 16,584%**, over nine years.
- It works on **BTC and ETH and not on LINK, LTC, ADA, XLM or XRP** — six
  assets tested, two pass. That is a thin base, and anyone reading "a 200-day
  moving average works on crypto" should read "it worked on the two largest
  assets in this sample" instead.
