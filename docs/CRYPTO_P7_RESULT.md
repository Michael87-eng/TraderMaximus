# P7 result: the system does not beat a 200-day moving average

**EXECUTED.** Method predeclared at `3f797bd`, before the change and before any
run. Both sides now measured identically.

## The prediction was wrong

The predeclaration said the benchmark's Sharpe "should **fall** when restricted
to out-of-sample test windows". It **rose**, from 1.69 to **1.88**.

The reason is straightforward in hindsight: the five test windows cover
roughly 2021–2025, and 1.69 came from the whole research span including 2018.
The out-of-sample windows were *kinder* to trend-following than the full
history was, not harsher. Recording this because a prediction that fails is
worth more than one that is quietly dropped.

## The comparison, corrected

Medium and long horizons, daily bars, same five test windows, per-bar Sharpe on
the equity curve annualised at 365, train bars forming the MA and never scored
for either side:

| series | bars | **Sharpe** | mean return / bar |
|---|---:|---:|---:|
| **THE SYSTEM** | 1,825 | **0.86** | **0.0045%** |
| B1 cash | 0 | 0.00 | 0.0000% |
| B2 buy-and-hold BTC | 1,820 | 0.91 | 0.1480% |
| B3 buy-and-hold ETH | 1,820 | 0.86 | 0.1884% |
| B4 50/50 monthly rebalance | 1,820 | 0.94 | 0.1690% |
| **B5 BTC 200-bar MA to cash** | 1,825 | **1.88** | 0.2346% |
| B6 ETH 200-bar MA to cash | 1,825 | 1.52 | 0.2599% |

**P7: FAIL — 0.86 against 1.88.**

| | system | best benchmark | gap |
|---|---:|---:|---|
| before the correction | 1.11 | 1.69 | −0.58 |
| **after the correction** | **0.86** | **1.88** | **−1.02** |

The correction nearly doubled the gap. It did not rescue the result; it made
the failure clearer.

## Three things this makes unambiguous

**1. It is not a position-sizing artifact.** Sharpe is invariant to a constant
multiple — levering the system up 50× leaves it at 0.86 and merely adds a
catastrophic drawdown. The gap is a property of the return stream, not of the
risk budget. Pinned by `test_sharpe_is_scale_free`.

**2. The system is no better risk-adjusted than simply holding.** At 0.86 it
sits level with buy-and-hold ETH (0.86) and below buy-and-hold BTC (0.91). Nine
strategies, a regime engine, a scoring engine and a risk engine produce the
risk-adjusted return of buying a coin and doing nothing.

**3. The system barely participates.** Mean return per bar is **0.0045%**
against B5's **0.2346%** — a factor of **52**. The +8.7% over five years is
real and it is small because the capital is almost always idle. That is why the
drawdown is 2.7%: there is very little at risk, very little of the time.

## The short horizon's comparison is against an artifact

Short-horizon B5/B6 report Sharpe 4.83 and 5.42, from the hourly compounding
artifact already documented in `docs/CRYPTO_DECISION.md` — 1,279 round trips
and a 1.22e+09× "return". Comparing anything against that is meaningless, so
the short-horizon P7 figure (0.61 vs 5.42) should be read as "not a valid
comparison" rather than as a loss by that margin.

The short horizon fails on its own numbers regardless: bootstrap 59.7%, largest
trade 46% of all profit, largest year 93%, 98 trades against a required 200.

## Where this leaves the gate scorecard

| horizon | gates passed | P7 | verdict |
|---|---:|---|---|
| Short (1h) | 3/11 | invalid comparison | INSUFFICIENT EVIDENCE |
| Medium (1d) | 9/11 | **FAIL 0.86 vs 1.88** | FAIL |
| Long (1d) | 10/11 | **FAIL 0.86 vs 1.88** | FAIL |

P7 is now the correct question asked correctly, and the answer is no.

## What this does and does not say

**It does not say the system is broken.** 95 trades, PF 2.13, 99.2% bootstrap,
2.7% drawdown, six calendar years, positive out-of-sample. That is a working
system with a small, real, positive expectancy.

**It says the system is not worth running instead of a moving average**, which
is the only comparison that decides where capital goes. On the evidence, a
person with $100,000 and this choice should put it in B5.

**The remaining honest question is not "can the score be tuned" but "why is the
system idle 95% of the time".** Its problem is not the quality of the trades it
takes — PF 2.13 is good. It is that it takes almost none. The binding
constraint has moved again: from the regime matrix, to the score thresholds,
and now to whatever keeps exposure at 0.0045% per bar.
