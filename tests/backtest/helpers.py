"""Simulation sur de petits tableaux pour tester le moteur sans fichier ni API."""

import pandas as pd

from crypto_backtest.backtest import BacktestConfig, BacktestEngine
from crypto_backtest.data import DataImporter


class MemoryImporter(DataImporter):
    """Deux actifs en mémoire pour éviter tout appel réseau."""

    def __init__(self, prices, caps):
        self.prices = prices
        self.caps = caps

    def get_universe(self, theme=None):
        return list(self.prices.columns)

    def get_prices(self, coin_id):
        return pd.DataFrame({"close": self.prices[coin_id], "volume": 1.0})

    def get_market_caps(self, coin_id):
        if self.caps is None:
            raise AssertionError("Cette stratégie ne requiert pas de capitalisations.")
        return self.caps[coin_id]


def simulate(prices, caps, **options):
    config = {
        "start_date": "2026-01-31",
        "end_date": str(prices.index[-1].date()),
        "signal": {"type": "market_cap"},
        "weighting": {"type": "equal"},
        "n_assets": 1,
        "min_history_days": 1,
        "rebalance": "monthly",
    }
    config.update(options)
    params = BacktestConfig.from_dict(config)
    return BacktestEngine(params, MemoryImporter(prices, caps)).run()
