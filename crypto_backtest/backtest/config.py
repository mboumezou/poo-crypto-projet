"""Lecture et validation des paramètres d'un backtest."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from math import isfinite

from crypto_backtest.data import IMPORTERS
from crypto_backtest.exceptions import ConfigError
from crypto_backtest.strategy import StrategyFactory
from crypto_backtest.strategy.constraints import Constraint
from crypto_backtest.strategy.history import HistoryRules


@dataclass(frozen=True, kw_only=True)
class BacktestConfig:
    """Paramètres d'une simulation. Les fenêtres sont exprimées en jours."""

    # Paramètres obligatoires
    start_date: date
    end_date: date
    signal: str
    n_assets: int
    weighting: str

    # Sans thème ni liste, on utilise l'univers général de l'importateur.
    source: str = "csv"
    theme: str | None = None
    assets: tuple[str, ...] | None = None

    # Le signal et la pondération peuvent avoir des fenêtres différentes.
    signal_lookback: int = 30
    weighting_lookback: int = 30

    # Le tuple évite de conserver un dictionnaire modifiable dans la dataclass gelée.
    constraints: tuple[tuple[str, float], ...] = ()

    rebalance: str = "monthly"
    initial_value: float = 100.0
    min_history_days: int = 30
    min_data_ratio: float = HistoryRules.min_data_ratio
    max_fill_days: int = HistoryRules.max_fill_days
    risk_free_rate: float = 0.0  # taux annuel en décimal, par exemple 0.02 pour 2 %

    @classmethod
    def from_dict(cls, config: dict) -> "BacktestConfig":
        """Convertit le dictionnaire de l'utilisateur sans le modifier."""
        if not isinstance(config, dict):
            raise ConfigError("La configuration doit être un dictionnaire.")

        required = ("start_date", "end_date", "signal", "n_assets", "weighting")
        for key in required:
            if key not in config:
                raise ConfigError(f"Paramètre obligatoire absent : {key}")

        # On signale les fautes de frappe pour éviter un choix par défaut involontaire.
        allowed = required + ("source", "universe", "constraints", "rebalance",
                              "initial_value", "min_history_days", "risk_free_rate",
                              "min_data_ratio", "max_fill_days")
        cls._check_keys(config, allowed, "config")

        universe = config.get("universe", {})
        signal = config["signal"]
        weighting = config["weighting"]
        constraints = config.get("constraints", {})

        cls._check_keys(universe, ("theme", "assets"), "universe")
        cls._check_keys(signal, ("type", "lookback"), "signal")
        cls._check_keys(weighting, ("type", "lookback"), "weighting")
        # Une faute de frappe doit être signalée même si le seuil vaut None.
        cls._check_keys(constraints, StrategyFactory.constraint_names(), "constraints")

        active_constraints = []
        for name, limit in constraints.items():
            if limit is not None:
                active_constraints.append((name, limit))

        # Une liste extérieure pourrait encore être modifiée après la création.
        assets = universe.get("assets")
        if assets is not None:
            if not isinstance(assets, (list, tuple)):
                raise ConfigError(
                    f"universe.assets doit contenir une liste d'identifiants, reçu {assets!r}."
                )
            assets = tuple(assets)

        try:
            start = date.fromisoformat(config["start_date"])
            end = date.fromisoformat(config["end_date"])
        except (TypeError, ValueError) as exc:
            raise ConfigError(
                "Dates attendues au format AAAA-MM-JJ, "
                f"reçu {config['start_date']!r} et {config['end_date']!r}."
            ) from exc

        # cls(...) appelle le constructeur généré par @dataclass, puis __post_init__.
        return cls(
            start_date=start,
            end_date=end,
            signal=signal.get("type"),
            n_assets=config["n_assets"],
            weighting=weighting.get("type"),
            source=config.get("source", cls.source),
            theme=universe.get("theme"),
            assets=assets,
            signal_lookback=signal.get("lookback", cls.signal_lookback),
            weighting_lookback=weighting.get("lookback", cls.weighting_lookback),
            constraints=tuple(active_constraints),
            rebalance=config.get("rebalance", cls.rebalance),
            initial_value=config.get("initial_value", cls.initial_value),
            min_history_days=config.get("min_history_days", cls.min_history_days),
            min_data_ratio=config.get("min_data_ratio", cls.min_data_ratio),
            max_fill_days=config.get("max_fill_days", cls.max_fill_days),
            risk_free_rate=config.get("risk_free_rate", cls.risk_free_rate),
        )

    def __post_init__(self) -> None:
        """Garantit les règles communes à toutes les stratégies."""
        if type(self.start_date) is not date or type(self.end_date) is not date:
            raise ConfigError("Utilisez from_dict pour convertir les dates écrites en texte.")
        if self.start_date >= self.end_date:
            raise ConfigError(
                f"La date de début ({self.start_date}) doit précéder "
                f"la date de fin ({self.end_date})."
            )
        self._check_name(self.source, "source")
        if self.source not in IMPORTERS:
            choices = ", ".join(IMPORTERS)
            raise ConfigError(f"Source inconnue : {self.source!r}. Choix possibles : {choices}.")
        if self.rebalance not in ("daily", "weekly", "monthly"):
            raise ConfigError(
                "rebalance doit valoir 'daily', 'weekly' ou 'monthly', "
                f"reçu {self.rebalance!r}."
            )

        self._check_positive_int(self.n_assets, "n_assets")
        self._check_positive_int(self.min_history_days, "min_history_days")
        self._check_positive_int(self.signal_lookback, "signal.lookback")
        self._check_positive_int(self.weighting_lookback, "weighting.lookback")

        # La fabrique refuse un nom inconnu ou une fenêtre trop courte.
        StrategyFactory.create_signal(self.signal, self.signal_lookback)
        StrategyFactory.create_weighting(self.weighting, self.weighting_lookback)

        if not self._is_number(self.min_data_ratio) or not 0 < self.min_data_ratio <= 1:
            raise ConfigError(
                "min_data_ratio doit être strictement positif et au plus égal à 1, "
                f"reçu {self.min_data_ratio!r}."
            )
        if type(self.max_fill_days) is not int or self.max_fill_days < 0:
            raise ConfigError(
                f"max_fill_days doit être un entier positif ou nul, reçu {self.max_fill_days!r}."
            )

        if self.theme is not None:
            self._check_name(self.theme, "universe.theme")
            if self.assets is not None:
                raise ConfigError("Choisissez un thème ou une liste d'actifs, pas les deux.")

        if self.assets is not None:
            if not isinstance(self.assets, tuple):
                raise ConfigError("Utilisez from_dict pour convertir une liste d'actifs.")
            for asset in self.assets:
                self._check_name(asset, "Identifiant CoinGecko")
            if len(set(self.assets)) != len(self.assets):
                raise ConfigError("La liste d'actifs contient des doublons.")
            if len(self.assets) < self.n_assets:
                raise ConfigError(
                    f"La liste contient {len(self.assets)} crypto(s), "
                    f"c'est moins que n_assets ({self.n_assets})."
                )

        if not self._is_number(self.initial_value) or self.initial_value <= 0:
            raise ConfigError(
                f"initial_value doit être strictement positive, reçu {self.initial_value!r}."
            )
        if not self._is_number(self.risk_free_rate) or self.risk_free_rate <= -1:
            raise ConfigError(
                "risk_free_rate doit être un nombre fini supérieur à -1, "
                f"reçu {self.risk_free_rate!r}."
            )

        self._check_constraints()

    def _check_constraints(self) -> None:
        """Vérifie les seuils et leur compatibilité avec la taille du portefeuille."""
        if not isinstance(self.constraints, tuple):
            raise ConfigError("Utilisez from_dict pour convertir les contraintes.")

        names = set()
        for pair in self.constraints:
            if not isinstance(pair, tuple) or len(pair) != 2:
                raise ConfigError("Chaque contrainte doit contenir un nom et un seuil.")

            name, limit = pair
            self._check_name(name, "Nom de contrainte")
            if name in names:
                raise ConfigError(f"Contrainte en double : {name}.")
            names.add(name)

            if name not in StrategyFactory.constraint_names():
                raise ConfigError(f"Contrainte inconnue : {name}.")
            if not self._is_number(limit):
                raise ConfigError(f"Le seuil de {name} doit être un nombre fini, reçu {limit!r}.")

            # Pour N actifs, le poids maximal et le HHI valent chacun au moins 1/N.
            if name in ("max_weight", "max_concentration"):
                if not 1 / self.n_assets <= limit <= 1:
                    raise ConfigError(
                        f"Pour {self.n_assets} actifs, {name} doit être compris "
                        f"entre 1/{self.n_assets} et 1, reçu {limit!r}."
                    )

    @property
    def history_window(self) -> int:
        """Nombre de jours calendaires à examiner, date de décision comprise."""
        # La fraction exacte du ratio écrit évite de tronquer 55 / 0.55 à 99.
        return self.min_history_days // Fraction(str(self.min_data_ratio))

    @property
    def max_weight(self) -> float | None:
        """Plafond par actif, ou None si la règle est désactivée."""
        return dict(self.constraints).get("max_weight")

    @property
    def max_concentration(self) -> float | None:
        """Plafond du HHI, ou None si la règle est désactivée."""
        return dict(self.constraints).get("max_concentration")

    def build_constraints(self) -> list[Constraint]:
        """Crée les règles actives dans leur ordre d'application."""
        rules = []
        for name, limit in self.constraints:
            rules.append(StrategyFactory.create_constraint(name, limit))

        return sorted(rules, key=lambda rule: rule.priority)

    @staticmethod
    def _check_keys(values: dict, allowed: tuple, section: str) -> None:
        """Repère les sections mal formées et les paramètres inconnus."""
        if not isinstance(values, dict):
            raise ConfigError(f"{section} doit être un dictionnaire, reçu {values!r}.")
        for key in values:
            if key not in allowed:
                raise ConfigError(f"Paramètre inconnu : {section}.{key}")

    @staticmethod
    def _check_name(value: str, name: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"{name} doit être une chaîne non vide, reçu {value!r}.")

    @staticmethod
    def _check_positive_int(value: int, name: str) -> None:
        # En Python, True et False sont aussi des int. Ici on les refuse.
        if type(value) is not int or value < 1:
            raise ConfigError(f"{name} doit être un entier strictement positif, reçu {value!r}.")

    @staticmethod
    def _is_number(value: object) -> bool:
        return type(value) in (int, float) and isfinite(value)
