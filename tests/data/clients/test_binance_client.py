"""Tests de BinanceClient, sans réseau (la librairie python-binance est simulée).

Lancer : python -m pytest tests/data/clients/test_binance_client.py -v
"""

import time
from unittest.mock import Mock

import pandas as pd
import pytest
from binance.exceptions import BinanceAPIException
from requests.exceptions import RequestException

from crypto_backtest.data.clients.binance_client import BinanceClient
from crypto_backtest.exceptions import ApiError, MissingDataError

DAY_MS = 24 * 60 * 60 * 1000
JAN_1 = int(pd.Timestamp("2026-01-01").timestamp() * 1000)  # 2026-01-01 00:00 UTC, en ms


@pytest.fixture
def client(monkeypatch):
    """Un BinanceClient dont la librairie est remplacée par un Mock, sans attente."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    binance = BinanceClient()
    binance._api = Mock()
    return binance


def test_daily_candles_ignores_the_unfinished_candle(client):
    """Clôture et volume (USDT) deviennent des nombres datés du jour ; la bougie en cours est ignorée."""
    now_ms = int(time.time() * 1000)
    client._api.get_historical_klines.return_value = [
        [JAN_1, "0", "0", "0", "100.5", "0", JAN_1 + DAY_MS - 1, "5000000.0"],
        [JAN_1 + DAY_MS, "0", "0", "0", "101.5", "0", JAN_1 + 2 * DAY_MS - 1, "6000000.0"],
        [now_ms - 1000, "0", "0", "0", "999.0", "0", now_ms + DAY_MS, "1.0"],  # bougie en cours
    ]

    candles = client.daily_candles("BTCUSDT")

    assert candles["close"].tolist() == [100.5, 101.5]
    assert candles["volume"].tolist() == [5e6, 6e6]
    assert list(candles.index) == [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-02")]


def test_unknown_pair_is_not_retried(client):
    """Code -1121 (« Invalid symbol ») : erreur définitive, un seul essai."""
    client._api.get_historical_klines.side_effect = BinanceAPIException(
        None, 400, '{"code": -1121, "msg": "Invalid symbol."}'
    )

    with pytest.raises(MissingDataError, match="NOTACOINUSDT"):
        client.daily_candles("NOTACOINUSDT")
    assert client._api.get_historical_klines.call_count == 1


def test_network_error_is_retried_then_becomes_api_error(client):
    """Coupure réseau : erreur passagère, 3 essais puis ApiError."""
    client._api.get_historical_klines.side_effect = RequestException("connexion coupée")

    with pytest.raises(ApiError, match="connexion coupée"):
        client.daily_candles("BTCUSDT")
    assert client._api.get_historical_klines.call_count == 3
