"""Tests des règles anti-biais de MarketData : snapshot() et market_caps_at().

Lancer : python -m pytest tests/data/test_market_data_rules.py -v
"""

import numpy as np
import pandas as pd
import pytest

from crypto_backtest.data.market_data import MarketData
from crypto_backtest.exceptions import MarketCapUnavailableError


@pytest.fixture
def data():
    """10 jours. bitcoin : toujours coté. solana : coté à partir du 06/01.
    dead-coin : plus coté après le 05/01. Market caps : à partir du 04/01 seulement."""
    dates = pd.date_range("2026-01-01", periods=10, name="date")
    prices = pd.DataFrame({
        "bitcoin": 100.0,
        "solana": [np.nan] * 5 + [10.0] * 5,
        "dead-coin": [1.0] * 5 + [np.nan] * 5,
    }, index=dates)
    market_caps = pd.DataFrame({
        "bitcoin": [np.nan] * 3 + [2e12] * 7,
        "solana": [np.nan] * 5 + [8e10] * 5,
        "dead-coin": [np.nan] * 3 + [1e6] * 2 + [np.nan] * 5,
    }, index=dates)
    return MarketData(prices=prices, market_caps=market_caps, volumes=prices * 1e6)


def test_snapshot_never_shows_the_future(data):
    """Le snapshot du 05/01 s'arrête au 05/01 : aucune ligne postérieure."""
    known = data.snapshot("2026-01-05", min_history_days=1)

    assert known.prices.index[-1] == pd.Timestamp("2026-01-05")
    assert known.market_caps.index[-1] == pd.Timestamp("2026-01-05")
    assert known.volumes.index[-1] == pd.Timestamp("2026-01-05")


@pytest.mark.parametrize(
    "min_history_days, expected_coins",
    [(3, ["bitcoin", "solana"]), (4, ["bitcoin"])],
    ids=["solana_a_assez_d_historique", "solana_trop_recente"],
)
def test_snapshot_keeps_only_coins_with_enough_history(data, min_history_days, expected_coins):
    """Au 08/01, solana a 3 jours de prix ; dead-coin n'est plus cotée : elle est toujours exclue."""
    known = data.snapshot("2026-01-08", min_history_days=min_history_days)

    assert list(known.prices.columns) == expected_coins
    assert list(known.market_caps.columns) == expected_coins
    assert list(known.volumes.columns) == expected_coins


def test_market_caps_at_refuses_dates_before_the_window(data):
    """Avant le 04/01 (début de l'historique), on refuse au lieu d'inventer une market cap."""
    with pytest.raises(MarketCapUnavailableError, match="2026-01-04") as excinfo:
        data.market_caps_at("2026-01-03", min_history_days=1)

    assert excinfo.value.first_available == pd.Timestamp("2026-01-04")


def test_market_caps_at_returns_caps_of_eligible_coins_only(data):
    """Au 08/01 avec 4 jours minimum, solana (3 jours) est exclue ; il reste bitcoin."""
    market_caps = data.market_caps_at("2026-01-08", min_history_days=4)

    assert market_caps.to_dict() == {"bitcoin": 2e12}
