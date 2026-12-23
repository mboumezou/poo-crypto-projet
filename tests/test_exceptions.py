"""Tests de crypto_backtest/exceptions.py.

Lancer : python -m pytest tests/test_exceptions.py -v
"""

from datetime import date

import pytest

from crypto_backtest.exceptions import (
    ApiError,
    BacktestError,
    ConfigError,
    MarketCapUnavailableError,
    MissingDataError,
)


@pytest.mark.parametrize(
    "error_class", [ConfigError, ApiError, MissingDataError, MarketCapUnavailableError]
)
def test_every_package_error_inherits_from_backtest_error(error_class):
    """Un seul `except BacktestError` doit intercepter toutes nos erreurs."""
    assert issubclass(error_class, BacktestError)


def test_backtest_error_catches_a_specific_error():
    """La racine intercepte une erreur précise, avec son message."""
    with pytest.raises(BacktestError, match="solana"):
        raise MissingDataError("aucun fichier de prix pour solana")


def test_market_cap_error_message_contains_both_dates():
    """Le message indique la date demandée et la première date disponible."""
    error = MarketCapUnavailableError(date(2025, 6, 1), date(2025, 12, 22))

    assert "2025-06-01" in str(error)
    assert "2025-12-22" in str(error)


def test_market_cap_error_keeps_dates_as_attributes():
    """Les dates sont lisibles par le code, sans analyser le message."""
    with pytest.raises(MarketCapUnavailableError) as excinfo:
        raise MarketCapUnavailableError(date(2025, 6, 1), date(2025, 12, 22))

    assert excinfo.value.requested_date == date(2025, 6, 1)
    assert excinfo.value.first_available == date(2025, 12, 22)
