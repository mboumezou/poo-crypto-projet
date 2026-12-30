"""CoinGeckoClient : tout ce qui parle à CoinGecko (classement, thèmes, paires Binance, market caps)."""

import pandas as pd
from pycoingecko import CoinGeckoAPI
from requests.exceptions import RequestException

from crypto_backtest.data.clients.decorators import rate_limited, retry
from crypto_backtest.exceptions import ApiError, MissingDataError


class CoinGeckoClient:
    """Accès à l'API publique de CoinGecko, sans clé : ~5 appels par minute, partagés par IP.

    Une méthode par point d'accès utilisé ; chacune renvoie des données Python simples.
    Tous les appels passent par _call, qui respecte la limite et traduit les erreurs.
    """

    def __init__(self) -> None:
        self._api = CoinGeckoAPI()

    def top_coins(self, top: int, category: str | None = None) -> list[str]:
        """Identifiants des `top` plus grosses market caps actuelles (d'une catégorie si donnée)."""
        params = {"vs_currency": "usd", "order": "market_cap_desc", "per_page": top, "page": 1}
        if category is not None:
            params["category"] = category
        coins = self._call(self._api.get_coins_markets, **params)
        return [coin["id"] for coin in coins]

    def binance_usdt_pairs(self, coin_ids: list[str]) -> dict[str, str]:
        """Paire USDT de chaque crypto sur Binance, ex. {"bitcoin": "BTCUSDT"} (100 tickers par page)."""
        pairs = {}
        if not coin_ids:  # sans filtre, CoinGecko renverrait TOUS les tickers de Binance
            return pairs
        page = 1
        while True:
            response = self._call(
                self._api.get_exchanges_tickers_by_id, id="binance", coin_ids=",".join(coin_ids), page=page
            )
            for ticker in response["tickers"]:
                if ticker["target"] == "USDT" and not ticker["is_stale"]:
                    pairs[ticker["coin_id"]] = ticker["base"] + ticker["target"]
            if len(response["tickers"]) < 100:  # page incomplète : c'était la dernière
                return pairs
            page += 1

    def market_caps(self, coin_id: str) -> pd.Series:
        """Market cap quotidienne en USD sur les 365 derniers jours (limite du plan gratuit)."""
        chart = self._call(self._api.get_coin_market_chart_by_id, id=coin_id, vs_currency="usd", days=365)
        points = chart["market_caps"]  # [[instant (ms), market cap], ...] : un point par jour à 00:00 UTC
        if not points:
            raise MissingDataError(f"aucune market cap sur CoinGecko pour {coin_id}")

        dates = pd.to_datetime([point[0] for point in points], unit="ms").normalize().rename("date")
        market_caps = pd.Series([point[1] for point in points], index=dates, name="market_cap")
        # Le dernier point est l'instant présent : même date que le point de 00:00 du jour.
        market_caps = market_caps[~market_caps.index.duplicated(keep="first")]
        return market_caps[market_caps > 0]  # CoinGecko met 0 quand il ne connaît pas la market cap

    # L'ordre compte : @retry est à l'extérieur, donc chaque nouvel essai
    # repasse par @rate_limited et respecte la limite d'appels.
    @retry(exceptions=(ApiError,), times=3, delay=30)
    @rate_limited(calls_per_minute=5)
    def _call(self, endpoint, **params):
        """Appelle un point d'accès de pycoingecko et traduit ses erreurs en erreurs du package."""
        try:
            return endpoint(**params)
        except (ValueError, RequestException) as exc:  # pycoingecko : ValueError = réponse d'erreur
            if "not found" in str(exc).lower():
                # 404 : identifiant ou thème inconnu, erreur définitive (pas de nouvel essai)
                raise MissingDataError(f"introuvable sur CoinGecko : {params}") from exc
            raise ApiError(f"échec d'un appel CoinGecko {params} : {exc}") from exc
