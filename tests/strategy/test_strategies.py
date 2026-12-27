"""Exemples calculables à la main pour les trois familles de stratégies."""

import pandas as pd
import pytest

from crypto_backtest.data import MarketData
from crypto_backtest.exceptions import ConfigError, MissingDataError
from crypto_backtest.strategy import StrategyFactory
from crypto_backtest.strategy.constraints import Constraint


@pytest.fixture
def snapshot():
    dates = pd.date_range("2026-01-01", periods=3)
    # A réalise +10 % puis -10 %, B réalise +20 % puis -20 %.
    prices = pd.DataFrame({"A": [100, 110, 99], "B": [100, 120, 96]}, index=dates)
    caps = pd.DataFrame({"A": [3, 2, 1], "B": [1, 2, 3]}, index=dates)
    return MarketData(prices, caps, prices)


@pytest.mark.parametrize("name, winner", [
    ("momentum", "A"), ("low_volatility", "A"), ("market_cap", "B")
])
def test_leader(snapshot, name, winner):
    assert StrategyFactory.create_signal(name, 2).select(snapshot, 1) == [winner]


@pytest.mark.parametrize("name, expected", [
    ("equal", [0.5, 0.5]), ("market_cap", [0.25, 0.75]),
    ("inverse_volatility", [2/3, 1/3])
])
def test_weights(snapshot, name, expected):
    weights = StrategyFactory.create_weighting(name, 2).compute(snapshot, ["A", "B"])
    assert weights.tolist() == pytest.approx(expected)


def test_too_few_assets(snapshot):
    with pytest.raises(MissingDataError):
        StrategyFactory.create_signal("market_cap").select(snapshot, 3)


def test_stable_ranking(snapshot):
    data = snapshot.snapshot("2026-01-02", 1)
    assert StrategyFactory.create_signal("market_cap").select(data, 2) == ["A", "B"]


def test_constraints_preserve_input_and_respect_priority():
    original = pd.Series({"A": 0.8, "B": 0.1, "C": 0.1})
    rules = [StrategyFactory.create_constraint("max_concentration", 0.375),
             StrategyFactory.create_constraint("max_weight", 0.60)]
    final = Constraint.apply_all(original, rules)
    assert original["A"] == 0.8
    assert final.tolist() == pytest.approx([0.5, 0.25, 0.25])
    assert (final ** 2).sum() == pytest.approx(0.375)
    assert all(rule.is_satisfied(final) for rule in rules)


def test_multiple_assets_capped():
    weights = pd.Series([0.60, 0.25, 0.10, 0.05])
    capped = StrategyFactory.create_constraint("max_weight", 0.30).apply(weights)
    assert capped.tolist() == pytest.approx([0.30, 0.30, 0.40*2/3, 0.40/3])


@pytest.mark.parametrize("factory", [
    StrategyFactory.create_signal,
    StrategyFactory.create_weighting,
    StrategyFactory.create_constraint,
])
def test_unknown_rule(factory):
    with pytest.raises(ConfigError):
        factory("inconnu", 2)


@pytest.mark.parametrize("gap_days", [0, 1, 3, 4])
def test_momentum_uses_only_valid_endpoints(gap_days):
    dates = pd.date_range("2026-01-01", periods=9)
    prices = pd.DataFrame({"A": [100.0] * 5 + [10, None, 110, 125]}, index=dates)
    if gap_days:
        prices.loc[dates[5-gap_days:5], "A"] = float("nan")
    data = MarketData(prices, prices, prices)
    scores = StrategyFactory.create_signal("momentum", 4).compute(data)
    if gap_days == 4:
        assert "A" not in scores
    else:
        assert scores["A"] == pytest.approx(0.25)


def test_volatility_ignores_both_returns_around_missing_day():
    dates = pd.date_range("2026-01-01", periods=21)
    # A double entre deux cotations distantes de deux jours. Aucun rendement
    # quotidien ne peut être déduit de ce saut. B reste coté tous les jours.
    prices = pd.DataFrame({
        "A": [100, 110] + [110] * 8 + [None] + [220] * 9 + [198],
        "B": [100, 120] + [120] * 18 + [96],
    }, index=dates)
    data = MarketData(prices, prices, prices)
    scores = StrategyFactory.create_signal("low_volatility", 20).compute(data)
    # A a 18 rendements (+10 %, 16 zéros, -10 %), B en a 20 (+20 %, 18 zéros, -20 %).
    vol_a = (0.02 / 17) ** 0.5
    vol_b = (0.08 / 19) ** 0.5
    assert scores.to_dict() == pytest.approx({"A": -vol_a, "B": -vol_b})
    weights = StrategyFactory.create_weighting("inverse_volatility", 20).compute(data, ["A", "B"])
    assert weights["A"] == pytest.approx(vol_b / (vol_a + vol_b))


@pytest.mark.parametrize("missing, accepted", [
    ([], True), ([0, 10], True), ([5, 10], False),
])
def test_volatility_requires_27_daily_returns(missing, accepted):
    dates = pd.date_range("2026-01-01", periods=31)
    prices = pd.DataFrame({"A": range(100, 131)}, index=dates).drop(dates[missing])
    data = MarketData(prices, prices, prices)
    scores = StrategyFactory.create_signal("low_volatility", 30).compute(data)
    weighting = StrategyFactory.create_weighting("inverse_volatility", 30)
    assert ("A" in scores) == accepted
    assert ("A" in weighting.eligible_assets(prices)) == accepted
    if not accepted:
        with pytest.raises(MissingDataError):
            weighting.compute(data, ["A"])


def test_momentum_requires_the_price_of_the_day():
    dates = pd.date_range("2026-01-01", periods=3)
    prices = pd.DataFrame({"A": [100, 150, None], "B": [100, 105, 110]}, index=dates)
    scores = StrategyFactory.create_signal("momentum", 2).compute(MarketData(prices, prices, prices))
    # Le prix de A la veille ne peut pas remplacer sa clôture du jour.
    assert scores.to_dict() == pytest.approx({"B": 0.10})
