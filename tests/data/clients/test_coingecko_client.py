"""Tests de CoinGeckoClient, sans réseau (la librairie pycoingecko est simulée).

Lancer : python -m pytest tests/data/clients/test_coingecko_client.py -v
"""

import time
from unittest.mock import Mock

import pandas as pd
import pytest

from crypto_backtest.data.clients.coingecko_client import CoinGeckoClient
from crypto_backtest.exceptions import ApiError, MissingDataError

DAY_MS = 24 * 60 * 60 * 1000
JAN_1 = int(pd.Timestamp("2026-01-01").timestamp() * 1000)  # 2026-01-01 00:00 UTC, en ms


def ticker(coin_id, base, target="USDT", is_stale=False):
    """Un ticker CoinGecko réduit aux champs que le client utilise."""
    return {"coin_id": coin_id, "base": base, "target": target, "is_stale": is_stale}


@pytest.fixture
def client(monkeypatch):
    """Un CoinGeckoClient dont la librairie est remplacée par un Mock, sans attente."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    coingecko = CoinGeckoClient()
    coingecko._api = Mock()
    return coingecko


def test_binance_usdt_pairs_reads_every_page_and_keeps_live_usdt_pairs(client):
    """Page pleine (100 tickers) : on lit la suivante. Paires non USDT et figées : écartées."""
    page_1 = [ticker("bitcoin", "BTC")] + [ticker("bitcoin", "BTC", target="EUR")] * 99
    page_2 = [ticker("solana", "SOL"), ticker("old-coin", "OLD", is_stale=True)]
    client._api.get_exchanges_tickers_by_id.side_effect = [{"tickers": page_1}, {"tickers": page_2}]

    pairs = client.binance_usdt_pairs(["bitcoin", "solana", "old-coin"])

    assert pairs == {"bitcoin": "BTCUSDT", "solana": "SOLUSDT"}
    assert client._api.get_exchanges_tickers_by_id.call_count == 2


def test_market_caps_keeps_one_known_point_per_day(client):
    """Un seul point par jour (celui de 00:00) ; une market cap à 0 veut dire « inconnue » : retirée."""
    client._api.get_coin_market_chart_by_id.return_value = {"market_caps": [
        [JAN_1, 1e9],
        [JAN_1 + DAY_MS, 2e9],
        [JAN_1 + DAY_MS + 15 * 60 * 60 * 1000, 3e9],  # 2026-01-02 à 15:00
        [JAN_1 + 2 * DAY_MS, 0.0],  # 2026-01-03 : inconnue chez CoinGecko
    ]}

    market_caps = client.market_caps("bitcoin")

    assert market_caps.tolist() == [1e9, 2e9]
    assert list(market_caps.index) == [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-02")]


@pytest.mark.parametrize(
    "server_error, expected_error, expected_calls",
    [
        (ValueError({"status": {"error_code": 429, "error_message": "rate limit"}}), ApiError, 3),
        (ValueError({"error": "coin not found"}), MissingDataError, 1),
    ],
    ids=["limite_atteinte_reessayee", "crypto_inconnue_pas_reessayee"],
)
def test_errors_become_package_errors(client, server_error, expected_error, expected_calls):
    """Erreur passagère : 3 essais puis ApiError. Erreur définitive : MissingDataError dès le 1er essai."""
    client._api.get_coin_market_chart_by_id.side_effect = server_error

    with pytest.raises(expected_error) as excinfo:
        client.market_caps("bitcoin")

    assert excinfo.value.__cause__ is server_error
    assert client._api.get_coin_market_chart_by_id.call_count == expected_calls
