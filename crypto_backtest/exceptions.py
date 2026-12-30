"""Exceptions propres au package crypto_backtest.

Toutes les erreurs du package héritent de BacktestError : le code appelant
peut toutes les intercepter d'un coup avec `except BacktestError`.
Chaque sous-classe correspond à une réaction différente de l'appelant.
"""

from datetime import date


class BacktestError(Exception):
    """Racine : toute erreur levée par le package."""


class ConfigError(BacktestError):
    """Le dictionnaire de configuration est invalide."""


class ApiError(BacktestError):
    """Un appel à CoinGecko ou à Binance a échoué (réseau, limite d'appels, serveur)."""


class MissingDataError(BacktestError):
    """Une donnée attendue n'existe pas : fichier CSV, actif ou date."""


class MarketCapUnavailableError(BacktestError):
    """Pas de market cap historique à la date demandée.

    Le plan gratuit de CoinGecko ne fournit que les 365 derniers jours :
    avant cette fenêtre, pondérer par la capitalisation est impossible.
    """

    def __init__(self, requested_date: date, first_available: date) -> None:
        super().__init__(
            f"market cap indisponible au {requested_date:%Y-%m-%d} : "
            f"l'historique commence le {first_available:%Y-%m-%d} "
            f"(limite CoinGecko de 365 jours)"
        )
        self.requested_date = requested_date
        self.first_available = first_available
