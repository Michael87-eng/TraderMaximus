"""Does the signal score predict trade outcomes? (the filter-or-confound test)

The architecture question this project kept arriving at: the nine-component
score rejects setups below a family bar, and nothing has ever checked whether
the setups it rejects actually do worse than the ones it accepts. If they do,
the score is a filter doing real work and the thin trade count is the price of
selectivity. If they do not, the score is a confound and removing it from the
authorisation path costs nothing.

Method
------
For every bar where a strategy's entry conditions trigger AND the regime
permits the family, the candidate's score is computed and then the trade is
simulated **regardless of that score**. That counterfactual is the whole point:
the accepted cohort is observable in any backtest, the rejected cohort is not.

Each candidate is simulated as a standalone single position, so the result
measures the score's relationship to *that setup's* outcome rather than to
portfolio interaction:

* entry at the NEXT bar's open (never the close that produced the signal),
* the stop from the real `StopLossEngine`, checked against each bar's low,
* targets from the real `LADDERS` ladder for the spec's family,
* exit on the spec's own `invalidation_conditions`, via `check_invalidation`,
* a time stop at the spec's `max_holding_days`,
* fees and spread charged on entry and exit.

Everything above comes from the production objects, not from reimplementations
here. An earlier tool in this project reimplemented one line of the stop rules
and moved its own headline number 8.6x; that is the mistake this note exists to
prevent being repeated.

Outcome is the trade's net return on notional, so it is comparable across
pairs and price levels. Reported by score bucket, with a Spearman rank
correlation between score and outcome, and a bootstrap interval on the
accepted-minus-rejected difference.

Run:  python tools/score_filter_test.py
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradermaximus.core.types import AssetClass, Instrument, Side, Timeframe
from tradermaximus.data.csv_loader import load_series
from tradermaximus.indicators.engine import FeatureEngine
from tradermaximus.regime.engine import (
    MarketContext,
    RegimeEngine,
    family_minimum_score,
    is_strategy_type_allowed,
    minimum_score,
)
from tradermaximus.research.backtest import derived_scoring_inputs
from tradermaximus.risk.stops import StopLossEngine
from tradermaximus.risk.targets import LADDERS
from tradermaximus.strategy.library import ALL_STRATEGIES
from tradermaximus.strategy.scoring import SignalScoringEngine
from tradermaximus.strategy.spec import EvalContext, Fundamentals, StrategySpec

FEE_BPS, SPREAD_BPS = 10.0, 2.0
VENUE = Path("data/venue/binance")
PAIRS = ("BTCUSDT", "ETHUSDT")
DEFAULT_HOLD = 42          # bars, when a spec declares none


@dataclass(frozen=True, slots=True)
class Candidate:
    strategy_id: str
    family: str
    pair: str
    bar: int
    date: str
    score: float
    required: float
    regime: str
    net_return: float
    r_multiple: float
    exit_reason: str
    held_bars: int

    @property
    def accepted(self) -> bool:
        return self.score >= self.required


def simulate(series, start: int, spec: StrategySpec, stop_price: float,
             stop_distance: float, engine: FeatureEngine) -> tuple[float, str, int]:
    """Simulate one standalone trade from `start` (the signal bar).

    Returns (net return on notional, exit reason, bars held).
    """
    candles = series.candles
    if start + 1 >= len(candles):
        return 0.0, "no_next_bar", 0
    entry = candles[start + 1].open
    if entry <= 0:
        return 0.0, "bad_entry", 0

    cost = (FEE_BPS + SPREAD_BPS) / 10_000.0
    ladder = LADDERS.get(spec.target_ladder)
    targets = list(ladder.prices(entry, spec.side)) if ladder else []
    limit = spec.max_holding_days or DEFAULT_HOLD

    realised = 0.0        # fraction of the position already closed out, weighted
    remaining = 1.0
    for offset in range(1, limit + 1):
        index = start + 1 + offset
        if index >= len(candles):
            break
        bar = candles[index]

        # 1. Stop, against the bar extreme, filled at the gap if it gapped.
        breached = (bar.low <= stop_price if spec.side is Side.LONG
                    else bar.high >= stop_price)
        if breached:
            fill = (min(stop_price, bar.open) if spec.side is Side.LONG
                    else max(stop_price, bar.open))
            move = (fill / entry - 1.0) * spec.side.sign
            realised += remaining * (move - 2 * cost)
            return realised, "stop_loss", offset

        # 2. Targets, scaled out at the rung price.
        still_open = []
        for price, fraction in targets:
            hit = (bar.high >= price if spec.side is Side.LONG else bar.low <= price)
            if hit and remaining > 0:
                take = min(remaining, fraction)
                move = (price / entry - 1.0) * spec.side.sign
                realised += take * (move - 2 * cost)
                remaining -= take
            else:
                still_open.append((price, fraction))
        targets = still_open
        if remaining <= 1e-9:
            return realised, "target", offset

        # 3. The strategy's own invalidation rule.
        if spec.invalidation_conditions:
            visible = series.slice_until(bar.timestamp).tail(400)
            if len(visible) >= 20:
                features = engine.compute(visible, detect_bases=False)
                if spec.check_invalidation(EvalContext(features=features,
                                                       fundamentals=Fundamentals())):
                    move = (bar.close / entry - 1.0) * spec.side.sign
                    realised += remaining * (move - 2 * cost)
                    return realised, "invalidated", offset

    # 4. Time stop, or the series ran out.
    last = candles[min(start + 1 + limit, len(candles) - 1)]
    move = (last.close / entry - 1.0) * spec.side.sign
    realised += remaining * (move - 2 * cost)
    return realised, "time_stop", limit


def collect(spec: StrategySpec, pair: str, warmup: int) -> list[Candidate]:
    instrument = Instrument(pair, AssetClass.CRYPTO, "BINANCE", "crypto", 0.01, 1e-8, 1e-8)
    result = load_series(VENUE / f"{pair}_1d.csv", instrument,
                         timeframe=Timeframe.D1, min_history=100)
    if not result.usable:
        raise SystemExit(f"{pair}: {result.summary()}")
    series = result.series

    engine, regimes = FeatureEngine(), RegimeEngine()
    scorer, stops = SignalScoringEngine(), StopLossEngine()
    out: list[Candidate] = []

    for index in range(warmup, len(series) - 2):
        now = series.timestamps[index]
        visible = series.slice_until(now).tail(400)
        if len(visible) < warmup:
            continue
        features = engine.compute(visible)
        state = regimes.classify(
            features,
            MarketContext(breadth_index=0.5, new_highs_ratio=0.55, correlation_change=0.15),
            benchmark_closes=visible.closes,
        )
        if not state.is_tradeable or minimum_score(state) is None:
            continue
        allowed, _ = is_strategy_type_allowed(spec.strategy_type, state)
        if not allowed:
            continue

        context = EvalContext(features=features, fundamentals=Fundamentals())
        evaluation = spec.evaluate(context)
        if not evaluation.triggered:
            continue

        inputs = derived_scoring_inputs(
            features, spec, benchmark_return=features.number("roc_10"), spread_bps=5.0
        )
        score = scorer.score(spec=spec, evaluation=evaluation, features=features,
                             regime=state, context=context, inputs=inputs)

        decision = stops.compute(
            entry_price=features.close, side=spec.side, asset_class=AssetClass.CRYPTO,
            atr=features.number("atr_14"),
            structure_level=spec.structure_level(features),
            volatility_percentile=features.number("volatility_percentile"),
            atr_multiplier=spec.stop.atr_multiplier,
            max_stop_pct=spec.stop.max_stop_pct,
        )
        if not decision.accepted or not decision.stop_price or not decision.stop_distance:
            continue

        net, reason, held = simulate(series, index, spec, decision.stop_price,
                                     decision.stop_distance, engine)
        entry_price = series.candles[index + 1].open
        r = (net * entry_price / decision.stop_distance) if decision.stop_distance else 0.0
        out.append(Candidate(
            spec.id, spec.strategy_type, pair, index, str(now.date()),
            score.total, family_minimum_score(spec.strategy_type),
            state.primary.value, net, r, reason, held,
        ))
    return out


def spearman(xs: list[float], ys: list[float]) -> float:
    """Rank correlation, ties averaged."""
    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            mean_rank = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                out[order[k]] = mean_rank
            i = j + 1
        return out

    if len(xs) < 3:
        return float("nan")
    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def boot_diff(a: list[float], b: list[float], sims: int = 5_000, seed: int = 7) -> tuple[float, float]:
    """Percentile interval on mean(a) - mean(b)."""
    if len(a) < 5 or len(b) < 5:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    diffs = []
    for _ in range(sims):
        ra = statistics.fmean(a[rng.randrange(len(a))] for _ in range(len(a)))
        rb = statistics.fmean(b[rng.randrange(len(b))] for _ in range(len(b)))
        diffs.append(ra - rb)
    diffs.sort()
    return diffs[int(0.025 * sims)], diffs[int(0.975 * sims)]


def stats(rows: list[Candidate]) -> dict:
    if not rows:
        return {"n": 0}
    rets = [c.net_return for c in rows]
    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    gp, gl = sum(wins), -sum(losses)
    return {
        "n": len(rows),
        "mean": statistics.fmean(rets),
        "median": statistics.median(rets),
        "win_rate": len(wins) / len(rets),
        "pf": (gp / gl) if gl > 0 else (float("inf") if gp > 0 else 0.0),
        "mean_r": statistics.fmean(c.r_multiple for c in rows),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--warmup", type=int, default=300)
    ap.add_argument("--json-out", type=Path,
                    default=Path("validation/score_filter_test.json"))
    args = ap.parse_args()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                            text=True).stdout.strip()

    print("SCORE FILTER TEST — does the signal score predict trade outcomes?")
    print(f"commit {commit}")
    print(f"costs {FEE_BPS}bps fee + {SPREAD_BPS}bps spread per side, charged both ways\n")

    specs = [s for s in ALL_STRATEGIES if AssetClass.CRYPTO in s.asset_classes]
    rows: list[Candidate] = []
    for spec in specs:
        for pair in PAIRS:
            found = collect(spec, pair, args.warmup)
            rows.extend(found)
            print(f"  {spec.id} {pair}: {len(found):>5} scored candidates")
    print(f"\n  total: {len(rows):,} candidates "
          f"(entry triggered AND regime permitted AND stop placeable)")
    if len(rows) < 30:
        print("\n  INSUFFICIENT EVIDENCE: too few candidates to test the score.")
        return 0

    accepted = [c for c in rows if c.accepted]
    rejected = [c for c in rows if not c.accepted]
    print(f"  the score would ACCEPT {len(accepted):,} and REJECT {len(rejected):,}")

    # -- score buckets ----------------------------------------------------
    print(f"\n  BY SCORE BUCKET")
    print(f"  {'bucket':12}{'n':>7}{'mean ret':>11}{'median':>10}{'win rate':>10}"
          f"{'PF':>8}{'mean R':>9}")
    edges = [0, 40, 50, 60, 70, 75, 80, 101]
    bucket_means: list[tuple[float, float]] = []
    for lo, hi in zip(edges, edges[1:]):
        band = [c for c in rows if lo <= c.score < hi]
        if not band:
            continue
        s = stats(band)
        pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
        print(f"  {f'{lo}-{hi-1}':12}{s['n']:>7}{s['mean']:>11.2%}{s['median']:>10.2%}"
              f"{s['win_rate']:>10.1%}{pf:>8}{s['mean_r']:>9.2f}")
        bucket_means.append(((lo + hi) / 2.0, s["mean"]))

    # -- accepted vs rejected ---------------------------------------------
    print(f"\n  ACCEPTED vs REJECTED (each against its own family bar)")
    print(f"  {'cohort':12}{'n':>7}{'mean ret':>11}{'median':>10}{'win rate':>10}"
          f"{'PF':>8}{'mean R':>9}")
    for label, cohort in (("accepted", accepted), ("rejected", rejected)):
        if not cohort:
            print(f"  {label:12}{0:>7}   (none)")
            continue
        s = stats(cohort)
        pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
        print(f"  {label:12}{s['n']:>7}{s['mean']:>11.2%}{s['median']:>10.2%}"
              f"{s['win_rate']:>10.1%}{pf:>8}{s['mean_r']:>9.2f}")

    rho = spearman([c.score for c in rows], [c.net_return for c in rows])
    print(f"\n  Spearman rank correlation, score vs net return: {rho:+.4f}")
    if accepted and rejected:
        lo, hi = boot_diff([c.net_return for c in accepted],
                           [c.net_return for c in rejected])
        diff = statistics.fmean(c.net_return for c in accepted) - \
               statistics.fmean(c.net_return for c in rejected)
        if lo == lo:
            print(f"  accepted minus rejected: {diff:+.2%}  "
                  f"95% CI [{lo:+.2%}, {hi:+.2%}]")
            straddles = lo <= 0 <= hi
            print(f"  interval {'STRADDLES' if straddles else 'excludes'} zero")

    # -- per strategy ------------------------------------------------------
    print(f"\n  BY STRATEGY")
    print(f"  {'strategy':14}{'n':>6}{'acc':>6}{'rej':>6}"
          f"{'mean acc':>11}{'mean rej':>11}{'rho':>9}")
    for spec in specs:
        band = [c for c in rows if c.strategy_id == spec.id]
        if not band:
            continue
        a = [c for c in band if c.accepted]
        r = [c for c in band if not c.accepted]
        ma = statistics.fmean(c.net_return for c in a) if a else float("nan")
        mr = statistics.fmean(c.net_return for c in r) if r else float("nan")
        rr = spearman([c.score for c in band], [c.net_return for c in band])
        print(f"  {spec.id:14}{len(band):>6}{len(a):>6}{len(r):>6}"
              f"{ma:>11.2%}{mr:>11.2%}{rr:>+9.3f}")

    # -- verdict -----------------------------------------------------------
    monotonic = all(b >= a for (_, a), (_, b) in zip(bucket_means, bucket_means[1:]))
    print(f"\n  score buckets monotonically improving: {monotonic}")

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps({
        "commit": commit,
        "candidates": len(rows),
        "accepted": len(accepted),
        "rejected": len(rejected),
        "spearman": rho,
        "buckets": [{"mid": m, "mean_return": v} for m, v in bucket_means],
        "rows": [
            {f: getattr(c, f) for f in c.__slots__} for c in rows
        ],
    }, indent=2, default=str))
    print(f"\n  written: {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
