"""DataImporter : la création de notre importateur de données.

On définit ici le modèle (classe abstraite) que tout importateur de données
doit respecter. Chaque source de données a son propre importateur, qui hérite
de DataImporter et fournit les trois méthodes abstraites :
- ApiImporter interroge CoinGecko et Binance, et sauvegarde chaque réponse en CSV ;
- CsvImporter relit ces CSV, sans aucun appel réseau.

Le reste du framework ne connaît que DataImporter : il ignore d'où viennent
les données. Ajouter une nouvelle source revient à écrire un nouvel
importateur, sans rien modifier d'autre.
"""

from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtest.data.corrections import adjust_redenominations
from crypto_backtest.data.market_data import MarketData
from crypto_backtest.exceptions import MissingDataError


class DataImporter(ABC):
    """Modèle commun à tous les importateurs de données.

    Un importateur concret doit implémenter get_universe, get_prices et
    get_market_caps : s'il en oublie une, Python refuse de le créer (TypeError).

    Conventions : une crypto est désignée par son id CoinGecko ("bitcoin") ;
    chaque série est quotidienne et indexée par date.
    """

    # --- Méthodes abstraites : ce que chaque importateur doit fournir --------

    @abstractmethod
    def get_universe(self, theme: str | None = None) -> list[str]:
        """Renvoie les ids des cryptos de l'univers, cotées contre USDT sur Binance.

        Args:
            theme: id d'une catégorie CoinGecko ("layer-1"), ou None pour tout le marché.
        """

    @abstractmethod
    def get_prices(self, coin_id: str) -> pd.DataFrame:
        """Renvoie tout l'historique quotidien d'une crypto : colonnes close et volume (USDT)."""

    @abstractmethod
    def get_market_caps(self, coin_id: str) -> pd.Series:
        """Renvoie tout l'historique disponible des market caps quotidiennes (USD)."""

    # --- Template Method : l'algorithme commun, écrit une seule fois ---------

    def load_market_data(
        self, coin_ids: list[str], start: str | pd.Timestamp, end: str | pd.Timestamp
    ) -> MarketData:
        """Charge les prix, les volumes et les market caps de plusieurs cryptos sur [start, end].

        Les corrections connues des données brutes (redénominations, voir
        corrections.py) sont appliquées ici, pour toutes les sources.

        Raises:
            MissingDataError: aucune crypto demandée, ou aucun prix sur la période.
        """
        if not coin_ids:
            raise MissingDataError("aucune crypto à charger : la liste est vide")
        start, end = pd.Timestamp(start), pd.Timestamp(end)

        # Un seul appel par crypto, puis correction des données brutes
        candles = {coin: adjust_redenominations(coin, self.get_prices(coin)) for coin in coin_ids}
        prices = pd.DataFrame({coin: candles[coin]["close"] for coin in coin_ids})
        volumes = pd.DataFrame({coin: candles[coin]["volume"] for coin in coin_ids})
        market_caps = pd.DataFrame({coin: self.get_market_caps(coin) for coin in coin_ids})

        prices = prices.sort_index().loc[start:end]
        volumes = volumes.reindex(index=prices.index, columns=prices.columns)
        market_caps = market_caps.reindex(index=prices.index, columns=prices.columns)

        if prices.dropna(how="all").empty:
            raise MissingDataError(
                f"aucun prix entre le {start:%Y-%m-%d} et le {end:%Y-%m-%d}"
            )
        return MarketData(prices=prices, market_caps=market_caps, volumes=volumes)
