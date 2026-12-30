"""Sélection des cryptos à partir d'un snapshot arrêté au rebalancement."""

from abc import ABC, abstractmethod
from math import isfinite

import pandas as pd

from crypto_backtest.data import MarketData
from crypto_backtest.exceptions import ConfigError, MissingDataError
from crypto_backtest.strategy.history import HistoryRules


class Signal(ABC):
    """Chaque signal attribue un score aux actifs. Le plus grand score gagne."""

    # Règles par défaut. BacktestEngine les remplace par celles de la configuration.
    history = HistoryRules()
    lookback = 0  # Jours de recul nécessaires en plus de la clôture du jour.
    needs_market_caps = False  # Par défaut, les prix suffisent pour calculer le signal.

    @abstractmethod
    def compute(self, snapshot: MarketData) -> pd.Series:
        """Renvoie les scores, indexés par identifiant CoinGecko."""

    def select(self, snapshot: MarketData, n: int) -> list[str]:
        """Sélectionne les n meilleurs actifs selon le signal choisi."""
        if type(n) is not int or n < 1:
            raise ConfigError(f"Le nombre d'actifs doit être un entier positif, reçu {n!r}.")

        scores = self.compute(snapshot)
        scores = scores.dropna()
        scores = scores[scores.map(isfinite)]

        if len(scores) < n:
            raise MissingDataError(
                f"{n} actifs demandés, seulement {len(scores)} scores utilisables."
            )

        # À score égal, départager par identifiant pour un résultat reproductible.
        scores = scores.sort_index()
        return scores.nlargest(n).index.tolist()


class MarketCapSignal(Signal):
    """Privilégie les plus grosses capitalisations à la date du snapshot."""

    needs_market_caps = True

    def compute(self, snapshot: MarketData) -> pd.Series:
        caps = snapshot.market_caps
        if caps.empty:
            raise MissingDataError("Aucune capitalisation dans le snapshot.")

        # Le snapshot contient déjà les seuls actifs éligibles à cette date.
        today = caps.iloc[-1]
        valid = today[today > 0]
        if valid.empty:
            date = caps.index[-1]
            raise MissingDataError(f"Aucune capitalisation valide au {date:%Y-%m-%d}.")
        return valid


class MomentumSignal(Signal):
    """Privilégie les plus fortes performances sur les L derniers jours."""

    def __init__(self, lookback: int = 30) -> None:
        if type(lookback) is not int or lookback < 1:
            raise ConfigError(f"Le momentum exige au moins un jour de recul, reçu {lookback!r}.")
        self.lookback = lookback

    def compute(self, snapshot: MarketData) -> pd.Series:
        prices = snapshot.prices
        today = prices.index[-1]
        target = today - pd.Timedelta(days=self.lookback)
        # Reculer le départ peut allonger l'horizon. La clôture du jour reste observée.
        start = self.history.last_valid(prices, target)
        end = self.history.valid_values(prices.tail(1)).iloc[0]
        return (end / start - 1).dropna()


class LowVolatilitySignal(Signal):
    """Privilégie les plus faibles volatilités des rendements quotidiens."""

    def __init__(self, lookback: int = 30) -> None:
        if type(lookback) is not int or lookback < 2:
            raise ConfigError(f"La volatilité exige au moins deux rendements, reçu {lookback!r}.")
        self.lookback = lookback

    def compute(self, snapshot: MarketData) -> pd.Series:
        # Une volatilité de 2 % doit obtenir un meilleur score que 5 %.
        return -self.history.volatility(snapshot.prices, self.lookback)
