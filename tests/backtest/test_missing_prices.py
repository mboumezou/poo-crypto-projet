"""Tests de valorisation, d'éligibilité et de négociabilité sur des prix fictifs."""

import pandas as pd
import pytest

from crypto_backtest.backtest.prices import PricesOnlyImporter
from crypto_backtest.data import MarketData
from crypto_backtest.exceptions import MissingDataError
from tests.backtest.helpers import simulate


def test_fill_uses_calendar_days_without_modifying_prices():
    dates = pd.to_datetime(["2026-01-01", "2026-01-05", "2026-01-06"])
    prices = pd.DataFrame({"A": [100, None, 120], "B": [None, 50, 60]}, index=dates)
    data = MarketData(prices, prices, prices)
    filled = PricesOnlyImporter.valuation_prices(data.prices, limit=3)
    assert filled["A"].iloc[:4].tolist() == [100, 100, 100, 100]
    assert pd.isna(filled.loc["2026-01-05", "A"])
    assert filled["B"].iloc[:4].isna().all()
    assert pd.isna(PricesOnlyImporter.valuation_prices(data.prices, limit=1).loc["2026-01-03", "A"])
    pd.testing.assert_frame_equal(data.prices, prices)


def test_no_trade_during_gap_and_full_return_on_resumption():
    dates = pd.date_range("2026-01-31", periods=6)
    prices = pd.DataFrame({"A": [100, None, None, None, 110, 150],
                           "B": [100, 100, 200, 300, 400, 440]}, index=dates)
    caps = pd.DataFrame({"A": [2, 1, 1, 1, 1, 1], "B": [1, 2, 2, 2, 2, 2]}, index=dates)
    result = simulate(prices, caps)
    assert list(result.target_weights.index) == [dates[0], dates[4]]
    assert result.track_record.tolist() == pytest.approx([100, 100, 100, 100, 110, 121])
    assert result.turnover.to_dict() == {dates[4]: 1.0}


def test_deferred_orders_use_current_signal():
    dates = pd.date_range("2026-01-31", periods=3)
    prices = pd.DataFrame({"A": [100, None, 105], "B": [50, 55, 60]}, index=dates)
    caps = pd.DataFrame({"A": [2, 1, 2], "B": [1, 2, 1]}, index=dates)
    result = simulate(prices, caps)
    assert result.target_weights.loc[dates[2], "A"] == 1
    assert result.turnover.loc[dates[2]] == 0


def test_fourth_missing_price_stops_valuation():
    dates = pd.date_range("2026-01-31", periods=6)
    prices = pd.DataFrame({"A": [100, None, None, None, None, 110]}, index=dates)
    caps = pd.DataFrame({"A": 1.0}, index=dates)
    with pytest.raises(MissingDataError, match="A au 2026-02-04"):
        simulate(prices, caps)


def test_missing_close_excludes_a_candidate_before_ranking():
    dates = pd.date_range("2026-01-28", periods=5)
    prices = pd.DataFrame({"A": [10, 11, None, 12, 13],
                           "B": [20, 19, 21, 20, 22]}, index=dates)
    caps = pd.DataFrame({"A": 2.0, "B": 1.0}, index=dates)
    result = simulate(prices, caps, weighting={"type": "inverse_volatility", "lookback": 2})
    assert result.target_weights["B"].eq(1).all()


def test_momentum_does_not_read_caps_or_buy_at_filled_price():
    dates = pd.date_range("2026-01-30", periods=3)
    prices = pd.DataFrame({"A": [100, 110, 111], "B": [50, None, 500]}, index=dates)
    result = simulate(prices, None, signal={"type": "momentum", "lookback": 1})
    # B ne peut être acheté le 31. Le 1er, on connaît son prix et celui du 30.
    assert result.target_weights["A"].tolist() == [1, 0]
    assert result.target_weights["B"].tolist() == [0, 1]
    strict = simulate(prices, None, signal={"type": "momentum", "lookback": 1},
                      max_fill_days=0)
    assert strict.target_weights["A"].eq(1).all()


def test_sun_redenomination_on_real_data(monkeypatch):
    from pathlib import Path
    from crypto_backtest import run_backtest

    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    result = run_backtest({
        "start_date": "2021-06-01", "end_date": "2021-06-18",
        "universe": {"theme": "decentralized-finance-defi"},
        "signal": {"type": "momentum", "lookback": 30},
        "weighting": {"type": "equal"}, "n_assets": 10,
    })
    # Valeur monétaire de la ligne, distincte de son poids dans le portefeuille.
    sun = result.effective_weights["sun-token"] * result.track_record
    before = sun.loc["2021-06-14"]
    assert before > 0
    assert sun.loc["2021-06-15":"2021-06-17"].tolist() == pytest.approx([before] * 3)
    assert sun.loc["2021-06-18"] / before == pytest.approx(0.03305 / (27.572 / 1000))


@pytest.mark.parametrize("gaps, winner", [
    ([], "A"), ([5, 12, 20], "A"), ([5, 12, 20, 25], "B"),
    ([0, 1, 2], "A"), ([32], "B"),
])
def test_observed_prices_in_last_33_days(gaps, winner):
    dates = pd.date_range(end="2026-02-01", periods=34)
    prices = pd.DataFrame({"A": 100.0, "B": 50.0}, index=dates)
    prices.loc[dates[gaps], "A"] = float("nan")
    caps = pd.DataFrame({"A": 2, "B": 1}, index=dates)
    result = simulate(prices, caps, min_history_days=30)
    assert result.target_weights.iloc[0][winner] == 1


def test_history_counts_calendar_days_and_is_independent_of_start():
    dates = pd.date_range("2025-12-01", "2026-02-02").drop(pd.Timestamp("2026-01-20"))
    prices = pd.DataFrame({"A": 100.0, "B": 50.0, "C": 10.0}, index=dates)
    prices.loc["2026-01-03":"2026-01-05", "A"] = [0, -1, float("inf")]
    prices.loc["2026-01-03":"2026-01-04", "B"] = float("nan")
    caps = pd.DataFrame({"A": 3, "B": 2, "C": 1}, index=dates)
    caps.loc["2026-01-01", "C"] = 4  # Seul C est détenu pendant les anomalies.
    # Le 1er février, A a 29 observations et B en a 30. Le 30 décembre est hors fenêtre.
    for start in ["2026-01-01", "2026-02-01"]:
        result = simulate(prices, caps, start_date=start, min_history_days=30)
        assert result.target_weights.loc["2026-02-01", "B"] == 1


@pytest.mark.parametrize("limit", [0, 1, 4])
def test_custom_valuation_limit(limit):
    dates = pd.date_range("2026-01-31", periods=6)
    prices = pd.DataFrame({"A": [100, None, None, None, None, 110]}, index=dates)
    caps = pd.DataFrame({"A": 1.0}, index=dates)
    if limit < 4:
        with pytest.raises(MissingDataError, match=str(dates[limit + 1].date())):
            simulate(prices, caps, max_fill_days=limit)
    else:
        result = simulate(prices, caps, max_fill_days=limit)
        assert result.track_record.tolist() == pytest.approx([100] * 5 + [110])
        assert result.target_weights.index.tolist() == [dates[0], dates[-1]]


@pytest.mark.parametrize("price", [None, 0, -5, float("inf")])
def test_asset_without_valid_price_today_is_not_bought(price):
    dates = pd.date_range("2026-01-29", periods=4)
    prices = pd.DataFrame({"A": [100, 100, price, 100], "B": 50}, index=dates, dtype=float)
    caps = pd.DataFrame({"A": 2, "B": 1}, index=dates)
    # Le 31, A a déjà deux clôtures valides sur quatre jours, mais aucune ce jour-là.
    result = simulate(prices, caps, min_history_days=2, min_data_ratio=0.5)
    assert result.target_weights["A"].tolist() == [0, 1]
    assert result.target_weights["B"].tolist() == [1, 0]
