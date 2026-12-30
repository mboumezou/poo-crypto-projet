"""CsvImporter : relit les données sauvegardées en CSV."""

from pathlib import Path

import pandas as pd

from crypto_backtest.data.importers.importer import DataImporter
from crypto_backtest.exceptions import MissingDataError


class CsvImporter(DataImporter):
    """Importateur hors-ligne : relit les CSV écrits par ApiImporter.

    Organisation du dossier (par défaut « data_csv/ ») :
        universes/<thème>.csv       colonne coin_id ; « all.csv » = tout le marché
        prices/<coin_id>.csv        colonnes date, close, volume  (USDT, Binance)
        market_caps/<coin_id>.csv   colonnes date, market_cap  (USD, CoinGecko)
    """

    def __init__(self, folder: str | Path = "data_csv") -> None:
        self.folder = Path(folder)

    def get_universe(self, theme: str | None = None) -> list[str]:
        path = self.folder / "universes" / f"{theme or 'all'}.csv"
        return self._read_csv(path)["coin_id"].tolist()

    def get_prices(self, coin_id: str) -> pd.DataFrame:
        path = self.folder / "prices" / f"{coin_id}.csv"
        return self._read_csv(path, index_col="date", parse_dates=True)[["close", "volume"]]

    def get_market_caps(self, coin_id: str) -> pd.Series:
        path = self.folder / "market_caps" / f"{coin_id}.csv"
        return self._read_csv(path, index_col="date", parse_dates=True)["market_cap"]

    @staticmethod
    def _read_csv(path: Path, **options) -> pd.DataFrame:
        """Lit un fichier CSV ; un fichier absent devient une MissingDataError."""
        try:
            return pd.read_csv(path, **options)
        except FileNotFoundError as exc:
            raise MissingDataError(f"fichier introuvable : {path}") from exc
