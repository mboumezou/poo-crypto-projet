"""Indicateurs d'un portefeuille crypto valorisé chaque jour, week-ends inclus."""

from math import isfinite, sqrt
from numbers import Real

import pandas as pd

from crypto_backtest.exceptions import ConfigError, MissingDataError


class PerformanceMetrics:
    """Regroupe les calculs de performance. Aucun objet n'est à créer."""

    DAYS_PER_YEAR = 365

    @staticmethod
    def compute_turnover(before: pd.Series, after: pd.Series) -> float:
        """Fraction du portefeuille réallouée entre les poids avant et après les ordres."""
        # Un actif entrant ou sortant a un poids nul du côté où il est absent.
        changes = after.sub(before, fill_value=0.0)

        # Chaque réallocation est comptée une fois à la vente et une fois à l'achat.
        return float(changes.abs().sum() / 2)

    @staticmethod
    def _check_track_record(track_record: pd.Series) -> None:
        """Vérifie que chaque variation représente bien une journée."""
        if not isinstance(track_record, pd.Series) or len(track_record) < 2:
            raise MissingDataError("Il faut au moins deux valeurs du portefeuille.")

        dates = track_record.index
        if not isinstance(dates, pd.DatetimeIndex) or dates.hasnans:
            raise MissingDataError("Le track record doit être indexé par des dates.")

        expected = pd.date_range(start=dates[0], periods=len(dates), freq="D")
        if not dates.equals(expected):
            raise MissingDataError("Les dates doivent être consécutives, triées et uniques.")

        for date, value in track_record.items():
            if not isinstance(value, Real) or not isfinite(value) or value <= 0:
                raise MissingDataError(f"Valeur du portefeuille invalide au {date:%Y-%m-%d}.")

    @staticmethod
    def _max_drawdown(track_record: pd.Series) -> float:
        """Plus forte baisse depuis un sommet passé, exprimée en décimal négatif."""
        peaks = track_record.cummax()
        drawdowns = track_record / peaks - 1
        return float(drawdowns.min())

    @classmethod
    def _sharpe_ratio(
        cls, returns: pd.Series, daily_vol: float, risk_free_rate: float
    ) -> float:
        """Annualise le ratio de Sharpe calculé sur les rendements quotidiens."""
        # Une seule variation ou une volatilité nulle rend le ratio indéfini.
        if pd.isna(daily_vol) or daily_vol < 1e-12:
            return float("nan")

        daily_rate = (1 + risk_free_rate) ** (1 / cls.DAYS_PER_YEAR) - 1
        excess_return = returns.mean() - daily_rate
        return float(excess_return / daily_vol * sqrt(cls.DAYS_PER_YEAR))

    @classmethod
    def compute_metrics(cls, track_record: pd.Series, risk_free_rate: float = 0.0) -> dict:
        """Renvoie les cinq indicateurs du sujet, sans arrondi.

        Le taux sans risque est annuel et décimal (0.02 pour 2 %).
        Avec un seul rendement, la volatilité et le Sharpe valent NaN.
        """
        cls._check_track_record(track_record)
        if type(risk_free_rate) not in (int, float) or not isfinite(risk_free_rate):
            raise ConfigError("Le taux sans risque doit être un nombre fini.")
        if risk_free_rate <= -1:
            raise ConfigError("Le taux sans risque doit être supérieur à -100 %.")

        # La première valeur est le capital de départ. Elle ne produit aucun rendement.
        returns = track_record.pct_change(fill_method=None).iloc[1:]
        days = len(returns)

        growth = track_record.iloc[-1] / track_record.iloc[0]
        total_return = growth - 1
        annualized_return = growth ** (cls.DAYS_PER_YEAR / days) - 1

        # L'écart-type empirique utilise le dénominateur n - 1.
        daily_vol = float("nan")
        if days >= 2:
            daily_vol = float(returns.std(ddof=1))
        annualized_volatility = daily_vol * sqrt(cls.DAYS_PER_YEAR)

        return {
            "total_return": float(total_return),
            "annualized_return": float(annualized_return),
            "annualized_volatility": annualized_volatility,
            "sharpe_ratio": cls._sharpe_ratio(returns, daily_vol, risk_free_rate),
            "max_drawdown": cls._max_drawdown(track_record),
        }
