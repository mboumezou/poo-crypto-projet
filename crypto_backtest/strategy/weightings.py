"""Pondérations avant application des contraintes, à la date du snapshot."""

from abc import ABC, abstractmethod
from math import isfinite

import pandas as pd

from crypto_backtest.data import MarketData
from crypto_backtest.exceptions import ConfigError, MissingDataError
from crypto_backtest.strategy.history import HistoryRules


class Weighting(ABC):
    """Chaque méthode fournit des valeurs brutes. Leur somme est ramenée à 1."""

    history = HistoryRules()
    lookback = 0  # Aucun recul nécessaire pour les poids égaux ou par capitalisation.
    needs_market_caps = False  # Par défaut, la pondération ne requiert pas de capitalisations.

    def eligible_assets(self, window: pd.DataFrame) -> pd.Index:
        """Par défaut, tous les actifs dont la fenêtre de prix est valide conviennent."""
        return window.columns

    @abstractmethod
    def _raw_weights(self, snapshot: MarketData, assets: list[str]) -> pd.Series:
        """Renvoie une valeur positive par actif sélectionné."""

    def compute(self, snapshot: MarketData, assets: list[str]) -> pd.Series:
        """Renvoie les poids dans l'ordre de la sélection, sans changer les actifs."""
        if not assets:
            raise ConfigError("Impossible de pondérer une sélection vide.")
        if len(set(assets)) != len(assets):
            raise ConfigError("La sélection contient des doublons.")

        prices = snapshot.prices
        if prices.empty:
            raise MissingDataError("Aucun prix dans le snapshot.")
        for asset in assets:
            if asset not in prices.columns:
                raise MissingDataError(f"Actif absent du snapshot : {asset}")

        # Étape propre à chaque sous-classe.
        raw = self._raw_weights(snapshot, assets)

        # Étapes communes : alignement, contrôle et normalisation.
        raw = raw.reindex(assets).astype(float)
        for asset, value in raw.items():
            if pd.isna(value) or not isfinite(value) or value <= 0:
                raise MissingDataError(f"Pondération impossible pour {asset}.")

        total = raw.sum()
        if not isfinite(total) or total <= 0:
            raise MissingDataError("La somme des valeurs brutes est invalide.")

        return raw / total


class EqualWeight(Weighting):
    """Une part identique pour chaque actif."""

    def _raw_weights(self, snapshot: MarketData, assets: list[str]) -> pd.Series:
        return pd.Series(1.0, index=assets)


class MarketCapWeight(Weighting):
    """Une part proportionnelle à la capitalisation historique de chaque actif."""

    needs_market_caps = True

    def _raw_weights(self, snapshot: MarketData, assets: list[str]) -> pd.Series:
        date = snapshot.prices.index[-1]
        caps = snapshot.market_caps
        if date not in caps.index:
            raise MissingDataError(f"Aucune capitalisation au {date:%Y-%m-%d}.")

        # compute() ne conservera que les actifs sélectionnés.
        return caps.loc[date]


class InverseVolatilityWeight(Weighting):
    """Plus la volatilité d'un actif est faible, plus son poids est élevé."""

    def __init__(self, lookback: int = 30) -> None:
        if type(lookback) is not int or lookback < 2:
            raise ConfigError("La volatilité exige au moins deux rendements.")
        self.lookback = lookback

    def _volatility(self, prices: pd.DataFrame) -> pd.Series:
        volatility = self.history.volatility(prices, self.lookback)
        return volatility[volatility > 1e-12]

    def eligible_assets(self, window: pd.DataFrame) -> pd.Index:
        """Écarte les historiques insuffisants et les volatilités quasi nulles."""
        return self._volatility(window).index

    def _raw_weights(self, snapshot: MarketData, assets: list[str]) -> pd.Series:
        # compute() contrôle que chaque actif demandé a bien reçu un poids.
        return 1 / self._volatility(snapshot.prices[assets])
