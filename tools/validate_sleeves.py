"""Two independent sleeves: STRATEGY_014 alone, and everything else.

Predeclared in docs/CRYPTO_SLEEVE_PREDECLARATION.md.

docs/CRYPTO_ENTRY_BLOCK.md established that STRATEGY_014 qualified on 807 bars,
won selection on 2, and lost all 805 others to STRATEGY_012 on an exact score
tie broken by position in a tuple literal. The two strategies are different
products on different horizons, and the nine-component score cannot separate two
members of one family because a strategy's identity is not one of its inputs.

So they are separated rather than ranked: two backtests over the same bars, each
with its own capital and its own position slots, equity curves summed. 50/50, the
neutral prior.

Everything comes from `validate_crypto`'s own machinery - the same folds, the
same costs, the same benchmarks, the same like-for-like per-bar Sharpe - so the
result is comparable to every figure this project has produced.

Run:  python tools/validate_sleeves.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate_crypto import (  # noqa: E402
    HOLDOUT_BARS, HORIZONS, SYMBOLS, _instrument, bar_returns,
    fold_benchmark_returns, load, run_segment, sharpe,
)
from tradermaximus.core.types import Timeframe  # noqa: E402
from tradermaximus.observability.metrics import compute_metrics  # noqa: E402
from tradermaximus.research.validation import plan_walk_forward_folds  # noqa: E402
from tradermaximus.strategy.library import ALL_STRATEGIES  # noqa: E402

TREND = [s for s in ALL_STRATEGIES if s.id == "STRATEGY_014"]
SYSTEM = [s for s in ALL_STRATEGIES if s.id != "STRATEGY_014"]
SPLIT = 0.50          # neutral prior; see the predeclaration
TOTAL = 100_000.0


def main() -> int:
    h = HORIZONS["medium"]
    tf, ppy = Timeframe.D1, 365
    raw = {sym: load(sym, tf) for sym in SYMBOLS}
    research = {s: c[:-HOLDOUT_BARS] for s, c in raw.items()}
    bench = max(research.values(), key=len)
    universe = {_instrument(s): c for s, c in research.items()}
    folds = plan_walk_forward_folds(
        len(bench), train_bars=h["train"], test_bars=h["test"], folds=5,
        min_train_bars=h["train"])
    print(f"  research span: {len(bench):,} bars, {len(folds)} folds "
          f"of {h['train']}/{h['test']}")
    print(f"  trend sleeve : {[s.id for s in TREND]} at {SPLIT:.0%} "
          f"(${TOTAL*SPLIT:,.0f}), 2 slots")
    print(f"  system sleeve: {len(SYSTEM)} strategies at {1-SPLIT:.0%} "
          f"(${TOTAL*(1-SPLIT):,.0f}), 3 slots\n")

    sleeves = {
        "trend":  dict(strategies=TREND,  equity=TOTAL * SPLIT,       max_positions=2),
        "system": dict(strategies=SYSTEM, equity=TOTAL * (1 - SPLIT), max_positions=3),
    }
    rets: dict[str, list[float]] = {k: [] for k in sleeves}
    trades: dict[str, list] = {k: [] for k in sleeves}
    bench_rets: dict[str, list[float]] = {
        "B5 BTC 200-bar MA to cash": [], "B6 ETH 200-bar MA to cash": [],
        "B2 buy-and-hold BTC": [],
    }

    print(f"  {'fold':8}{'sleeve':10}{'trades':>8}{'win':>8}{'net PF':>9}{'maxDD':>8}")
    for fold in folds:
        sliced = {i: c[fold.train_start:fold.test_end] for i, c in universe.items()}
        for name, kw in sleeves.items():
            seg = run_segment(f"{name}_wf_{fold.index}", sliced,
                              bench[fold.train_start:fold.test_end],
                              timeframe=tf, warmup=fold.train_bars, ppy=ppy, **kw)
            if seg.error:
                print(f"  wf_{fold.index:<6}{name:10}ERROR {seg.error}")
                continue
            m = compute_metrics(seg.trades, seg.curve)
            pf = "inf" if m.profit_factor == float("inf") else f"{m.profit_factor:.2f}"
            print(f"  wf_{fold.index:<6}{name:10}{m.trade_count:>8}{m.win_rate:>8.1%}"
                  f"{pf:>9}{m.max_drawdown:>8.1%}")
            trades[name].extend(seg.trades)
            curve = list(seg.curve)
            if len(curve) > fold.test_bars:
                curve = curve[-(fold.test_bars + 1):]
            rets[name].extend(bar_returns(curve))
        btc, eth = research["BTCUSDT"], research["ETHUSDT"]
        bench_rets["B5 BTC 200-bar MA to cash"].extend(
            fold_benchmark_returns(btc, fold, "ma"))
        bench_rets["B6 ETH 200-bar MA to cash"].extend(
            fold_benchmark_returns(eth, fold, "ma"))
        bench_rets["B2 buy-and-hold BTC"].extend(
            fold_benchmark_returns(btc, fold, "hold"))

    # Combined: the two sleeves are halves of one account, so their per-bar
    # returns on total capital add. Each sleeve's `bar_returns` is already a
    # return on ITS OWN equity, hence the weighting.
    n = min(len(rets["trend"]), len(rets["system"]))
    combined = [SPLIT * rets["trend"][i] + (1 - SPLIT) * rets["system"][i]
                for i in range(n)]

    print(f"\n  {'series':34}{'bars':>8}{'Sharpe':>9}{'mean/bar':>11}{'trades':>8}")
    for name in ("trend", "system"):
        r = rets[name]
        print(f"  {name + ' sleeve':34}{len(r):>8}{sharpe(r, ppy):>9.2f}"
              f"{(statistics.fmean(r) if r else 0):>11.4%}{len(trades[name]):>8}")
    combined_sharpe = sharpe(combined, ppy)
    print(f"  {'COMBINED (50/50)':34}{len(combined):>8}{combined_sharpe:>9.2f}"
          f"{statistics.fmean(combined):>11.4%}"
          f"{len(trades['trend']) + len(trades['system']):>8}")
    for name, r in bench_rets.items():
        if len(r) >= 3:
            print(f"  {name:34}{len(r):>8}{sharpe(r, ppy):>9.2f}"
                  f"{statistics.fmean(r):>11.4%}{'—':>8}")

    best = max((sharpe(r, ppy) for r in bench_rets.values() if len(r) >= 3),
               default=0.0)
    print(f"\n  baseline (one pool, no sleeves): per-bar Sharpe 0.81")
    print(f"  COMBINED sleeve Sharpe          : {combined_sharpe:.2f}")
    print(f"  best benchmark, same windows    : {best:.2f}")
    verdict = "PASS" if combined_sharpe > best else "FAIL"
    print(f"  P7 (beat the benchmark)         : {verdict}")
    revert = "REVERT" if combined_sharpe < 0.82 else "keep"
    print(f"  predeclared revert condition    : {revert} "
          f"(combined {combined_sharpe:.2f} vs 0.82)")

    for name in ("trend", "system"):
        ts = [t for t in trades[name] if t.closed_at]
        if ts:
            net = sum(t.pnl for t in ts)
            print(f"\n  {name} sleeve: {len(ts)} trades, net {net:+,.2f} on "
                  f"{sleeves[name]['equity']:,.0f}")
    out = Path("validation/sleeves.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "split": SPLIT,
        "combined_sharpe": combined_sharpe,
        "sleeve_sharpe": {k: sharpe(v, ppy) for k, v in rets.items()},
        "sleeve_trades": {k: len(v) for k, v in trades.items()},
        "sleeve_net": {k: sum(t.pnl for t in v) for k, v in trades.items()},
        "best_benchmark_sharpe": best,
    }, indent=2))
    print(f"\n  written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
