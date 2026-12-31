# Breadth test: 1 of 21 assets passes, and BTC is not one of them

**EXECUTED.** Asset list and criterion predeclared at `547e69d`, before any
result. Nothing was dropped afterwards.

## The result

Criterion, unchanged from every other result here: **pooled OOS profit factor >
1.25 AND block bootstrap ≥ 90%.**

| asset | pooled PF | **bootstrap** | win% | trades | PF>1.3 | pass |
|---|---:|---:|---:|---:|---:|:--|
| **ETH** | 7.55 | **99.2%** | 44.4% | 18 | 3/5 | **PASS** |
| BTC | 2.26 | **83.5%** | 23.3% | 30 | 2/5 | fail |
| VET | 3.47 | 62.4% | 16.0% | 25 | 3/5 | fail |
| ADA | 4.01 | 61.0% | 16.7% | 24 | 3/5 | fail |
| XLM | 2.70 | 59.5% | 17.2% | 29 | 2/5 | fail |
| TRX | 2.84 | 55.7% | 30.8% | 26 | 4/5 | fail |
| ETC | 5.26 | 51.2% | 21.7% | 23 | 3/5 | fail |
| NEO | 2.27 | 48.0% | 20.8% | 24 | 3/5 | fail |
| XRP | 1.84 | 46.4% | 13.0% | 46 | 1/5 | fail |
| LINK | 0.90 | 22.6% | 13.3% | 30 | 2/4 | fail |
| IOTA | 1.06 | 18.7% | 10.6% | 47 | 2/5 | fail |
| QTUM | 1.35 | 17.5% | 14.7% | 34 | 1/5 | fail |
| ICX | 0.75 | 11.5% | 10.8% | 37 | 1/5 | fail |
| ZEC | 7.48 | 5.8% | 10.3% | 29 | 2/4 | fail |
| ZRX | 0.47 | 4.6% | 8.8% | 34 | 1/4 | fail |
| DASH | 1.21 | 4.5% | 16.7% | 24 | 2/4 | fail |
| LTC | 0.52 | 2.1% | 14.3% | 35 | 1/5 | fail |
| BAT | 0.35 | 0.2% | 14.3% | 28 | 1/4 | fail |
| ZIL | 0.28 | 0.2% | 16.0% | 25 | 0/4 | fail |
| ONT | 0.24 | 0.1% | 10.0% | 30 | 0/5 | fail |
| ATOM | 0.14 | 0.0% | 6.2% | 32 | 0/4 | fail |

**PASS RATE: 1 / 21 = 5%.**

## Three things this settles

**1. BTC fails.** At 83.5% it misses the gate this project has applied to
everything else. `docs/CRYPTO_200DMA_DEPLOYMENT.md` recommends running the rule
on BTC and ETH; **on BTC that recommendation does not clear its own bar**, and
the document is corrected accordingly.

**2. The rule does not generalise.** The predeclaration said a rate near 7%
"would mean the rule does not generalise and BTC/ETH are special". The measured
rate is **5%**, below even the low end of my predicted 10–25%. Median bootstrap
across 21 assets is **18.7%**. The rule **loses money outright on 8 of 21**
(pooled PF below 1.0), including LTC, LINK, BAT, ZIL, ONT and ATOM — ATOM at
PF 0.14.

**3. A high profit factor is not an edge.** Four assets show strong PF with a
collapsing bootstrap:

| asset | pooled PF | bootstrap |
|---|---:|---:|
| ZEC | **7.48** | **5.8%** |
| ETC | 5.26 | 51.2% |
| ADA | 4.01 | 61.0% |
| VET | 3.47 | 62.4% |

ZEC is the clearest case: a profit factor of 7.48 with 94 of 100 resampled
histories losing money. The profit comes from one or two outsized winners, and
reordering the trades destroys it. **That is concentration, not edge** — and it
is precisely the failure this project retired a 1.75 profit factor for at the
very beginning.

## What ETH passing is worth

**Not much on its own, and this is the part most likely to be misread.**

Twenty-one assets were tested. Crypto correlations are high — in the 51-bar
crash window measured earlier, everything fell together — so these are nowhere
near 21 independent trials, but they are also not one. Finding a single asset
above a 90% threshold in a sweep of 21 correlated candidates is close to what
noise alone delivers.

ETH's 99.2% is genuinely the strongest number in the set, and it was not
cherry-picked: ETH was in the sample from the start, long before this sweep.
But "1 of 21 passed, and it is the one we already liked" is a weak foundation,
and it should be weighed as such rather than as confirmation.

## The honest summary of the whole programme

| claim | status |
|---|---|
| The nine-strategy system beats a moving average | **false** — tested five ways |
| A 200-day MA works on crypto | **false** — 1 of 21 assets |
| A 200-day MA works on BTC | **fails its own gate** at 83.5% |
| A 200-day MA works on ETH | **passes**, 1 of 21, in one history |
| The benchmark's headline return | **was 6× inflated** by look-ahead |
| The rule exits before a crash | **true**, verified: −3.4% vs −35.8% |

The last row is the one durable finding. Across every test in this project the
trend rule's demonstrated value is **not** that it compounds spectacularly —
that figure was an artifact — but that **it goes to cash before a major
drawdown.** It did so in the live 51-bar window, saving 32.4 points on BTC, and
it is in cash on both pairs today.

That is a risk-management property, not a return-generating one. It is worth
having. It is not worth the return figures this project was chasing when it
started.

## What I would not do next

Search for the assets or the window where it does work. With 21 assets and a
free parameter, something will always clear a bar, and that finding would be
the sweep's own artifact rather than a discovery. The 5% pass rate **is** the
result.
