"""Why does STRATEGY_014 get a seventh of the entries the raw 200DMA rule takes?

STRATEGY_014 is 0-for-9 across three configurations (-250, -805, -919, best win
+0) while the same 200-day-MA rule earns Sharpe 1.88 standalone on these exact
windows. The stop, the ladder and the score have each been tested and reverted,
so whatever is wrong is upstream of exit management: in whether the trade is
taken at all.

This counts, bar by bar, where 014 dies. The prime suspect is in
`StrategyEngine.select`:

    best = max(qualifying, key=lambda c: c.total)

Exactly one candidate per symbol per bar survives. Everything else is discarded
with no journal entry of its own. STRATEGY_012 and STRATEGY_014 are both
momentum, both long, and both want a close above a moving average — so they
trigger on overlapping bars and only the higher scorer proceeds.

Production objects only; nothing here reimplements a rule.

Run:  python tools/entry_funnel_014.py
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradermaximus.core.types import AssetClass, Instrument, Side, Timeframe
from tradermaximus.data.csv_loader import load_series
from tradermaximus.indicators.engine import FeatureEngine
from tradermaximus.regime.engine import (
    MarketContext, RegimeEngine, is_strategy_type_allowed, minimum_score,
    profile_for, strategy_minimum_score,
)
from tradermaximus.research.backtest import derived_scoring_inputs
from tradermaximus.strategy.library import ALL_STRATEGIES
from tradermaximus.strategy.scoring import SignalScoringEngine
from tradermaximus.strategy.spec import EvalContext, Fundamentals

VENUE = Path("data/venue/binance")
PAIRS = ("BTCUSDT", "ETHUSDT")
WARMUP = 400
SUBJECT = "STRATEGY_014"


def main() -> int:
    specs = [s for s in ALL_STRATEGIES if AssetClass.CRYPTO in s.asset_classes]
    print(f"  crypto-eligible strategies: {[s.id for s in specs]}\n")
    scorer = SignalScoringEngine()
    regime_engine = RegimeEngine(profile=profile_for(AssetClass.CRYPTO))

    totals = Counter()
    lost_to = Counter()
    margins: list[float] = []
    subject_scores: list[float] = []
    winner_scores: list[float] = []

    for pair in PAIRS:
        instrument = Instrument(pair, AssetClass.CRYPTO, "BINANCE", "crypto",
                                0.01, 1e-8, 1e-8)
        result = load_series(VENUE / f"{pair}_1d.csv", instrument,
                             timeframe=Timeframe.D1, min_history=100)
        if not result.usable:
            raise SystemExit(f"{pair}: {result.summary()}")
        series = result.series
        engine = FeatureEngine()

        for index in range(WARMUP, len(series) - 2):
            now = series.timestamps[index]
            visible = series.slice_until(now).tail(400)
            if len(visible) < WARMUP:
                continue
            features = engine.compute(visible)
            totals["bars"] += 1

            ma200 = features.number("ma200")
            if ma200 is None:
                totals["no_ma200"] += 1
                continue
            # 0. What the RAW rule would do: long whenever close > MA200.
            if features.close > ma200:
                totals["raw_200dma_long"] += 1

            state = regime_engine.classify(
                features,
                MarketContext(breadth_index=0.5, new_highs_ratio=0.55,
                              correlation_change=0.15),
                benchmark_closes=visible.closes,
            )
            context = EvalContext(features=features, fundamentals=Fundamentals())

            # 1. Which specs trigger on this bar?
            evaluations = {}
            for spec in specs:
                ev = spec.evaluate(context)
                if ev.triggered:
                    evaluations[spec.id] = (spec, ev)
            if SUBJECT not in evaluations:
                continue
            totals["014_triggered"] += 1

            # 2. Does the regime permit momentum at all?
            if not state.is_tradeable or minimum_score(state) is None:
                totals["014_regime_permits_nothing"] += 1
                continue
            allowed, _ = is_strategy_type_allowed("momentum", state)
            if not allowed:
                totals["014_family_vetoed"] += 1
                continue
            totals["014_regime_ok"] += 1

            # 3. Score every triggered candidate the regime permits.
            scored = []
            for sid, (spec, ev) in evaluations.items():
                ok, _ = is_strategy_type_allowed(spec.strategy_type, state)
                if not ok:
                    continue
                inputs = derived_scoring_inputs(
                    features, spec, benchmark_return=features.number("roc_10"),
                    spread_bps=5.0)
                total = scorer.score(spec=spec, evaluation=ev, features=features,
                                     regime=state, context=context,
                                     inputs=inputs).total
                bar = strategy_minimum_score(spec.id, spec.strategy_type)
                scored.append((sid, total, -1.0 if bar is None else bar))

            qualifying = [(sid, t, b) for sid, t, b in scored if b < 0 or t >= b]
            subject = next((x for x in scored if x[0] == SUBJECT), None)
            if subject is None:
                totals["014_family_vetoed"] += 1
                continue

            # 4. Does 014 clear its own bar?
            if not any(sid == SUBJECT for sid, _, _ in qualifying):
                totals["014_below_own_score_bar"] += 1
                continue
            totals["014_qualifies"] += 1
            subject_scores.append(subject[1])

            # 5. Does it WIN the one-per-bar contest?
            winner = max(qualifying, key=lambda x: x[1])
            if winner[0] == SUBJECT:
                totals["014_WINS_SELECTION"] += 1
            else:
                totals["014_lost_selection"] += 1
                lost_to[winner[0]] += 1
                margins.append(winner[1] - subject[1])
                winner_scores.append(winner[1])

    print("  === FUNNEL, both pairs pooled ===")
    order = ["bars", "raw_200dma_long", "014_triggered",
             "014_regime_permits_nothing", "014_family_vetoed", "014_regime_ok",
             "014_below_own_score_bar", "014_qualifies",
             "014_WINS_SELECTION", "014_lost_selection"]
    for k in order:
        if k in totals:
            print(f"    {k:<32}{totals[k]:>8,}")
    print()
    if totals["014_lost_selection"]:
        print(f"  === WHO BEATS IT ({totals['014_lost_selection']:,} bars) ===")
        for sid, n in lost_to.most_common():
            print(f"    lost to {sid:<16}{n:>8,}  ({n/totals['014_lost_selection']:.1%})")
        print(f"\n    margin of defeat: median {statistics.median(margins):.1f} pts, "
              f"mean {statistics.fmean(margins):.1f}")
        print(f"    014's score when it qualified: median "
              f"{statistics.median(subject_scores):.1f}")
        print(f"    winner's score on those bars:   median "
              f"{statistics.median(winner_scores):.1f}")
    print()
    won = totals["014_WINS_SELECTION"]
    raw = totals["raw_200dma_long"]
    print(f"  raw 200DMA would be long on {raw:,} bars")
    print(f"  014 actually wins selection on {won:,} bars  "
          f"({won/raw:.2%} of them)" if raw else "")
    out = Path("validation/entry_funnel_014.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(
        {"totals": dict(totals), "lost_to": dict(lost_to),
         "median_margin": statistics.median(margins) if margins else None},
        indent=2))
    print(f"\n  written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
