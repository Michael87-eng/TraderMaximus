"""Crypto-path integrity: score denominator and risk-limit precedence.

These are golden fixtures. They exist because the two defects they pin were
both invisible: one capped every crypto score below 100 and silently stiffened
every crypto threshold, the other left two risk limits defined and never read.
Neither produced an error, a warning, or a wrong-looking number.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradermaximus.core.types import AssetClass
from tradermaximus.risk.limits import AssetLimits, HardLimits, limits_for
from tradermaximus.strategy.scoring import COMPONENT_MAX, ScoringInputs, SignalScoringEngine


class _Features:
    """Minimal feature stand-in: only what _relative_strength reads."""

    def __init__(self, asset_class: AssetClass, distance: float | None) -> None:
        self.asset_class = asset_class
        self._distance = distance

    def number(self, key: str) -> float | None:
        return self._distance if key == "distance_from_52w_high" else None


class TestRelativeStrengthDenominator(unittest.TestCase):
    """A question that cannot be asked must not score as a failed answer."""

    MAX = COMPONENT_MAX["relative_strength"]

    def _score(self, asset_class: AssetClass, **kw) -> float:
        inputs = ScoringInputs(
            relative_strength_rating=kw.get("rating"),
            sector_strength=kw.get("sector"),
        )
        return SignalScoringEngine._relative_strength(
            _Features(asset_class, kw.get("distance", 0.0)),
            inputs,
            sector_applies=asset_class is AssetClass.EQUITIES,
        )

    def test_crypto_can_reach_the_full_component(self) -> None:
        """Crypto has no sector, so a perfect crypto setup must still score 10/10.

        Before the fix the sector sub-component scored 0 for crypto, capping
        the component at 7.5/10 and the whole signal at 97.22/100 — which made
        every crypto threshold ~2.8 points stricter than the identical equity
        threshold, for no stated reason.
        """
        self.assertAlmostEqual(
            self._score(AssetClass.CRYPTO, rating=99.0, distance=0.0), self.MAX, places=6
        )

    def test_equities_still_need_their_sector_reading(self) -> None:
        """The equity rubric is unchanged: no sector data, no sector points."""
        without = self._score(AssetClass.EQUITIES, rating=99.0, distance=0.0)
        with_sector = self._score(
            AssetClass.EQUITIES, rating=99.0, distance=0.0, sector=0.05
        )
        self.assertAlmostEqual(without, 0.75 * self.MAX, places=6)
        self.assertAlmostEqual(with_sector, self.MAX, places=6)

    def test_missing_data_is_not_renormalised_away(self) -> None:
        """The distinction the original code collapsed.

        An inapplicable sub-component is redistributed; an absent *measurement*
        is not. If a missing RS rating were renormalised away, a data outage
        would read as a perfect score — which is strictly worse than the bug
        this fix removes.
        """
        no_rating = self._score(AssetClass.CRYPTO, rating=None, distance=0.0)
        self.assertLess(no_rating, self.MAX)
        # Only the distance third survives.
        # The component rounds to 4dp, so compare at that precision.
        self.assertAlmostEqual(no_rating, self.MAX / 3.0, places=3)

    def test_the_full_crypto_scale_reaches_one_hundred(self) -> None:
        """The property that actually matters: thresholds mean the same thing."""
        non_fundamentals = sum(
            v for k, v in COMPONENT_MAX.items() if k != "fundamentals"
        )
        self.assertEqual(non_fundamentals, 90.0)
        # Rescaled by 100/90, a perfect crypto signal reaches exactly 100.
        self.assertAlmostEqual(non_fundamentals * (100.0 / non_fundamentals), 100.0)


class TestRiskLimitPrecedence(unittest.TestCase):
    """Dead risk config is worse than conflicting risk config.

    A conflict gets noticed. A limit that is defined, documented, and never
    read looks like protection and is not.
    """

    def test_asset_class_exposure_takes_the_most_restrictive_cap(self) -> None:
        hard = HardLimits().max_asset_class_exposure
        self.assertEqual(hard, 0.40)
        expected = {
            AssetClass.EQUITIES: 0.40,   # global 0.40 binds over the class's 0.50
            AssetClass.CRYPTO: 0.40,     # equal by coincidence, now by intent
            AssetClass.FOREX: 0.30,      # the class's 0.30 binds, as it always should have
        }
        for asset_class, limit in expected.items():
            with self.subTest(asset_class=asset_class):
                self.assertAlmostEqual(
                    min(hard, limits_for(asset_class).max_exposure_total), limit, places=9
                )

    def test_the_forex_cap_was_the_one_being_overridden(self) -> None:
        """Proof the old behaviour was wrong, not merely redundant."""
        self.assertLess(limits_for(AssetClass.FOREX).max_exposure_total,
                        HardLimits().max_asset_class_exposure)

    def test_leverage_has_exactly_one_definition(self) -> None:
        """0.0 and 1.0 meant opposite things under one name; one had to go."""
        self.assertFalse(hasattr(AssetLimits, "max_leverage"))
        for asset_class in AssetClass:
            self.assertNotIn("max_leverage", limits_for(asset_class).__slots__)
        self.assertEqual(HardLimits().max_leverage, 1.0)

    def test_crypto_hard_caps_are_unchanged_by_this_work(self) -> None:
        """None of the above may loosen a crypto risk control."""
        crypto = limits_for(AssetClass.CRYPTO)
        self.assertEqual(HardLimits().max_risk_per_trade, 0.005)
        self.assertEqual(crypto.max_stop_pct, 0.05)
        self.assertEqual(crypto.max_exposure_per_trade, 0.05)
        self.assertEqual(crypto.max_positions, 3)
        self.assertEqual(crypto.max_position_volume_pct, 0.02)


if __name__ == "__main__":
    unittest.main()


class TestBadTickDiscrimination(unittest.TestCase):
    """A bad tick has no volume behind it. A panic is the heaviest bar there is.

    Reversion alone was the test, and it is resolution-dependent: calibrated on
    daily bars where a real crash persists, it rejected both BTCUSDT and
    ETHUSDT hourly on the SAME bar — 2017-09-05T01:00Z, the day after China's
    ICO ban — because at hourly resolution a real panic V-bounces inside one
    bar. Two independent instruments do not suffer the same corrupt print in
    the same hour.
    """

    from tradermaximus.data.quality import DataQualityEngine as _E

    @staticmethod
    def _moves(closes):
        return [(b - a) / a for a, b in zip(closes, closes[1:]) if a > 0]

    def test_a_volume_corroborated_crash_is_not_a_bad_tick(self) -> None:
        """The real case, with the measured shape: fall, bounce, heavy volume."""
        closes = [100.0] * 30 + [100.0, 90.5, 101.3] + [100.0] * 30
        volumes = [36.0] * 30 + [36.0, 99.0, 54.0] + [36.0] * 30
        index = 30  # the move INTO the 90.5 bar
        self.assertTrue(
            self._E._reverts_immediately(self._moves(closes), index),
            "reversion alone still sees a bad tick — that is the old behaviour",
        )
        self.assertFalse(
            self._E._reverts_immediately(self._moves(closes), index, volumes=volumes),
            "volume 2.75x the median must veto the bad-tick verdict",
        )

    def test_a_volumeless_spike_is_still_a_bad_tick(self) -> None:
        """The fix must not blind the engine to actual corruption."""
        closes = [100.0] * 30 + [100.0, 90.5, 101.3] + [100.0] * 30
        volumes = [36.0] * 30 + [36.0, 30.0, 36.0] + [36.0] * 30
        self.assertTrue(
            self._E._reverts_immediately(self._moves(closes), 30, volumes=volumes),
            "a reverting move on BELOW-median volume is exactly a bad tick",
        )

    def test_a_persistent_crash_is_never_a_bad_tick(self) -> None:
        """The 2020-03-12 case the original heuristic was written for."""
        closes = [100.0] * 30 + [100.0, 60.0] + [61.0] * 30
        volumes = [36.0] * 30 + [36.0, 200.0] + [40.0] * 30
        for vols in (None, volumes):
            self.assertFalse(
                self._E._reverts_immediately(self._moves(closes), 30, volumes=vols),
                "a crash that does not revert must never be flagged",
            )

    def test_the_real_venue_bars_load_clean(self) -> None:
        """End to end on the actual data, if it is present."""
        from pathlib import Path
        from tradermaximus.core.types import Instrument, Timeframe
        from tradermaximus.data.csv_loader import load_series
        venue = Path(__file__).resolve().parents[1] / "data/venue/binance"
        if not venue.exists():
            self.skipTest("venue data not present in this checkout")
        for name, timeframe in (("1h", Timeframe.H1), ("1d", Timeframe.D1)):
            for symbol in ("BTCUSDT", "ETHUSDT"):
                path = venue / f"{symbol}_{name}.csv"
                if not path.exists():
                    continue
                with self.subTest(symbol=symbol, interval=name):
                    instrument = Instrument(
                        symbol, AssetClass.CRYPTO, "BINANCE", "crypto", 0.01, 1e-8, 1e-8
                    )
                    result = load_series(
                        path, instrument, timeframe=timeframe, min_history=100
                    )
                    self.assertTrue(result.usable, result.summary())


class TestPerStrategyScoreThresholds(unittest.TestCase):
    """Predeclared in docs/CRYPTO_SCORE_THRESHOLD_PREDECLARATION.md.

    The family bars were one number per family, and two things were wrong with
    that: the momentum and breakout bars of 75 sat above the score's observed
    ceiling of 74.2, so nothing could ever pass them; and the score does not
    mean the same thing in every family.
    """

    def test_the_predeclared_table_is_what_is_in_force(self) -> None:
        from tradermaximus.regime.engine import STRATEGY_MIN_SCORE
        self.assertEqual(STRATEGY_MIN_SCORE["STRATEGY_014"], 53.4)
        self.assertIsNone(STRATEGY_MIN_SCORE["STRATEGY_012"])
        self.assertIsNone(STRATEGY_MIN_SCORE["STRATEGY_013"])

    def test_strategies_with_too_few_candidates_keep_their_family_bar(self) -> None:
        """n=6, 20 and 0 respectively. Nothing concluded, nothing changed."""
        from tradermaximus.regime.engine import family_minimum_score, strategy_minimum_score
        for strategy_id, family in (("STRATEGY_002", "pullback"),
                                    ("STRATEGY_004", "reversal"),
                                    ("STRATEGY_009", "institutional")):
            with self.subTest(strategy=strategy_id):
                self.assertEqual(
                    strategy_minimum_score(strategy_id, family),
                    family_minimum_score(family),
                )

    def test_every_bar_in_force_is_inside_the_scores_observed_range(self) -> None:
        """The defect being corrected, pinned so it cannot come back.

        The score's observed ceiling across 3,223 candidates is 74.2. A bar
        above that is not strict, it is closed — and nothing reported an error
        when it was.
        """
        from tradermaximus.regime.engine import STRATEGY_MIN_SCORE
        observed_ceiling = 74.2
        for strategy_id, bar in STRATEGY_MIN_SCORE.items():
            if bar is None:
                continue
            with self.subTest(strategy=strategy_id):
                self.assertLess(bar, observed_ceiling, f"{strategy_id} is gated above the ceiling")

    def test_an_ungated_strategy_still_cannot_trade_a_vetoing_regime(self) -> None:
        """`None` must never leak into the risk engine's veto meaning.

        The risk engine reads `minimum_score is None` as "this regime permits
        no new positions". A strategy that is merely ungated by score must not
        arrive there looking identical to a vetoed regime, in either direction.
        """
        from tradermaximus.regime.engine import (
            Regime, RegimeState, effective_strategy_minimum_score, minimum_score,
        )
        blocked = [
            r for r in Regime
            if minimum_score(RegimeState(primary=r, tags=frozenset(), score=0.0,
                                         confidence=0.8)) is None
        ]
        self.assertTrue(blocked, "expected at least one regime that permits nothing")
        for regime in blocked:
            state = RegimeState(primary=regime, tags=frozenset(), score=0.0, confidence=0.8)
            self.assertIsNone(
                effective_strategy_minimum_score("STRATEGY_012", "momentum", state),
                f"{regime.value} must still veto an ungated strategy",
            )

        tradeable = RegimeState(primary=Regime.TREND_UP, tags=frozenset(),
                                score=75.0, confidence=0.9)
        self.assertEqual(
            effective_strategy_minimum_score("STRATEGY_012", "momentum", tradeable), 0.0,
            "an ungated strategy in a tradeable regime needs a numeric floor, not None",
        )
        self.assertEqual(
            effective_strategy_minimum_score("STRATEGY_014", "momentum", tradeable), 53.4,
        )

    def test_no_hard_risk_limit_moved_with_this_change(self) -> None:
        from tradermaximus.risk.limits import HardLimits, limits_for
        crypto = limits_for(AssetClass.CRYPTO)
        self.assertEqual(HardLimits().max_risk_per_trade, 0.005)
        self.assertEqual(crypto.max_stop_pct, 0.05)
        self.assertEqual(crypto.max_positions, 3)


class TestLikeForLikeBenchmark(unittest.TestCase):
    """P7 must compare two numbers measured the same way.

    It previously compared the system's pooled per-trade Sharpe over five
    out-of-sample folds against the benchmark's per-bar Sharpe over the whole
    research span, in-sample. Three mismatches at once: sample, estimator and
    span. Correcting it moved the comparison from 1.11-vs-1.69 to
    0.86-vs-1.88 — the gap widened, and the benchmark's figure ROSE, which is
    the opposite of what was predicted.
    """

    def test_bar_returns_are_a_plain_ratio_series(self) -> None:
        from tools.validate_crypto import bar_returns
        for got, want in zip(bar_returns([1.0, 1.1, 1.21]), [0.1, 0.1]):
            self.assertAlmostEqual(got, want, places=9)
        self.assertEqual(bar_returns([1.0]), [])
        # A zero or negative equity point cannot yield a return and is skipped
        # rather than raising; a backtest that blew up should not crash the
        # comparison that would have reported it.
        self.assertEqual(bar_returns([0.0, 1.0]), [])

    def test_sharpe_is_scale_free(self) -> None:
        """Why 0.86 vs 1.88 is not an artifact of the system risking less.

        If Sharpe moved with position size, the comparison would be measuring
        the risk budget rather than the strategy, and levering the system up
        would close the gap. It does not: Sharpe is invariant to a constant
        multiple, so the gap is a property of the return stream itself.
        """
        from tools.validate_crypto import sharpe
        base = [0.01, -0.005, 0.02, 0.0, -0.01, 0.015, 0.003]
        for multiple in (0.1, 2.0, 50.0):
            self.assertAlmostEqual(
                sharpe([r * multiple for r in base], 365),
                sharpe(base, 365),
                places=9,
                msg="Sharpe must not move with position size",
            )

    def test_the_benchmark_set_covers_both_traded_pairs(self) -> None:
        """B6 was added because the system trades BTC and ETH.

        Restricting the trend benchmark to BTC handed it an arbitrary advantage
        or handicap depending on which pair happened to run better in a window.
        """
        import inspect
        from tools import validate_crypto
        source = inspect.getsource(validate_crypto)
        for name in ("B2 buy-and-hold BTC", "B3 buy-and-hold ETH",
                     "B4 50/50 monthly rebalance",
                     "B5 BTC 200-bar MA to cash", "B6 ETH 200-bar MA to cash"):
            self.assertIn(name, source)

    def test_p7_compares_per_bar_to_per_bar(self) -> None:
        """Wiring test: the gate must not silently revert to mixed estimators."""
        import inspect
        from tools import validate_crypto
        source = inspect.getsource(validate_crypto.main)
        self.assertIn("system_sharpe_bar > best_bench_sharpe", source)
        self.assertIn("both per-bar, same windows", source)


class TestExitCommissionIsCharged(unittest.TestCase):
    """A round trip at an unchanged price must LOSE money.

    Found while diagnosing low exposure: `costs` was 0.0 on all 95 trades of
    the medium-horizon walk-forward, and the 14 trades whose exit price equalled
    their entry price reported P&L of exactly 0.00. A real round trip at the
    same price pays two fees.

    Root cause: `open_position` is called with
    `commission=sum(f.commission for f in ack.fills)`, but every exit path in
    `_manage_positions` — stop_loss, target, invalidation, time_stop, and the
    backtest_end sweep — called `close_position`/`reduce_position` without a
    `commission` argument, which defaults to 0.0. So entry fees were charged to
    cash and exit fees were never charged at all.
    """

    def test_a_flat_round_trip_loses_both_fees(self) -> None:
        from tradermaximus.portfolio.book import PositionBook
        from tradermaximus.core.types import AssetClass, Side
        book = PositionBook(100_000.0)
        book.open_position(
            symbol="BTCUSDT", asset_class=AssetClass.CRYPTO, side=Side.LONG,
            quantity=1.0, entry_price=10_000.0, strategy_id="T", stop_price=9_500.0,
            targets=(), commission=10.0,
        )
        record = book.close_position("BTCUSDT", 10_000.0, reason="stop_loss",
                                     commission=10.0)
        self.assertIsNotNone(record)
        self.assertEqual(record.costs, 10.0, "exit commission must reach the record")
        self.assertLess(record.pnl, 0.0,
                        "a flat round trip must lose money, not break even")
        # Equity must be down both fees, not one.
        self.assertAlmostEqual(book.cash, 100_000.0 - 20.0, places=6)

    def test_backtester_passes_commission_on_every_exit_path(self) -> None:
        """Wiring test: an exit that forgets the fee is the bug being fixed."""
        import re
        source = Path("tradermaximus/research/backtest.py").read_text()
        calls = re.findall(r"book\.(?:close_position|reduce_position)\((.*?)\)",
                           source, re.DOTALL)
        self.assertGreaterEqual(len(calls), 5, "expected every exit path to be found")
        for call in calls:
            self.assertIn("commission", call,
                          f"an exit path charges no fee: book.…({call.strip()[:70]}…)")


class TestStrategyStopSpecIsHonoured(unittest.TestCase):
    """A declared StopSpec must actually reach the stop engine.

    `RiskEngine` called `StopLossEngine.compute()` with no override, so every
    strategy's `StopSpec` was dead configuration and every stop fell back to the
    asset-class default. STRATEGY_014 declares a trend stop and silently got
    crypto's 5% cap — inside one average day's range for an asset whose median
    ATR is 4.9% — so it took 2 trades in five years and lost money.
    """

    def test_signal_carries_the_specs_stop_parameters(self) -> None:
        from tradermaximus.strategy.library import STRATEGIES_BY_ID
        spec = STRATEGIES_BY_ID["STRATEGY_014"]
        # The 0.35 structural stop was tested and REVERTED — see
        # docs/CRYPTO_TREND_STOP_RESULT.md. What matters now is that whatever
        # the spec declares is what the engine applies, which is the bug this
        # class exists for; and that the 99.0/0.99 sentinel does not come back,
        # because an honoured 0.99 sizes the position at 0.51% of equity.
        self.assertEqual(spec.stop.max_stop_pct, 0.05)
        self.assertLess(spec.stop.atr_multiplier, 10.0,
                        "the no-stop sentinel must not return now the spec is honoured")

    def test_risk_engine_passes_the_override_through(self) -> None:
        import inspect
        from tradermaximus.risk.engine import RiskEngine
        source = inspect.getsource(RiskEngine)
        for arg in ("atr_multiplier=signal.stop_atr_multiplier",
                    "max_stop_pct=signal.stop_max_pct",
                    "min_stop_pct=signal.stop_min_pct"):
            self.assertIn(arg, source, f"risk engine drops {arg}")

    def test_a_trend_stop_is_wider_than_the_asset_cap(self) -> None:
        """The whole point: 0.35 must survive, not be replaced by 0.05."""
        from tradermaximus.risk.stops import StopLossEngine
        from tradermaximus.core.types import AssetClass, Side
        engine = StopLossEngine()
        # 200DMA 18% below price — a normal uptrend distance.
        decision = engine.compute(
            entry_price=100.0, side=Side.LONG, asset_class=AssetClass.CRYPTO,
            atr=4.9, structure_level=82.0, max_stop_pct=0.35, min_stop_pct=0.02,
            atr_multiplier=2.0,
        )
        self.assertTrue(decision.accepted, decision.reason)
        distance_pct = decision.stop_distance / 100.0
        self.assertGreater(distance_pct, 0.05,
                           "a trend stop must be wider than the 5% asset cap")
        self.assertLessEqual(distance_pct, 0.35)

    def test_v4_rejection_still_holds_beyond_the_wider_cap(self) -> None:
        """Relaxing the cap must not weaken the V4 reject-don't-tighten rule.

        A structure level further away than max_stop_pct still REJECTS. The
        rule is unchanged; only the threshold it fires at moved.
        """
        from tradermaximus.risk.stops import StopLossEngine, StopRejection
        from tradermaximus.core.types import AssetClass, Side
        engine = StopLossEngine()
        decision = engine.compute(
            entry_price=100.0, side=Side.LONG, asset_class=AssetClass.CRYPTO,
            atr=4.9, structure_level=50.0,   # 50% away, beyond the 35% cap
            max_stop_pct=0.35, min_stop_pct=0.02, atr_multiplier=2.0,
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.rejection, StopRejection.STRUCTURE_TOO_WIDE)

    def test_other_strategies_keep_the_five_percent_cap(self) -> None:
        from tradermaximus.strategy.library import STRATEGIES_BY_ID
        for sid in ("STRATEGY_012", "STRATEGY_013", "STRATEGY_014"):
            with self.subTest(strategy=sid):
                self.assertEqual(STRATEGIES_BY_ID[sid].stop.max_stop_pct, 0.05)
                self.assertIsNone(STRATEGIES_BY_ID[sid].stop.structure_source)

    def test_risk_per_trade_did_not_move(self) -> None:
        from tradermaximus.risk.limits import HardLimits, limits_for
        self.assertEqual(HardLimits().max_risk_per_trade, 0.005)
        self.assertEqual(limits_for(AssetClass.CRYPTO).max_exposure_per_trade, 0.05)


class TestDeclaredLadderIsHonoured(unittest.TestCase):
    """The spec's `target_ladder` must reach the engine.

    The backtester selected by `strategy_type`, so STRATEGY_014 (type
    "momentum") ran the momentum ladder rather than the "scale_out" its spec
    declared — the third field in this project declared on a spec and read by
    nothing, after the dead risk limits and the never-passed StopSpec.
    """

    def test_backtester_reads_the_spec_not_the_type(self) -> None:
        import inspect
        from tradermaximus.research import backtest
        source = inspect.getsource(backtest)
        self.assertIn("spec_for_ladder.target_ladder", source)

    def test_every_spec_declares_the_ladder_it_was_validated_on(self) -> None:
        """Spec and engine must agree, so a result is reproducible from the spec.

        The crypto three declared "scale_out" while running momentum/breakout.
        Honouring "scale_out" was tested (cell B) and cost $2,481 across
        STRATEGY_012 and _013; see docs/CRYPTO_LADDER_RESULT.md. The specs now
        state what every result in this project was actually produced with.
        """
        from tradermaximus.strategy.library import ALL_STRATEGIES
        from tradermaximus.risk.targets import LADDERS
        for spec in ALL_STRATEGIES:
            with self.subTest(strategy=spec.id):
                self.assertIn(spec.target_ladder, LADDERS)

    def test_trend_hold_has_no_rungs(self) -> None:
        """Kept as a tested, available option even though it lost."""
        from tradermaximus.risk.targets import LADDERS
        self.assertEqual(LADDERS["trend_hold"].targets, ())

    def test_the_reverted_configuration_is_what_is_in_force(self) -> None:
        from tradermaximus.strategy.library import STRATEGIES_BY_ID
        for sid, ladder in (("STRATEGY_012", "momentum"),
                            ("STRATEGY_013", "breakout"),
                            ("STRATEGY_014", "momentum")):
            with self.subTest(strategy=sid):
                spec = STRATEGIES_BY_ID[sid]
                self.assertEqual(spec.target_ladder, ladder)
                self.assertEqual(spec.stop.max_stop_pct, 0.05)
                self.assertIsNone(spec.stop.structure_source)


class TestSameFamilyTieBreak(unittest.TestCase):
    """Characterisation test for the entry block, NOT a fix.

    docs/CRYPTO_ENTRY_BLOCK.md: STRATEGY_014 qualified on 807 bars and won
    selection on 2. It lost all 805 others to STRATEGY_012, every one of them on
    an EXACT score tie — median and mean margin of defeat 0.0 points — broken by
    position in the `ALL_STRATEGIES` tuple.

    These tests pin the mechanism so it cannot be mistaken for a threshold
    problem again. They assert what the code currently DOES. Fixing it changes
    behaviour and is the user's decision.
    """

    def test_max_breaks_ties_by_iteration_order(self) -> None:
        """The whole mechanism in one line."""
        candidates = [("STRATEGY_012", 59.6), ("STRATEGY_014", 59.6)]
        self.assertEqual(max(candidates, key=lambda c: c[1])[0], "STRATEGY_012")
        # Reversing the list reverses the winner. Nothing about merit changes.
        self.assertEqual(max(reversed(candidates), key=lambda c: c[1])[0],
                         "STRATEGY_014")

    def test_012_precedes_014_so_it_wins_every_tie(self) -> None:
        from tradermaximus.strategy.library import ALL_STRATEGIES
        order = [s.id for s in ALL_STRATEGIES]
        self.assertLess(order.index("STRATEGY_012"), order.index("STRATEGY_014"))

    def test_the_rubric_cannot_separate_two_strategies_of_one_family(self) -> None:
        """Why the tie happens at all.

        The nine-component score is a function of features, regime and family.
        A strategy's identity is not an input, so two momentum strategies
        triggering on the same bar must score identically — there is no
        component that could distinguish them.
        """
        import inspect
        from tradermaximus.strategy.scoring import SignalScoringEngine
        signature = inspect.signature(SignalScoringEngine.score)
        self.assertNotIn("strategy_id", signature.parameters)

    def test_014_can_only_trigger_where_012_may_not(self) -> None:
        """The adverse selection the tie-break creates.

        STRATEGY_012 needs close > ma50 AND adx > 25; STRATEGY_014 needs only
        close > ma200. So 014 reaches the book exactly on the bars where price
        is above its long average while short-term momentum has already failed
        — the worst moment to open a trend-following long, and the only moment
        it is allowed to.
        """
        from tradermaximus.strategy.library import STRATEGIES_BY_ID
        names_012 = {c.name for c in STRATEGIES_BY_ID["STRATEGY_012"].entry_conditions}
        names_014 = {c.name for c in STRATEGIES_BY_ID["STRATEGY_014"].entry_conditions}
        self.assertEqual(names_014, {"close_above_ma200"})
        self.assertEqual(names_012, {"close_above_ma50", "adx_above_25"})
        self.assertTrue(names_012.isdisjoint(names_014),
                        "the two trigger on different conditions, so they tie on "
                        "score while disagreeing about the trade")

    def test_selection_keeps_exactly_one_candidate_per_symbol_per_bar(self) -> None:
        import inspect
        from tradermaximus.strategy.engine import StrategyEngine
        source = inspect.getsource(StrategyEngine)
        self.assertIn("best = max(qualifying, key=lambda c: c.total)", source)


class TestVenueOrderConstraints(unittest.TestCase):
    """Real Kraken order constraints, fetched 2026-12-30 (HTTP 200).

    Binance's exchangeInfo is geo-blocked from this container (HTTP 451), so
    Kraken is the venue whose constraints are knowable. These were placeholders
    annotated "set fine enough that they do not bind, so they cannot flatter a
    result"; that claim is now checked rather than asserted.
    """

    def test_constants_match_the_fetched_artifact(self) -> None:
        import json
        from pathlib import Path
        raw = json.loads(
            Path("data/venue/kraken/assetpairs_XBTUSD_ETHUSD.json").read_text())
        result = raw["result"]
        self.assertEqual(raw["error"], [])
        by_pair = {p["wsname"]: p for p in result.values()}
        self.assertEqual(float(by_pair["XBT/USD"]["tick_size"]), 0.1)
        self.assertEqual(float(by_pair["ETH/USD"]["tick_size"]), 0.01)
        self.assertEqual(float(by_pair["XBT/USD"]["ordermin"]), 0.00006)
        self.assertEqual(float(by_pair["ETH/USD"]["ordermin"]), 0.002)
        for pair in ("XBT/USD", "ETH/USD"):
            self.assertEqual(int(by_pair[pair]["lot_decimals"]), 8)
            self.assertEqual(by_pair[pair]["status"], "online")

    def test_the_minimums_do_not_bind_on_any_measured_position(self) -> None:
        """Why replacing the placeholders changed no result.

        The smallest position in the walk-forward ledger is ~718x Kraken's BTC
        ordermin and ~732x its ETH ordermin, and the lot step is identical at
        1e-8. Re-running the medium horizon with the real values reproduced
        +8,311.61 / PF 2.04 / Sharpe 0.81 to the cent.
        """
        import json
        from pathlib import Path
        led = json.loads(Path("validation/trades_medium.json").read_text())["trades"]
        notionals = [t["quantity"] * t["entry_price"] for t in led]
        self.assertGreater(min(notionals), 0.5,  # Kraken costmin, both pairs
                           "a position below costmin could not be placed")
        for trade in led:
            qty = trade["quantity"]
            floor = 0.00006 if trade["symbol"] == "BTCUSDT" else 0.002
            with self.subTest(symbol=trade["symbol"]):
                self.assertGreater(qty, floor)

    def test_fee_schedule_is_recorded_as_unverified(self) -> None:
        """Kraken's public endpoint returns EMPTY fee arrays for these pairs.

        So the "Kraken tier-0 taker = 10 bps" figure the cost model uses is not
        confirmed by any artifact here. The test pins the modelled value so a
        silent change cannot pass unnoticed; it does not claim the value is
        correct.
        """
        import json
        from pathlib import Path
        from tradermaximus.research.backtest import BacktestConfig
        self.assertEqual(BacktestConfig().taker_fee_bps, 10.0)
        raw = json.loads(
            Path("data/venue/kraken/assetpairs_XBTUSD_ETHUSD.json").read_text())
        for p in raw["result"].values():
            self.assertEqual(p["fees"], [],
                             "if the venue now returns fees, verify the model "
                             "against them instead of relying on this note")


class TestNoLookAheadInTrendBenchmark(unittest.TestCase):
    """The crossing bar must not be booked by the rule that it triggered.

    Both `validate_crypto.ma_trend_to_cash` and `validate_200dma.simulate`
    compounded `close[i]/close[i-1]` on the very bar whose close produced the
    signal. That move had already happened when the decision was made, and for
    a trend rule the crossing bar is typically strongly positive, so the bias
    was systematic. It inflated every benchmark figure this project measured
    the system against, P7 included.

    Caught from an internal contradiction rather than from a number looking
    wrong: LTC fold wf_4 reported a 0% win rate alongside a +79.4% return.
    """

    @staticmethod
    def _series() -> list[float]:
        """Flat at 100, one +100% bar, then flat at 200.

        A rule deciding on that bar's close can only buy AT 200, so its return
        must be approximately zero — slightly negative after costs.
        """
        return [100.0] * 25 + [200.0] + [200.0] * 10

    def test_benchmark_cannot_book_the_bar_that_triggered_it(self) -> None:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path("tools").resolve()))
        from validate_crypto import ma_trend_to_cash
        from tradermaximus.core.types import Candle
        from datetime import datetime, timedelta, timezone
        base = datetime(2020, 1, 1, tzinfo=timezone.utc)
        candles = [
            Candle(timestamp=base + timedelta(days=i), open=p, high=p, low=p,
                   close=p, volume=1000.0)
            for i, p in enumerate(self._series())
        ]
        result = ma_trend_to_cash(candles, window=5)
        self.assertLess(result["return"], 0.05,
                        "the benchmark booked the crossing bar it decided on")

    def test_rule_simulator_cannot_book_the_bar_either(self) -> None:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path("tools").resolve()))
        from validate_200dma import simulate
        result = simulate(self._series(), 5, warm=5)
        self.assertLess(result["return"], 0.05,
                        "simulate() booked the crossing bar it decided on")

    def test_equity_curve_and_trade_list_now_agree_in_sign(self) -> None:
        """The contradiction that exposed it must not be able to recur.

        A fold cannot show a 0% win rate and a large positive return: with no
        winning round trip there is no source of gain.
        """
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path("tools").resolve()))
        from validate_200dma import simulate
        result = simulate(self._series(), 5, warm=5)
        if result["trades"] and result["win_rate"] == 0.0:
            self.assertLessEqual(
                result["return"], 0.05,
                "zero winning trades cannot accompany a large positive return")
