"""BinanceClient : tout ce qui parle à Binance (prix de clôture quotidiens)."""

import time

import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from requests.exceptions import RequestException

from crypto_backtest.data.clients.decorators import retry
from crypto_backtest.exceptions import ApiError, MissingDataError

# Binance a ouvert en juillet 2017 : la librairie démarre d'elle-même à la première bougie.
START = "2017-01-01"


class BinanceClient:
    """Accès aux bougies publiques de Binance, sans clé (limite d'appels très large)."""

    def __init__(self) -> None:
        self._api = Client(ping=False)  # ping=False : aucun appel réseau à la création

    @retry(exceptions=(ApiError,), times=3, delay=5)
    def daily_candles(self, symbol: str) -> pd.DataFrame:
        """Clôture et volume quotidiens d'une paire (ex. « BTCUSDT »), datés du jour UTC de la bougie."""
        try:
            klines = self._api.get_historical_klines(symbol, Client.KLINE_INTERVAL_1DAY, START)
        except BinanceAPIException as exc:
            if exc.code == -1121:  # « Invalid symbol » : erreur définitive
                raise MissingDataError(f"paire inconnue sur Binance : {symbol}") from exc
            raise ApiError(f"échec de l'appel Binance pour {symbol} : {exc.message}") from exc
        except (BinanceRequestException, RequestException) as exc:
            raise ApiError(f"échec de l'appel Binance pour {symbol} : {exc}") from exc

        # Bougie : [ouverture (ms), open, high, low, close, volume, clôture (ms), volume en USDT, ...]
        now_ms = time.time() * 1000
        klines = [kline for kline in klines if kline[6] < now_ms]  # bougies clôturées uniquement
        if not klines:
            raise MissingDataError(f"aucun prix sur Binance pour {symbol}")

        dates = pd.to_datetime([kline[0] for kline in klines], unit="ms").rename("date")
        return pd.DataFrame({
            "close": [float(kline[4]) for kline in klines],
            "volume": [float(kline[7]) for kline in klines],  # en USDT : comparable d'une crypto à l'autre
        }, index=dates)
