"""Règles communes aux stratégies pour les historiques incomplets."""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil

import pandas as pd


@dataclass(frozen=True)
class HistoryRules:
    """Un même scénario applique les mêmes seuils au signal et à la pondération."""

    min_data_ratio: float = 0.90
    max_fill_days: int = 3

    @staticmethod
    def valid_values(values: pd.DataFrame) -> pd.DataFrame:
        """Conserve les dates, mais écarte les données non positives ou infinies."""
        return values.where((values > 0) & (values < float("inf")))

    def last_valid(self, values: pd.DataFrame, date: pd.Timestamp) -> pd.Series:
        """Dernière valeur valide par actif dans l'intervalle calendaire autorisé."""
        start = date - pd.Timedelta(days=self.max_fill_days)
        recent = self.valid_values(values.loc[start:date])
        # Une date cible absente de l'index reste une date de référence possible.
        if recent.empty:
            return pd.Series(index=values.columns, dtype=float)
        return recent.ffill().iloc[-1]

    def volatility(self, prices: pd.DataFrame, lookback: int) -> pd.Series:
        """Écart-type empirique des seuls rendements entre deux jours consécutifs."""
        dates = pd.date_range(end=prices.index[-1], periods=lookback + 1, freq="D")
        window = self.valid_values(prices.reindex(dates))
        returns = window.pct_change(fill_method=None).iloc[1:]
        returns = returns.where(returns.abs() < float("inf"))

        # Le calcul en fractions évite d'arrondir par excès un seuil déjà entier.
        required = max(2, ceil(lookback * Fraction(str(self.min_data_ratio))))
        volatility = returns.std(ddof=1)
        enough = returns.count() >= required
        return volatility[enough & (volatility < float("inf"))]
