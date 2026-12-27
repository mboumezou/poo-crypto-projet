"""Seuils de rendements et protection des données dans HistoryRules."""

import pandas as pd
import pytest

from crypto_backtest.strategy.history import HistoryRules


@pytest.mark.parametrize("lookback, ratio, valid_returns, accepted", [
    (5, 0.90, 5, True), (5, 0.90, 4, False),         # 4,5 est arrondi à 5
    (100, 0.55, 55, True), (100, 0.55, 54, False),   # 100 * 0.55 dépasse 55 en flottants
    (2, 0.50, 1, False),                             # deux rendements au minimum
])
def test_minimum_number_of_returns(lookback, ratio, valid_returns, accepted):
    # Un actif coté depuis n + 1 jours fournit n rendements quotidiens.
    dates = pd.date_range("2026-01-01", periods=valid_returns + 1)
    prices = pd.DataFrame({"A": [100.0, 110.0] * 60}).iloc[:valid_returns + 1]
    prices.index = dates
    volatility = HistoryRules(min_data_ratio=ratio).volatility(prices, lookback)
    assert ("A" in volatility) == accepted


def test_rules_do_not_modify_the_source():
    dates = pd.date_range("2026-01-01", periods=5)
    prices = pd.DataFrame({"A": [100.0, None, 0.0, 120.0, None]}, index=dates)
    original = prices.copy()
    rules = HistoryRules(min_data_ratio=0.5)
    assert rules.last_valid(prices, dates[-1])["A"] == 120
    rules.volatility(prices, 4)
    pd.testing.assert_frame_equal(prices, original)
