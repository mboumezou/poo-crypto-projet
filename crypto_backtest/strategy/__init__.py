"""Fabriques des signaux, des pondérations et des contraintes du backtest."""

from crypto_backtest.exceptions import ConfigError
from crypto_backtest.strategy.constraints import (
    Constraint,
    MaxWeight,
    MaxConcentration,
)
from crypto_backtest.strategy.signals import (
    Signal,
    MarketCapSignal,
    MomentumSignal,
    LowVolatilitySignal,
)
from crypto_backtest.strategy.weightings import (
    Weighting,
    EqualWeight,
    MarketCapWeight,
    InverseVolatilityWeight,
)

__all__ = ["StrategyFactory"]


class StrategyFactory:
    """Crée les objets de la stratégie à partir des noms de la configuration."""

    # Chaque entrée associe un nom de la configuration à deux informations :
    # la classe à instancier et la nécessité de lui transmettre une fenêtre de calcul.
    _SIGNALS = {
        "market_cap": (MarketCapSignal, False),
        "momentum": (MomentumSignal, True),
        "low_volatility": (LowVolatilitySignal, True),
    }

    _WEIGHTINGS = {
        "equal": (EqualWeight, False),
        "market_cap": (MarketCapWeight, False),
        "inverse_volatility": (InverseVolatilityWeight, True),
    }

    # Chaque contrainte prend un seul argument, son plafond.
    _CONSTRAINTS = {
        "max_weight": MaxWeight,
        "max_concentration": MaxConcentration,
    }

    @classmethod
    def create_signal(cls, name: str, lookback: int = 30) -> Signal:
        """Crée le signal choisi. Exemple : StrategyFactory.create_signal("momentum", 60)."""
        if not isinstance(name, str) or name not in cls._SIGNALS:
            choices = ", ".join(cls._SIGNALS)
            raise ConfigError(f"Signal inconnu : {name!r}. Choix possibles : {choices}.")

        signal_class, needs_lookback = cls._SIGNALS[name]
        if needs_lookback:
            return signal_class(lookback=lookback)
        return signal_class()

    @classmethod
    def create_weighting(cls, name: str, lookback: int = 30) -> Weighting:
        """Crée la pondération choisie. Exemple : StrategyFactory.create_weighting("equal")."""
        if not isinstance(name, str) or name not in cls._WEIGHTINGS:
            choices = ", ".join(cls._WEIGHTINGS)
            raise ConfigError(f"Pondération inconnue : {name!r}. Choix possibles : {choices}.")

        weighting_class, needs_lookback = cls._WEIGHTINGS[name]
        if needs_lookback:
            return weighting_class(lookback=lookback)
        return weighting_class()

    @classmethod
    def constraint_names(cls) -> tuple[str, ...]:
        """Renvoie les noms disponibles sans exposer le registre à la modification."""
        return tuple(cls._CONSTRAINTS)

    @classmethod
    def create_constraint(cls, name: str, limit: float) -> Constraint:
        """Crée une contrainte à partir de son nom et de son plafond."""
        if not isinstance(name, str) or name not in cls._CONSTRAINTS:
            choices = ", ".join(cls._CONSTRAINTS)
            raise ConfigError(f"Contrainte inconnue : {name!r}. Choix possibles : {choices}.")

        # Le constructeur de chaque classe vérifie la validité du plafond.
        constraint_class = cls._CONSTRAINTS[name]
        return constraint_class(limit)
