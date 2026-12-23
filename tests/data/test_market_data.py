"""Tests de MarketData : lecture seule et affichage.

Lancer : python -m pytest tests/data/test_market_data.py -v
"""

import pandas as pd
import pytest

from crypto_backtest.data.market_data import MarketData


@pytest.fixture
def prices() -> pd.DataFrame:
    """Trois jours de prix pour deux cryptos."""
    dates = pd.date_range("2026-01-01", periods=3)
    return pd.DataFrame(
        {"bitcoin": [100.0, 101.0, 102.0], "solana": [10.0, 11.0, 12.0]}, index=dates
    )


def test_modifying_returned_prices_does_not_change_market_data(prices):
    """data.prices renvoie une copie : la modifier ne touche pas l'objet."""
    data = MarketData(prices, prices, prices)

    returned = data.prices
    returned.iloc[0, 0] = 0.0

    assert data.prices.iloc[0, 0] == 100.0


def test_modifying_original_dataframe_does_not_change_market_data(prices):
    """Le tableau d'origine est copié à l'entrée : le modifier ensuite ne touche pas l'objet."""
    data = MarketData(prices, prices, prices)

    prices.iloc[0, 0] = 0.0

    assert data.prices.iloc[0, 0] == 100.0


def test_prices_cannot_be_replaced(prices):
    """prices est une property sans setter : lecture seule."""
    data = MarketData(prices, prices, prices)

    with pytest.raises(AttributeError):
        data.prices = prices


def test_repr_gives_a_readable_summary(prices):
    """print(data) résume le contenu au lieu d'afficher tous les chiffres."""
    data = MarketData(prices, prices, prices)

    assert repr(data) == "MarketData(2 crypto(s), du 2026-01-01 au 2026-01-03)"
