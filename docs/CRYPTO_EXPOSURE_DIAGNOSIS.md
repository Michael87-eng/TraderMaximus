# Why exposure is 0.0043% per bar

**EXECUTED.** Measured from `validation/trades_medium.json`, the trade ledger
the walk-forward now dumps. Two findings: the exposure answer, and a cost bug
found on the way to it.

## 1. The decomposition

Mean return per bar is the product of three things. Measured:

| factor | system | B5 200DMA | ratio |
|---|---:|---:|---:|
| time in market | **18.3%** (334 of 1,825 bars) | 57% | 3.1× |
| notional per position | **4.61%** of equity | 100% | **21.7×** |
| **capital deployed, average bar** | **0.84%** | **57%** | **68×** |

68× of capital deployment against a 52× gap in realised mean return — the two
agree within the slack you would expect from the system being in the market at
better-than-random moments.

**Position size is the dominant term, not trade frequency.** Sizing accounts
for 21.7× of the 68×; time in market for 3.1×. Any fix aimed only at trade
count — more pairs, more strategies, a looser gate — addresses the small
factor and leaves the large one untouched. Eight times more trades would close
roughly an eighth of the gap.

**Why 4.61%.** `AssetLimits.max_exposure_per_trade = 0.05` for crypto. The
risk-per-trade arithmetic (0.5% risk ÷ 5% stop) would allow 10%; the 5%
exposure cap binds first. Both are hard risk controls.

## 2. The thing underneath: the stop cap forbids trend-following

Per strategy, over the same 95 trades:

| strategy | n | median hold | P&L | exits |
|---|---:|---:|---:|---|
| STRATEGY_012 trend | **83** | **1 day** | +5,976 | 61 stop, 22 invalidation |
| STRATEGY_013 Donchian | 10 | 12 days | +3,021 | 10 stop |
| **STRATEGY_014 trend-to-cash** | **2** | 4 days | **−250** | 2 stop |

STRATEGY_014 is the 200-day-MA rule — the one strategy in this project with a
demonstrated out-of-sample edge (standalone: pooled OOS PF 3.29 on BTC and 9.33
on ETH over 31 trades, bootstrap 88.8% and 97.6%). It is also the rule the
winning benchmark implements.

Inside the system it took **2 trades in five years and lost money.**

Its spec declares `atr_multiplier=99.0, max_stop_pct=0.99` — deliberately *no
stop*, because a trend-to-cash rule exits on the moving-average cross, not on a
stop. That is precisely how B5 earns Sharfe 1.88: it rides through 20–35%
drawdowns without being shaken out.

`AssetLimits.max_stop_pct = 0.05` **clamps that to 5%.** Crypto's median
ATR(14) is **4.9% of price**. So the stop sits inside one average day's range,
and a rule designed to hold for months is stopped out in four days.

**The system cannot beat the benchmark because its risk limits forbid it from
implementing the strategy the benchmark is.** That is not a bug and not a
tuning problem. It is a conflict between two things the project was told to do
at once: never relax a hard risk control, and beat a 200-day moving average.

Note what the system's profit actually comes from: **87% of trades are
STRATEGY_012** on a one-day hold — the strategy whose score carries no
predictive information (within-strategy Spearman −0.022). The strategy with the
real edge is absent.

## 3. A cost bug, found on the way

`TradeRecord.costs` was **0.0 on all 95 trades**, and the 14 trades whose exit
price equalled their entry price reported P&L of **exactly 0.00**. A real round
trip at an unchanged price pays two fees.

**Root cause.** `open_position` is called with
`commission=sum(f.commission for f in ack.fills)`. But exits in
`_manage_positions` do not go through the broker — they close at a computed
price — and **all five exit paths** (`stop_loss`, `target`,
`invalidated:*`, `time_stop`, and the `backtest_end` sweep) called
`close_position`/`reduce_position` with **no commission argument**, taking
`PositionBook`'s `0.0` default. Entry fees were charged to cash; exit fees were
never charged at all.

Fixed with a single `exit_commission()` helper so no path can omit it again,
plus a wiring test that fails if any exit call drops the argument, and a unit
test asserting that a flat round trip loses money.

**Effect of charging it:**

| | before | after |
|---|---:|---:|
| net P&L | +8,746.78 | **+8,324.20** |
| net profit factor | 2.13 | **2.04** |
| per-bar Sharpe | 0.86 | **0.82** |
| block bootstrap | 99.2% | **98.8%** |

8.2% of the reported profit was uncharged fees. It does not change any verdict
— P7 still fails at 0.82 against 1.88 — but every figure above is now the one
that was always claimed.

## 4. What this rules out

**Leverage.** Sharpe is scale-free: 52× leverage leaves 0.82 and turns a 2.7%
drawdown into roughly 140%. Already pinned by a test.

**More trades.** Addresses the 3.1× factor, not the 21.7× one.

**Raising the gate thresholds back.** They were the previous binding
constraint; removing them moved the constraint here, which is what a binding
constraint does when you release it.

**Tuning the score.** 87% of trades come from a strategy whose score is
uninformative. There is nothing to tune toward.

## 5. What is actually left

Three options, and two of them need a decision that is not mine:

1. **Relax `max_stop_pct` for trend strategies.** This is a hard risk control
   and the standing instruction is not to relax one. It is also the only change
   that would let STRATEGY_014 behave as designed. **The user's call, not the
   engine's.**
2. **Run the 200DMA as the system.** It already clears every bar the system was
   being held to, on the same windows, out of sample. The honest version of
   "best crypto trading system" may be a moving average and a risk engine that
   stays out of its way.
3. **Keep the system as a small-exposure overlay** beside a trend core.
   **Measured, and refused — see section 6.**

## 6. The overlay premise, measured

An overlay beside a trend core is only worth building if the system's edge is
*uncorrelated* with the core's. That was asserted. It is false.

Of the 334 days the system held a position, the BTC 200-day MA was **also long
on 316 of them — 94.6%**. The 200DMA is long on 52.9% of all days, so the
system's activity is concentrated **1.79×** into exactly the periods the
benchmark is already invested.

| strategy | active days | 200DMA also long |
|---|---:|---:|
| STRATEGY_012 (87% of all trades) | 246 | **100.0%** |
| STRATEGY_013 | 117 | 84.6% |
| STRATEGY_014 | 11 | **100.0%** |

STRATEGY_012 **never once** traded on a day the 200DMA was flat. STRATEGY_014
cannot, by construction — its entry condition *is* `close_above_ma200`.

So the system is not an independent source of return sitting beside a trend
core. It is a **strict subset of that core's long periods, held at about a
twenty-second of the size.** An "idle-cash sweep" that moves capital out of a
200DMA long position and into a system trade would be selling a full-size long
to buy a smaller long, in the same asset, in the same direction, in the same
regime. That is not diversification. It is de-leveraging with extra steps and
extra fees.

Any overlay or core-satellite design built on the uncorrelated premise would
have inherited this without noticing. The premise had to be measured first, and
measuring it costs one afternoon against the cost of allocating real capital on
a false assumption.
