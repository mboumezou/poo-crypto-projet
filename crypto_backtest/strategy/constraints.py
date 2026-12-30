"""Contraintes de portefeuille appliquées aux dates de rebalancement."""

from abc import ABC, abstractmethod
from math import isclose, isfinite, sqrt
from numbers import Real

import pandas as pd

from crypto_backtest.exceptions import ConfigError


TOLERANCE = 1e-10  # Pour les erreurs d'arrondi des nombres flottants.


class Constraint(ABC):
    """Les poids avant et après chaque contrainte doivent être valides."""

    priority = 1

    def apply(self, weights: pd.Series) -> pd.Series:
        """Vérifie les poids avant et après l'application de la règle."""
        self._validate(weights)
        result = self._apply(weights.astype(float).copy())
        self._validate(result)
        return result

    @abstractmethod
    def _apply(self, weights: pd.Series) -> pd.Series:
        """Transforme la cible en respectant la contrainte."""

    @abstractmethod
    def is_satisfied(self, weights: pd.Series) -> bool:
        """Vérifie si les poids respectent encore la contrainte après les autres règles."""

    @staticmethod
    def _validate(weights: pd.Series) -> None:
        """Vérifie les règles communes à toutes les contraintes long-only."""
        if not isinstance(weights, pd.Series) or weights.empty:
            raise ConfigError("Une série de poids non vide est attendue.")
        if not weights.index.is_unique:
            raise ConfigError("Un actif apparaît plusieurs fois dans les poids.")

        for asset, weight in weights.items():
            if isinstance(weight, bool) or not isinstance(weight, Real):
                raise ConfigError(f"Poids non numérique pour {asset}.")
            if not isfinite(weight) or weight < 0:
                raise ConfigError(f"Poids invalide pour {asset}.")

        # Les calculs flottants peuvent donner 0.9999999999999999 au lieu de 1.
        if not isclose(weights.sum(), 1.0, rel_tol=TOLERANCE):
            raise ConfigError(f"La somme des poids doit être égale à 1, reçu {weights.sum()}.")

    @staticmethod
    def _check_limit(value: float, name: str) -> None:
        """Vérifie un plafond exprimé en décimal."""
        if isinstance(value, bool) or not isinstance(value, Real) or not 0 <= value <= 1:
            raise ConfigError(f"{name} doit être un nombre entre 0 et 1, reçu {value!r}.")

    @staticmethod
    def apply_all(weights: pd.Series, constraints: list["Constraint"]) -> pd.Series:
        """Applique le plafond par actif, puis la limite de concentration."""
        Constraint._validate(weights)
        result = weights.copy()

        for rule in sorted(constraints, key=lambda rule: rule.priority):
            result = rule.apply(result)

        # Une règle ajoutée plus tard doit préserver les contraintes précédentes.
        for rule in constraints:
            if not rule.is_satisfied(result):
                name = type(rule).__name__
                raise ConfigError(f"{name} non respectée après combinaison des contraintes.")

        return result


class MaxWeight(Constraint):
    """Plafonne chaque position et répartit l'excédent au prorata des autres."""

    def __init__(self, max_weight: float) -> None:
        self._check_limit(max_weight, "max_weight")
        if max_weight == 0:
            raise ConfigError("Le plafond par actif doit être strictement positif.")
        self.max_weight = max_weight

    def is_satisfied(self, weights: pd.Series) -> bool:
        return weights.max() <= self.max_weight + TOLERANCE

    def _apply(self, weights: pd.Series) -> pd.Series:
        # Un actif à zéro reste à zéro. Seules les positions ouvertes comptent.
        free = weights[weights > 0]
        if self.max_weight < 1 / len(free):
            raise ConfigError("Trop peu de positions pour investir 100 % avec ce plafond.")

        # Si 4 actifs sont plafonnés à 25 %, une seule répartition est possible.
        if self.max_weight == 1 / len(free):
            weights.loc[free.index] = self.max_weight
            return weights

        # À chaque tour, au moins une position est fixée définitivement au plafond.
        n_fixed = 0
        while (free > self.max_weight).any():
            # 1. Plafonner les positions trop importantes.
            above = free[free > self.max_weight]
            weights.loc[above.index] = self.max_weight
            n_fixed += len(above)

            # 2. Retirer ces positions du groupe qui reçoit la redistribution.
            free = free[free <= self.max_weight]

            # 3. Répartir le capital restant en conservant les proportions relatives.
            remaining = 1 - n_fixed * self.max_weight
            free = remaining * (free / free.sum())
            weights.loc[free.index] = free

        return weights


class MaxConcentration(Constraint):
    """Limite l'indice de Herfindahl-Hirschman (HHI) en allant vers l'équipondération."""

    priority = 2

    def __init__(self, max_concentration: float) -> None:
        self._check_limit(max_concentration, "max_concentration")
        if max_concentration == 0:
            raise ConfigError("Le plafond de concentration doit être strictement positif.")
        self.max_concentration = max_concentration

    @staticmethod
    def hhi(weights: pd.Series) -> float:
        """Somme des carrés des poids exprimés en décimal."""
        return (weights ** 2).sum()

    def is_satisfied(self, weights: pd.Series) -> bool:
        return self.hhi(weights) <= self.max_concentration + TOLERANCE

    def _apply(self, weights: pd.Series) -> pd.Series:
        active = weights[weights > 0]
        minimum = 1 / len(active)

        if self.max_concentration < minimum:
            raise ConfigError(f"HHI minimal avec {len(active)} positions : {minimum:.6f}.")
        if self.is_satisfied(weights):
            return weights

        # À poids égaux, chaque actif pèse 1/N et le HHI vaut aussi 1/N.
        # Si on réduit les écarts à 1/N d'un facteur k, l'excès de HHI est multiplié par k².
        excess = self.hhi(active) - minimum
        allowed = self.max_concentration - minimum
        k = sqrt(allowed / excess)
        weights.loc[active.index] = minimum + k * (active - minimum)
        return weights
