"""Partie 1 : récupération des données (API CoinGecko / Binance ou fichiers CSV).

Porte d'entrée pour la partie 2, tout s'importe d'ici :

    from crypto_backtest.data import create_importer

    importer = create_importer("csv")   # ou "api" : la valeur vient de la config
"""

from pathlib import Path

from crypto_backtest.data.importers.api_importer import ApiImporter
from crypto_backtest.data.importers.csv_importer import CsvImporter
from crypto_backtest.data.importers.importer import DataImporter
from crypto_backtest.data.market_data import MarketData
from crypto_backtest.exceptions import ConfigError

__all__ = [
    "DataImporter",
    "ApiImporter",
    "CsvImporter",
    "MarketData",
    "IMPORTERS",
    "create_importer",
]

# Valeur de la config -> classe d'importateur. Nouvelle source = une ligne de plus.
IMPORTERS = {"api": ApiImporter, "csv": CsvImporter}


def create_importer(source: str, folder: str | Path | None = None) -> DataImporter:
    """Crée l'importateur demandé par la config : "api" (en direct) ou "csv" (hors-ligne).

    Sans dossier précisé, chaque source garde le sien : data_api/ ou data_csv/.
    """
    if source not in IMPORTERS:
        raise ConfigError(f"source de données inconnue : {source!r} (choix possibles : {', '.join(IMPORTERS)})")
    if folder is None:
        return IMPORTERS[source]()
    return IMPORTERS[source](folder)
