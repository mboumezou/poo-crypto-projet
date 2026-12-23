"""Tests d'ApiImporter, sans réseau.

Les deux clients (CoinGecko et Binance) sont remplacés par des Mock : on choisit
ce qu'ils « répondent », puis on vérifie ce que l'importateur en fait.

Lancer : python -m pytest tests/data/importers/test_api_importer.py -v
"""

from unittest.mock import Mock

import pandas as pd
import pytest

from crypto_backtest.data.importers.api_importer import ApiImporter
from crypto_backtest.data.importers.csv_importer import CsvImporter
from crypto_backtest.exceptions import MissingDataError

DATES = pd.DatetimeIndex(["2026-01-01", "2026-01-02"], name="date")


@pytest.fixture
def importer(tmp_path):
    """Un ApiImporter qui écrit dans un dossier temporaire, avec des clients simulés."""
    api_importer = ApiImporter(folder=tmp_path)
    api_importer._coingecko = Mock()
    api_importer._binance = Mock()
    return api_importer


def test_get_universe_removes_excluded_categories_and_coins_without_pair(importer, tmp_path):
    """Stablecoin, or et crypto sans paire USDT sont retirés ; l'univers est écrit en CSV."""
    rankings = {
        None: ["bitcoin", "tether", "pax-gold", "leo-token", "solana"],
        "stablecoins": ["tether", "usd-coin"],
        "tokenized-gold": ["pax-gold"],
    }
    importer._coingecko.top_coins.side_effect = lambda top, category=None: rankings[category]
    importer._coingecko.binance_usdt_pairs.return_value = {"bitcoin": "BTCUSDT", "solana": "SOLUSDT"}

    universe = importer.get_universe()

    assert universe == ["bitcoin", "solana"]
    importer._coingecko.binance_usdt_pairs.assert_called_once_with(["bitcoin", "leo-token", "solana"])
    saved = pd.read_csv(tmp_path / "universes" / "all.csv")
    assert saved.to_dict("list") == {"coin_id": ["bitcoin", "solana"], "binance_symbol": ["BTCUSDT", "SOLUSDT"]}


def test_get_prices_finds_the_pair_and_csv_reads_it_back(importer, tmp_path):
    """Paire inconnue : demandée à CoinGecko, puis bougies Binance ; CsvImporter relit les mêmes données."""
    importer._coingecko.binance_usdt_pairs.return_value = {"bitcoin": "BTCUSDT"}
    candles = pd.DataFrame({"close": [100.5, 101.5], "volume": [5e9, 6e9]}, index=DATES)
    importer._binance.daily_candles.return_value = candles

    importer.get_prices("bitcoin")

    importer._binance.daily_candles.assert_called_once_with("BTCUSDT")
    reloaded = CsvImporter(tmp_path).get_prices("bitcoin")
    assert reloaded.to_dict("list") == {"close": [100.5, 101.5], "volume": [5e9, 6e9]}
    assert list(reloaded.index) == list(DATES)


def test_get_prices_without_usdt_pair_raises_missing_data(importer):
    """Pas de paire USDT : MissingDataError, et Binance n'est même pas appelé."""
    importer._coingecko.binance_usdt_pairs.return_value = {}

    with pytest.raises(MissingDataError, match="monero"):
        importer.get_prices("monero")
    importer._binance.daily_candles.assert_not_called()


def test_get_market_caps_csv_reads_it_back(importer, tmp_path):
    """Les market caps CoinGecko sont écrites en CSV et CsvImporter les relit."""
    importer._coingecko.market_caps.return_value = pd.Series([1e9, 2e9], index=DATES, name="market_cap")

    importer.get_market_caps("bitcoin")

    reloaded = CsvImporter(tmp_path).get_market_caps("bitcoin")
    assert reloaded.tolist() == [1e9, 2e9]
    assert list(reloaded.index) == list(DATES)
