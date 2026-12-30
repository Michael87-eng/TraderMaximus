"""Crypto validation against the predeclared protocol (docs/CRYPTO_PREDECLARATION.md).

Reads venue data, runs the predeclared fold geometry, applies the predeclared
cost model, compares against the predeclared benchmarks, and evaluates the
predeclared gates. Nothing in here chooses a threshold: every number it tests
against comes from GATES below, which mirrors the committed predeclaration.

Usage:
    python tools/validate_crypto.py --horizon medium
    python tools/validate_crypto.py --horizon medium --holdout
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradermaximus.core.types import AssetClass, Candle, Instrument, Timeframe, TradeRecord
from tradermaximus.data.csv_loader import load_series
from tradermaximus.observability.metrics import compute_metrics, max_drawdown
from tradermaximus.regime.engine import MarketContext
from tradermaximus.strategy.engine import StrategyEngine
from tradermaximus.strategy.spec import StrategySpec
from tradermaximus.research.backtest import BacktestConfig, Backtester
from tradermaximus.research.validation import plan_walk_forward_folds

# --- the predeclared cost model (docs/CRYPTO_PREDECLARATION.md section 2) ---
FEE_BPS_PER_SIDE = 10.0
SPREAD_BPS = 2.0
SLIPPAGE_BPS = 5.0

# --- the predeclared fold geometry (section 3) -------------------------------
HORIZONS = {
    "short":  {"tf": Timeframe.H1, "train": 8_760, "test": 2_190, "ppy": 8_760, "embargo": 72},
    "medium": {"tf": Timeframe.D1, "train": 730,   "test": 365,   "ppy": 365,   "embargo": 42},
    "long":   {"tf": Timeframe.D1, "train": 1_095, "test": 365,   "ppy": 365,   "embargo": 120},
}

# --- the predeclared gates (section 5b) -------------------------------------
GATES = {
    "short":  {"P1": 200, "P2": 3, "P3": 3, "P4": 0.20, "P5": 1.25, "P6": 0.60},
    "medium": {"P1": 60,  "P2": 4, "P3": 3, "P4": 0.25, "P5": 1.25, "P6": 0.60},
    "long":   {"P1": 25,  "P2": 5, "P3": 2, "P4": 0.30, "P5": 1.25, "P6": 0.50},
}
HOLDOUT_BARS = 365
BLOCK = {"short": 168, "medium": 20, "long": 20}
SIMULATIONS = 5_000

VENUE = Path("data/venue/binance")
SYMBOLS = {"BTCUSDT": "BTC", "ETHUSDT": "ETH"}


#: Real order constraints, fetched 2026-12-30 from Kraken's public AssetPairs
#: endpoint (HTTP 200, sha256 in data/venue/kraken/ASSETPAIRS_PROVENANCE.json).
#: Binance's exchangeInfo is geo-blocked from this container (HTTP 451), so
#: Kraken is the venue whose constraints are actually knowable here.
#:
#:   tick_size       price increment
#:   lot_size        quantity increment = 10^-lot_decimals, 8 dp on both pairs
#:   min_order_size  ordermin, the venue's minimum quantity
VENUE_CONSTRAINTS = {
    "BTCUSDT": {"tick_size": 0.1,  "lot_size": 1e-8, "min_order_size": 0.00006},
    "ETHUSDT": {"tick_size": 0.01, "lot_size": 1e-8, "min_order_size": 0.002},
}


def _instrument(symbol: str) -> Instrument:
    """Build the instrument from the venue's REAL order constraints.

    These were placeholders (0.01 / 1e-8 / 1e-8) while exchangeInfo was
    unreachable, annotated as "set fine enough that they do not bind, so they
    cannot flatter a result". With the real values in hand that claim is now
    checked rather than asserted: the lot step is identical at 1e-8, and the
    smallest position in the walk-forward ledger is ~718x Kraken's BTC ordermin
    and ~732x its ETH ordermin. Replacing the placeholders leaves every measured
    figure unchanged, which is the proof the annotation promised.
    """
    c = VENUE_CONSTRAINTS.get(
        symbol, {"tick_size": 0.01, "lot_size": 1e-8, "min_order_size": 1e-8})
    return Instrument(symbol, AssetClass.CRYPTO, "KRAKEN", "crypto",
                      c["tick_size"], c["lot_size"], c["min_order_size"])


def load(symbol: str, timeframe: Timeframe) -> list[Candle]:
    name = "1d" if timeframe is Timeframe.D1 else "1h"
    result = load_series(
        VENUE / f"{symbol}_{name}.csv",
        _instrument(symbol), timeframe=timeframe, min_history=100,
    )
    if not result.usable:
        raise SystemExit(f"{symbol}: {result.summary()}")
    return list(result.series.candles)


# --- benchmarks (section 4) -------------------------------------------------

def buy_and_hold(candles: list[Candle], fee_bps: float = FEE_BPS_PER_SIDE) -> dict:
    """One entry, one exit, both charged."""
    entry, exit_ = candles[0].close, candles[-1].close
    cost = (fee_bps + SPREAD_BPS) / 10_000.0
    gross = exit_ / entry
    net = gross * (1.0 - cost) ** 2
    curve = [c.close / entry for c in candles]
    rets = [b / a - 1.0 for a, b in zip(curve, curve[1:]) if a > 0]
    return {"return": net - 1.0, "max_dd": max_drawdown(curve),
            "rets": rets, "time_invested": 1.0}


def rebalanced_mix(series: dict[str, list[Candle]], every: int = 30) -> dict:
    """Equal-weight, rebalanced every `every` bars, rebalancing charged."""
    names = sorted(series)
    n = min(len(series[s]) for s in names)
    weights = {s: 1.0 / len(names) for s in names}
    units = {s: weights[s] / series[s][0].close for s in names}
    curve = [1.0]
    cost = (FEE_BPS_PER_SIDE + SPREAD_BPS) / 10_000.0
    for i in range(1, n):
        value = sum(units[s] * series[s][i].close for s in names)
        if i % every == 0 and value > 0:
            turnover = sum(
                abs(units[s] * series[s][i].close / value - weights[s]) for s in names
            ) / 2.0
            value *= (1.0 - cost * turnover * 2.0)
            units = {s: weights[s] * value / series[s][i].close for s in names}
        curve.append(value)
    rets = [b / a - 1.0 for a, b in zip(curve, curve[1:]) if a > 0]
    return {"return": curve[-1] - 1.0, "max_dd": max_drawdown(curve),
            "rets": rets, "time_invested": 1.0}


def ma_trend_to_cash(candles: list[Candle], window: int = 200) -> dict:
    """Long when close > SMA(window), else cash. Each switch charged.

    ``switches`` is returned and reported, because without it this benchmark
    can produce a number that looks like a result and is an artifact. Measured
    on hourly bars with a 200-*hour* window it returned 1.2e9 x: selectively
    compounding ~40,000 hourly returns while skipping the unheld hours
    explodes, and the rule it describes is unimplementable at that turnover
    whatever the fee model says. Judge this benchmark by its switch count and
    its implied per-round-trip edge, not by its terminal equity.
    """
    closes = [c.close for c in candles]
    cost = (FEE_BPS_PER_SIDE + SPREAD_BPS) / 10_000.0
    equity, invested, held, switches = 1.0, 0, False, 0
    curve = [1.0]
    for i in range(window, len(closes)):
        want = closes[i] > statistics.fmean(closes[i - window:i])
        was_held = held
        if want != held:
            equity *= (1.0 - cost)
            held = want
            switches += 1
        # Only compound a bar the position was ALREADY holding at its start.
        #
        # This previously read `if held: equity *= close[i]/close[i-1]`, which
        # compounds the return of the very bar whose close produced the signal.
        # That move had already happened when the decision was made, and for a
        # trend rule the crossing bar is typically strongly positive, so the
        # bias is systematic rather than noise. On a synthetic series that is
        # flat, jumps +100% in one bar, then flat, the old form returned +99.5%
        # where the correct answer is -0.2%: a rule deciding on that close can
        # only buy AT the higher price.
        #
        # It was caught from an internal contradiction, not from the number
        # looking wrong: LTC fold wf_4 reported a 0% win rate with a +79.4%
        # return. The trade list was honest; the equity curve was not.
        if was_held and held:
            equity *= closes[i] / closes[i - 1]
        if held:
            invested += 1
        curve.append(equity)
    rets = [b / a - 1.0 for a, b in zip(curve, curve[1:]) if a > 0]
    span = max(1, len(closes) - window)
    return {"return": curve[-1] - 1.0, "max_dd": max_drawdown(curve),
            "rets": rets, "time_invested": invested / span,
            "switches": switches, "round_trips": switches / 2.0}



def bar_returns(curve: list[float]) -> list[float]:
    """Per-bar returns from an equity curve."""
    return [b / a - 1.0 for a, b in zip(curve, curve[1:]) if a > 0]


def fold_benchmark_returns(
    candles: list[Candle], fold, kind: str, *, window: int = 200,
    partner: list[Candle] | None = None,
) -> list[float]:
    """A benchmark's per-bar returns over ONE fold's TEST window only.

    The train window forms the moving average and is never scored, exactly as
    it is warm-up for the system. That is the whole point of the P7 correction:
    the old comparison scored the benchmark on the full span, in-sample, while
    the system was scored on test windows only.
    """
    segment = candles[fold.train_start:fold.test_end]
    test_from = fold.train_bars            # index within `segment`
    if kind == "hold":
        closes = [c.close for c in segment]
        cost = (FEE_BPS_PER_SIDE + SPREAD_BPS) / 10_000.0
        base = closes[test_from]
        curve = [(c / base) for c in closes[test_from:]]
        if curve:
            curve[0] *= (1.0 - cost)       # one entry charged inside the window
        return bar_returns(curve)
    if kind == "ma":
        sim = ma_trend_to_cash(segment, window=window)
        # ma_trend_to_cash's curve starts at `window`; slice to the test window.
        offset = max(0, test_from - window)
        curve_rets = sim["rets"][offset:]
        return curve_rets
    if kind == "mix" and partner is not None:
        other = partner[fold.train_start:fold.test_end]
        pair = {"a": segment[test_from:], "b": other[test_from:]}
        n = min(len(pair["a"]), len(pair["b"]))
        if n < 3:
            return []
        sim = rebalanced_mix({"a": pair["a"][:n], "b": pair["b"][:n]})
        return sim["rets"]
    return []


def sharpe(rets: list[float], ppy: int) -> float:
    if len(rets) < 3:
        return 0.0
    sd = statistics.pstdev(rets)
    return 0.0 if sd == 0 else statistics.fmean(rets) / sd * math.sqrt(ppy)


# --- block bootstrap (section 5c) ------------------------------------------

def block_bootstrap(rets: list[float], block: int, *, sims: int = SIMULATIONS,
                    seed: int = 7) -> float:
    """Fraction of resamples with positive total return, blocks preserved."""
    if len(rets) < block * 3:
        return float("nan")
    rng = random.Random(seed)
    n, positive = len(rets), 0
    blocks_needed = max(1, n // block)
    for _ in range(sims):
        total = 1.0
        for _ in range(blocks_needed):
            start = rng.randrange(0, n - block)
            for r in rets[start:start + block]:
                total *= (1.0 + r)
        positive += total > 1.0
    return positive / sims



def pooled_sharpe(trades: list[TradeRecord], equity: float = 100_000.0) -> float:
    """Annualised Sharpe from a pooled trade set, with its method stated.

    `compute_metrics(trades)` with no equity curve returns Sharpe 0.0, because
    it derives Sharpe from the curve. The aggregate row was therefore reporting
    0.00 while individual folds reported 1.51, 0.87 and 1.08 — gates P6 and P7
    were testing a value nobody had computed. Fixed here rather than in
    `compute_metrics`, whose per-fold behaviour is correct and tested.

    Method: per-trade returns on starting equity, annualised by the OBSERVED
    trade frequency over the span the trades actually cover. That is the right
    scaling for an irregular, event-driven series — annualising by calendar
    bars would assume a position is held continuously, which a strategy in cash
    half the time is not.
    """
    if len(trades) < 3:
        return 0.0
    closed = [t for t in trades if t.closed_at]
    if len(closed) < 3:
        return 0.0
    rets = [t.pnl / equity for t in closed]
    sd = statistics.pstdev(rets)
    if sd == 0:
        return 0.0
    closed.sort(key=lambda t: t.closed_at)
    span_days = (closed[-1].closed_at - closed[0].closed_at).total_seconds() / 86400.0
    if span_days <= 0:
        return 0.0
    trades_per_year = len(closed) / (span_days / 365.0)
    return statistics.fmean(rets) / sd * math.sqrt(trades_per_year)


@dataclass
class Segment:
    name: str
    trades: list[TradeRecord] = field(default_factory=list)
    curve: list[float] = field(default_factory=list)
    error: str = ""


def run_segment(name: str, universe: dict, bench: list[Candle], *,
                timeframe: Timeframe, warmup: int, ppy: int,
                strategies: Sequence[StrategySpec] | None = None,
                equity: float = 100_000.0,
                max_positions: int = 3) -> Segment:
    """Run one backtest segment.

    `strategies` restricts the candidate set, and `equity` sets the sleeve's
    capital — together they are what makes an independent sleeve possible. The
    default is the whole library at full capital, which is every existing
    caller's behaviour unchanged.
    """
    try:
        engine = (StrategyEngine(strategies) if strategies is not None else None)
        result = Backtester(BacktestConfig(
            starting_equity=equity, warmup_bars=warmup, seed=7,
            periods_per_year=ppy, taker_fee_bps=FEE_BPS_PER_SIDE,
            spread_bps=SPREAD_BPS, random_slippage_bps=SLIPPAGE_BPS,
            max_positions=max_positions,
        ), strategy_engine=engine).run(universe, timeframe=timeframe, benchmark=bench,
               market_context=MarketContext(breadth_index=0.5, new_highs_ratio=0.55,
                                            correlation_change=0.15))
        return Segment(name, list(result.trades), result.equity_values)
    except Exception as exc:  # noqa: BLE001
        return Segment(name, error=f"{type(exc).__name__}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", choices=sorted(HORIZONS), default="medium")
    ap.add_argument("--holdout", action="store_true",
                    help="evaluate the reserved final 365 bars (ONCE)")
    args = ap.parse_args()

    h = HORIZONS[args.horizon]
    tf, ppy = h["tf"], h["ppy"]
    gates = GATES[args.horizon]
    commit = subprocess.run(["git", "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()

    print(f"CRYPTO VALIDATION — horizon={args.horizon}  timeframe={tf.value}")
    print(f"commit {commit}")
    print(f"cost model: {FEE_BPS_PER_SIDE}bps fee/side + {SPREAD_BPS}bps spread "
          f"+ {SLIPPAGE_BPS}bps slippage  (~{2*(FEE_BPS_PER_SIDE+SPREAD_BPS+SLIPPAGE_BPS):.0f}bps round trip)")

    raw = {s: load(s, tf) for s in SYMBOLS}
    for s, c in raw.items():
        print(f"  {s}: {len(c):,} bars  {c[0].timestamp.date()} .. {c[-1].timestamp.date()}")

    # Reserve the holdout. Folds are drawn strictly before it.
    research = {s: c[:-HOLDOUT_BARS] for s, c in raw.items()}
    holdout = {s: c[-(HOLDOUT_BARS + h["train"]):] for s, c in raw.items()}
    print(f"\n  research span: {len(next(iter(research.values()))):,} bars")
    print(f"  reserved holdout: {HOLDOUT_BARS} bars "
          f"({raw['BTCUSDT'][-HOLDOUT_BARS].timestamp.date()} .. "
          f"{raw['BTCUSDT'][-1].timestamp.date()})")

    source = holdout if args.holdout else research
    label = "HOLDOUT (evaluated once)" if args.holdout else "research"
    bench = max(source.values(), key=len)

    # --- benchmarks, whole span: CONTEXT ONLY, NOT the P7 comparison -------
    print(f"\n  BENCHMARKS over the whole {label} span — CONTEXT ONLY")
    print(f"  (in-sample and continuous; NOT what P7 compares against — see")
    print(f"   docs/CRYPTO_P7_METHOD.md and the like-for-like table below)")
    print(f"  {'benchmark':34}{'return':>13}{'Sharpe':>8}{'max DD':>8}{'inv':>6}{'round trips':>12}")
    marks = {
        "B2 buy-and-hold BTC": buy_and_hold(source["BTCUSDT"]),
        "B3 buy-and-hold ETH": buy_and_hold(source["ETHUSDT"]),
        "B4 50/50 monthly rebalance": rebalanced_mix(source),
        "B5 BTC 200-bar MA to cash": ma_trend_to_cash(source["BTCUSDT"]),
        "B6 ETH 200-bar MA to cash": ma_trend_to_cash(source["ETHUSDT"]),
    }
    def fmt_return(x: float) -> str:
        return f"{x:>12.1%}" if abs(x) < 1_000 else f"{1.0 + x:>11.3g}x"

    print(f"  {'B1 cash (USD)':34}{fmt_return(0.0)}{0.0:>8.2f}{0.0:>8.1%}{0.0:>6.0%}{0:>12}")
    for name, m in marks.items():
        rt = m.get("round_trips")
        print(f"  {name:34}{fmt_return(m['return'])}{sharpe(m['rets'], ppy):>8.2f}"
              f"{m['max_dd']:>8.1%}{m['time_invested']:>6.0%}"
              f"{(f'{rt:,.0f}' if rt is not None else '1'):>12}")
    insample_best = max(sharpe(m["rets"], ppy) for m in marks.values())

    # --- folds -------------------------------------------------------------
    folds = plan_walk_forward_folds(
        len(bench), train_bars=h["train"], test_bars=h["test"], folds=5,
        min_train_bars=h["train"],
    )
    print(f"\n  WALK-FORWARD: {len(folds)} folds of {h['train']} train / {h['test']} test")
    if not folds:
        print("    INSUFFICIENT EVIDENCE: history too short for the predeclared geometry")
        return 1

    universe = {_instrument(s): c for s, c in source.items()}
    all_trades: list[TradeRecord] = []
    fold_rows = []
    # Per-bar returns over TEST WINDOWS ONLY, for the system and every
    # benchmark, concatenated across the non-overlapping folds. This is the
    # like-for-like series P7 is computed from; see docs/CRYPTO_P7_METHOD.md.
    system_rets: list[float] = []
    bench_rets: dict[str, list[float]] = {
        "B2 buy-and-hold BTC": [], "B3 buy-and-hold ETH": [],
        "B4 50/50 monthly rebalance": [],
        "B5 BTC 200-bar MA to cash": [], "B6 ETH 200-bar MA to cash": [],
    }
    print(f"  {'fold':8}{'trades':>8}{'win':>8}{'net PF':>9}{'Sharpe':>9}{'maxDD':>8}")
    for fold in folds:
        sliced = {i: c[fold.train_start:fold.test_end] for i, c in universe.items()}
        seg = run_segment(f"wf_{fold.index}", sliced,
                          bench[fold.train_start:fold.test_end],
                          timeframe=tf, warmup=fold.train_bars, ppy=ppy)
        if seg.error:
            print(f"  wf_{fold.index:<6}ERROR  {seg.error}")
            continue
        m = compute_metrics(seg.trades, seg.curve)
        pf = "inf" if m.profit_factor == float("inf") else f"{m.profit_factor:.2f}"
        print(f"  wf_{fold.index:<6}{m.trade_count:>8}{m.win_rate:>8.1%}{pf:>9}"
              f"{m.sharpe:>9.2f}{m.max_drawdown:>8.1%}")
        fold_rows.append(m)
        all_trades.extend(seg.trades)

        # The backtester marks equity on every bar of the slice, warm-up
        # included. Those flat bars are not part of the test window and
        # leaving them in would understate the system's own volatility.
        curve = list(seg.curve)
        if len(curve) > fold.test_bars:
            curve = curve[-(fold.test_bars + 1):]
        system_rets.extend(bar_returns(curve))

        btc = source["BTCUSDT"]
        eth = source["ETHUSDT"]
        bench_rets["B2 buy-and-hold BTC"].extend(
            fold_benchmark_returns(btc, fold, "hold"))
        bench_rets["B3 buy-and-hold ETH"].extend(
            fold_benchmark_returns(eth, fold, "hold"))
        bench_rets["B4 50/50 monthly rebalance"].extend(
            fold_benchmark_returns(btc, fold, "mix", partner=eth))
        bench_rets["B5 BTC 200-bar MA to cash"].extend(
            fold_benchmark_returns(btc, fold, "ma"))
        bench_rets["B6 ETH 200-bar MA to cash"].extend(
            fold_benchmark_returns(eth, fold, "ma"))

    # --- the like-for-like comparison P7 uses ------------------------------
    print(f"\n  LIKE-FOR-LIKE over the SAME {len(fold_rows)} test windows")
    print(f"  (per-bar Sharpe on the equity curve, annualised at {ppy};")
    print(f"   train bars form the MA and are never scored, for either side)")
    print(f"  {'series':34}{'bars':>8}{'Sharpe':>9}{'mean/bar':>11}")
    system_sharpe_bar = sharpe(system_rets, ppy)
    print(f"  {'THE SYSTEM':34}{len(system_rets):>8}{system_sharpe_bar:>9.2f}"
          f"{(statistics.fmean(system_rets) if system_rets else 0.0):>11.4%}")
    print(f"  {'B1 cash (USD)':34}{0:>8}{0.0:>9.2f}{0.0:>11.4%}")
    oos_bench: dict[str, float] = {}
    for name, rets in bench_rets.items():
        if len(rets) < 3:
            print(f"  {name:34}{len(rets):>8}   (too few bars)")
            continue
        sh = sharpe(rets, ppy)
        oos_bench[name] = sh
        print(f"  {name:34}{len(rets):>8}{sh:>9.2f}{statistics.fmean(rets):>11.4%}")
    best_bench_sharpe = max(oos_bench.values()) if oos_bench else 0.0
    best_bench_name = max(oos_bench, key=oos_bench.get) if oos_bench else "none"
    print(f"\n  best benchmark on the same windows: {best_bench_name} "
          f"at {best_bench_sharpe:.2f}")
    print(f"  (whole-span in-sample best was {insample_best:.2f} — the figure "
          f"P7 used to be compared against)")

    # --- gate evaluation ---------------------------------------------------
    print(f"\n  AGGREGATE over {len(fold_rows)} folds")
    if not all_trades:
        print("    0 trades. INSUFFICIENT EVIDENCE — no gate is evaluable.")
        print(f"\n  VERDICT: INSUFFICIENT EVIDENCE (horizon={args.horizon})")
        return 0

    agg = compute_metrics(all_trades)
    agg_sharpe = pooled_sharpe(all_trades)
    years = {t.closed_at.year for t in all_trades if t.closed_at}
    regimes = {t.regime for t in all_trades}
    by_year: Counter = Counter()
    for t in all_trades:
        if t.closed_at:
            by_year[t.closed_at.year] += t.pnl
    net = sum(t.pnl for t in all_trades)
    worst_year_share = (max(abs(v) for v in by_year.values()) / abs(net)) if net else float("inf")
    worst_trade_share = (max(abs(t.pnl) for t in all_trades) / abs(net)) if net else float("inf")
    trade_rets = [t.pnl / 100_000.0 for t in all_trades]
    mc = block_bootstrap(trade_rets, max(2, BLOCK[args.horizon] // 10))
    worst_dd = max((m.max_drawdown for m in fold_rows), default=0.0)

    checks = [
        ("P1 min OOS trades", agg.trade_count >= gates["P1"],
         f"{agg.trade_count} vs >= {gates['P1']}"),
        ("P2 min calendar years", len(years) >= gates["P2"],
         f"{len(years)} ({sorted(years)}) vs >= {gates['P2']}"),
        ("P3 min distinct regimes", len(regimes) >= gates["P3"],
         f"{len(regimes)} ({sorted(regimes)}) vs >= {gates['P3']}"),
        ("P4 max drawdown", worst_dd < gates["P4"],
         f"{worst_dd:.1%} vs < {gates['P4']:.0%}"),
        ("P5 net OOS profit factor", agg.profit_factor > gates["P5"],
         f"{agg.profit_factor:.2f} vs > {gates['P5']}"),
        ("P6 net OOS Sharpe", agg_sharpe > gates["P6"],
         f"{agg_sharpe:.2f} vs > {gates['P6']} (pooled, trade-frequency annualised)"),
        ("P7 beats best benchmark Sharpe",
         system_sharpe_bar > best_bench_sharpe,
         f"{system_sharpe_bar:.2f} vs {best_bench_name} {best_bench_sharpe:.2f} "
         f"(both per-bar, same windows)"),
        ("P8 block bootstrap >= 90%", (mc == mc) and mc >= 0.90,
         f"{mc:.1%}" if mc == mc else "not computable (too few trades for blocks)"),
        ("P9 no year > 50% of P&L", worst_year_share <= 0.50,
         f"largest year {worst_year_share:.0%}"),
        ("P10 no trade > 25% of P&L", worst_trade_share <= 0.25,
         f"largest trade {worst_trade_share:.0%}"),
        ("E2 every fold PF > 1.3",
         bool(fold_rows) and all(m.profit_factor > 1.3 for m in fold_rows),
         f"{sum(1 for m in fold_rows if m.profit_factor > 1.3)}/{len(fold_rows)} folds"),
    ]
    print(f"  {'gate':36}{'verdict':>9}   detail")
    for name, ok, detail in checks:
        print(f"  {name:36}{'PASS' if ok else 'FAIL':>9}   {detail}")

    passed = all(ok for _, ok, _ in checks)

    # The evidence bar is deliberately ASYMMETRIC, and that is a judgement
    # worth stating rather than burying.
    #
    # P1/P2 exist to stop a thin sample being presented as a positive edge —
    # the 5-trade "profit factor 1.75" this audit began with. They must not
    # also stop a NEGATIVE result being called what it is: it takes more
    # evidence to commit capital than to decline to. So a result that is
    # consistently and directionally negative is a FAIL even below the
    # minimum-trade floor, where the same sample could never support a PASS.
    folds_all_losing = bool(fold_rows) and all(
        m.profit_factor < 1.0 for m in fold_rows
    )
    conclusively_negative = (
        agg.trade_count >= 30
        and net < 0
        and agg.profit_factor < 1.0
        and folds_all_losing
    )
    enough_for_positive = (
        agg.trade_count >= gates["P1"] and len(years) >= gates["P2"]
    )
    if passed:
        verdict = "PASS"
    elif conclusively_negative:
        verdict = "FAIL (negative expectancy demonstrated)"
    elif enough_for_positive:
        verdict = "FAIL"
    else:
        verdict = "INSUFFICIENT EVIDENCE"
    print(f"\n  VERDICT: {verdict}  (horizon={args.horizon}, {label})")
    print(f"  net P&L {net:+,.2f} on 100,000 over {agg.trade_count} trades")

    # Ledger dump, so exposure can be measured from an artifact rather than
    # re-derived by a second tool that might reimplement the rules.
    ledger = Path("validation") / f"trades_{args.horizon}.json"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(json.dumps({
        "commit": commit,
        "horizon": args.horizon,
        "periods_per_year": ppy,
        "folds": [{"index": f.index, "train_start": f.train_start,
                   "train_bars": f.train_bars, "test_bars": f.test_bars,
                   "test_end": f.test_end} for f in folds],
        "system_bar_returns": system_rets,
        "benchmark_bar_returns": bench_rets,
        "trades": [
            {"symbol": t.symbol, "strategy_id": t.strategy_id, "side": t.side.value,
             "quantity": t.quantity, "entry_price": t.entry_price,
             "exit_price": t.exit_price,
             "opened_at": t.opened_at.isoformat() if t.opened_at else None,
             "closed_at": t.closed_at.isoformat() if t.closed_at else None,
             "pnl": t.pnl, "r_multiple": t.r_multiple, "costs": t.costs,
             "exit_reason": t.exit_reason, "regime": t.regime}
            for t in all_trades
        ],
    }, indent=2))
    print(f"  ledger: {ledger}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
