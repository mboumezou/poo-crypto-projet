"""Le calendrier, les poids et la chronologie des informations disponibles."""

import pandas as pd
import pytest

from crypto_backtest.exceptions import MarketCapUnavailableError, MissingDataError
from tests.backtest.helpers import simulate


@pytest.fixture
def market():
    dates = pd.date_range("2026-01-30", periods=4)
    prices = pd.DataFrame({"A": [100, 110, 110, 110], "B": [100, 100, 200, 220]}, index=dates)
    caps = pd.DataFrame({"A": [2, 2, 2, 2], "B": [1, 1, 3, 3]}, index=dates)
    return prices, caps


def test_drift_then_rebalance(market):
    result = simulate(*market, start_date="2026-01-30", n_assets=2)
    # Le 31, les deux lignes valent 55 et 50. Le 1er, elles valent 55 et 100.
    assert result.track_record.tolist() == pytest.approx([100, 105, 155, 162.75])
    assert result.effective_weights.loc["2026-01-31", "A"] == pytest.approx(55/105)
    assert result.effective_weights.loc["2026-02-01", "A"] == pytest.approx(0.5)
    assert result.turnover.tolist() == pytest.approx([0.5 - 55/155])


def test_a_new_position_only_earns_tomorrows_return(market):
    result = simulate(*market, start_date="2026-01-30")
    # B double avant son achat. Seuls les 10 % du lendemain reviennent au portefeuille.
    assert result.track_record.tolist() == pytest.approx([100, 110, 110, 121])
    assert result.turnover.tolist() == pytest.approx([1])


@pytest.mark.parametrize("frequency, days", [
    ("daily", [30, 31, 1, 2]), ("weekly", [30, 2]), ("monthly", [30, 1])
])
def test_calendar(market, frequency, days):
    result = simulate(*market, start_date="2026-01-30", rebalance=frequency)
    assert result.target_weights.index.day.tolist() == days


@pytest.mark.parametrize("signal", ["market_cap", "momentum", "low_volatility"])
def test_changing_future_data_does_not_change_past_decisions(signal):
    dates = pd.date_range("2026-01-28", periods=8)
    prices = pd.DataFrame({"A": [10, 11, 12, 14, 17, 15, 16, 18],
                           "B": [10, 10, 11, 12, 11, 10, 12, 11]}, index=dates)
    caps = prices * 2.0
    options = dict(signal={"type": signal, "lookback": 2}, rebalance="daily")
    first = simulate(prices, caps, **options)
    cutoff = dates[5]
    prices.loc[dates > cutoff, "B"] *= 20
    caps.loc[dates > cutoff, "A"] /= 20
    second = simulate(prices, caps, **options)
    pd.testing.assert_series_equal(first.track_record.loc[:cutoff], second.track_record.loc[:cutoff])
    pd.testing.assert_frame_equal(first.target_weights.loc[:cutoff], second.target_weights.loc[:cutoff])
    pd.testing.assert_frame_equal(first.effective_weights.loc[:cutoff], second.effective_weights.loc[:cutoff])


def test_zero_volatility_excluded_before_ranking():
    prices = pd.DataFrame({"A": [10, 10, 10, 10], "B": [20, 21, 22, 21]},
                          index=pd.date_range("2026-01-29", periods=4))
    caps = pd.DataFrame({"A": 2, "B": 1}, index=prices.index)
    result = simulate(prices, caps, weighting={"type": "inverse_volatility", "lookback": 2})
    assert result.target_weights["B"].eq(1).all()


def test_caps_cannot_be_substituted_by_a_future_value(market):
    prices, caps = market
    caps = caps.astype(float)
    # La période de chauffe inclut désormais le 30. Aucune valeur passée ne doit exister.
    caps.loc[:"2026-01-31"] = float("nan")
    with pytest.raises(MarketCapUnavailableError, match="365"):
        simulate(prices, caps)


def test_missing_cap_excludes_candidate_before_ranking():
    dates = pd.date_range("2026-01-30", periods=3)
    prices = pd.DataFrame({"A": [100, 120, 144], "B": [100, 105, 110]}, index=dates)
    caps = pd.DataFrame({"A": [None, None, 500], "B": [100, 100, 100]}, index=dates)
    result = simulate(prices, caps, signal={"type": "momentum", "lookback": 1},
                      weighting={"type": "market_cap"}, n_assets=1)
    assert result.target_weights.loc["2026-01-31", "B"] == pytest.approx(1.0)
    assert result.target_weights.loc["2026-02-01", "A"] == pytest.approx(1.0)


@pytest.mark.parametrize("age, limit, expected", [
    (0, 0, 0.75), (1, 3, 0.75), (3, 3, 0.75), (4, 3, 0), (1, 0, 0), (4, 4, 0.75),
])
def test_market_cap_ranking_and_weight_use_same_date(age, limit, expected):
    dates = pd.date_range("2026-01-27", "2026-02-01")
    prices = pd.DataFrame(10.0, index=dates, columns=["A", "B", "C"])
    caps = pd.DataFrame({"A": float("nan"), "B": 100, "C": 50}, index=dates)
    caps.loc[dates[-2 - age], "A"] = 300
    caps.loc[dates[-1], "A"] = 900
    result = simulate(prices, caps, n_assets=2, max_fill_days=limit,
                      weighting={"type": "market_cap"})
    first = result.target_weights.iloc[0]
    assert first["A"] == pytest.approx(expected)
    assert first["B"] == pytest.approx(0.25 if expected else 2/3)
    assert result.target_weights.iloc[1]["A"] == pytest.approx(0.90)


def test_too_few_caps_after_calendar_gap():
    dates = pd.to_datetime(["2026-01-27", "2026-01-31", "2026-02-01"])
    prices = pd.DataFrame({"A": 10, "B": 20}, index=dates)
    caps = pd.DataFrame({"A": [300, float("inf"), 300], "B": 100}, index=dates)
    with pytest.raises(MissingDataError, match="1 actifs éligibles"):
        simulate(prices, caps, n_assets=2)


def test_momentum_warmup_and_no_future_substitution():
    dates = pd.date_range(end="2026-02-01", periods=36)
    prices = pd.DataFrame({"A": 100.0, "B": 100.0}, index=dates)
    # Le 1er janvier est la cible. Le 29 décembre est encore autorisé, le 28 non.
    prices.loc["2025-12-28":"2025-12-29", "A"] = 50
    prices.loc["2025-12-30":"2026-01-01", "A"] = float("nan")
    prices.loc["2026-01-02", "A"] = 10
    prices.loc["2026-01-31", "B"] = 120
    options = dict(signal={"type": "momentum", "lookback": 30}, min_history_days=30)
    assert simulate(prices, None, **options).target_weights.iloc[0]["A"] == 1
    prices.loc["2025-12-29", "A"] = float("nan")
    assert simulate(prices, None, **options).target_weights.iloc[0]["B"] == 1


@pytest.mark.parametrize("signal, weighting", [
    ("low_volatility", "equal"), ("market_cap", "inverse_volatility"),
])
def test_volatility_ratio_changes_eligibility_before_selection(signal, weighting):
    dates = pd.date_range("2026-01-26", periods=7)
    prices = pd.DataFrame({"A": [100, 101, None, 100, 99, 100, 101],
                           "B": [100, 120, 100, 120, 100, 120, 100]}, index=dates)
    caps = pd.DataFrame({"A": 2, "B": 1}, index=dates)
    options = dict(signal={"type": signal, "lookback": 5},
                   weighting={"type": weighting, "lookback": 5})
    # Trois rendements valides sur cinq pour A dès la première allocation.
    strict = simulate(prices, caps, **options)
    relaxed = simulate(prices, caps, min_data_ratio=0.6, **options)
    assert strict.target_weights.iloc[0]["B"] == 1
    assert relaxed.target_weights.iloc[0]["A"] == 1


def test_missing_cap_does_not_create_artificial_turnover():
    dates = pd.date_range("2026-01-30", periods=4)
    prices = pd.DataFrame(100.0, index=dates, columns=["A", "B", "C"])
    caps = pd.DataFrame({"A": 72.0, "B": 28.0, "C": 1.0}, index=dates)
    caps.loc["2026-02-01", "A"] = float("nan")
    result = simulate(prices, caps, n_assets=2, weighting={"type": "market_cap"})
    # Sans secours, A passerait de 72 % à 0 % alors que rien n'a changé.
    assert result.target_weights["A"].tolist() == pytest.approx([0.72, 0.72])
    assert result.turnover.tolist() == pytest.approx([0])


@pytest.mark.parametrize("signal", ["market_cap", "momentum", "low_volatility"])
@pytest.mark.parametrize("weighting", ["market_cap", "equal", "inverse_volatility"])
def test_history_rules_change_nothing_on_complete_data(signal, weighting):
    dates = pd.date_range("2026-01-20", periods=16)
    prices = pd.DataFrame({"A": [100, 104, 101, 107] * 4, "B": [50, 49, 53, 52] * 4,
                           "C": [20, 23, 19, 24] * 4}, index=dates)
    caps = prices * [3, 5, 9]
    options = dict(signal={"type": signal, "lookback": 3}, n_assets=2, rebalance="daily",
                   weighting={"type": weighting, "lookback": 3}, min_history_days=5)
    default = simulate(prices, caps, **options)
    # Ces réglages exigent un historique sans trou et interdisent tout report.
    strict = simulate(prices, caps, min_data_ratio=1, max_fill_days=0, **options)
    pd.testing.assert_series_equal(default.track_record, strict.track_record)
    pd.testing.assert_frame_equal(default.target_weights, strict.target_weights)
