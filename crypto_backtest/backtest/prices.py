"""Choix de données propres au backtest. Les observations d'origine sont conservées."""

import pandas as pd

from crypto_backtest.data import DataImporter


class PricesOnlyImporter(DataImporter):
    """Réutilise le chargement de la partie 1 sans demander de capitalisations."""

    def __init__(self, source: DataImporter):
        self.source = source

    def get_universe(self, theme=None):
        return self.source.get_universe(theme)

    def get_prices(self, coin_id):
        return self.source.get_prices(coin_id)

    def get_market_caps(self, coin_id):
        # load_market_data aligne cette série vide sur les dates des prix.
        return pd.Series(dtype=float)

    @staticmethod
    def valuation_prices(prices: pd.DataFrame, limit: int) -> pd.DataFrame:
        """Réserver les prix reportés à la valorisation des positions détenues."""
        # Une date absente du tableau compte aussi dans la limite de report.
        daily_prices = prices.asfreq("D")
        if limit == 0:
            return daily_prices
        return daily_prices.ffill(limit=limit)
