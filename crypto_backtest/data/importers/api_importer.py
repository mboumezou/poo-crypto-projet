"""ApiImporter : assemble CoinGecko et Binance, et sauvegarde chaque récupération en CSV.

Les CSV sont écrits au format que CsvImporter sait relire : on télécharge une fois,
puis on travaille hors-ligne.
"""

from pathlib import Path

import pandas as pd

from crypto_backtest.data.clients.binance_client import BinanceClient
from crypto_backtest.data.clients.coingecko_client import CoinGeckoClient
from crypto_backtest.data.importers.importer import DataImporter
from crypto_backtest.exceptions import MissingDataError

# Catégories CoinGecko retirées de tous les univers : ce ne sont pas des cryptos
# au sens de nos indices (stablecoins collés au dollar, jetons adossés à l'or).
EXCLUDED_CATEGORIES = ("stablecoins", "tokenized-gold")


class ApiImporter(DataImporter):
    """Importateur « en direct » : univers et market caps sur CoinGecko,
    prix de clôture et volumes sur Binance (paires USDT uniquement).
    """

    def __init__(self, folder: str | Path = "data_api", top: int = 100) -> None:
        self.folder = Path(folder)
        # Garder les CSV de démonstration intacts lors d’une collecte API.
        if self.folder.resolve() == Path("data_csv").resolve():
            self.folder = Path("data_api")
        self.top = top  # taille du classement CoinGecko dans lequel on puise l'univers
        self._coingecko = CoinGeckoClient()
        self._binance = BinanceClient()
        self._symbols: dict[str, str] = {}  # coin_id -> paire Binance, ex. "bitcoin" -> "BTCUSDT"
        for subfolder in ("universes", "prices", "market_caps"):
            (self.folder / subfolder).mkdir(parents=True, exist_ok=True)

    def get_universe(self, theme: str | None = None) -> list[str]:
        candidates = self._coingecko.top_coins(self.top, category=theme)
        for category in EXCLUDED_CATEGORIES:
            excluded = self._coingecko.top_coins(250, category=category)
            candidates = [coin_id for coin_id in candidates if coin_id not in excluded]

        self._symbols.update(self._coingecko.binance_usdt_pairs(candidates))
        universe = [coin_id for coin_id in candidates if coin_id in self._symbols]
        if not universe:
            raise MissingDataError(f"aucune crypto cotée en USDT sur Binance pour le thème {theme or 'all'}")

        table = pd.DataFrame({"coin_id": universe, "binance_symbol": [self._symbols[c] for c in universe]})
        table.to_csv(self.folder / "universes" / f"{theme or 'all'}.csv", index=False)
        return universe

    def get_prices(self, coin_id: str) -> pd.DataFrame:
        if coin_id not in self._symbols:  # get_universe n'a pas encore cherché sa paire
            self._symbols.update(self._coingecko.binance_usdt_pairs([coin_id]))
        if coin_id not in self._symbols:
            raise MissingDataError(f"pas de paire USDT sur Binance pour {coin_id}")

        candles = self._binance.daily_candles(self._symbols[coin_id])
        candles.to_csv(self.folder / "prices" / f"{coin_id}.csv")
        return candles

    def get_market_caps(self, coin_id: str) -> pd.Series:
        market_caps = self._coingecko.market_caps(coin_id)
        market_caps.to_csv(self.folder / "market_caps" / f"{coin_id}.csv")
        return market_caps
