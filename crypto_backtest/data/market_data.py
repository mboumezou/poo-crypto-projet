"""MarketData : prix, volumes et market caps, avec les règles anti-biais (snapshot)."""

import pandas as pd
from crypto_backtest.exceptions import MarketCapUnavailableError, MissingDataError

class MarketData:
    """Données de marché livrées par la partie 1 à la partie 2, en lecture seule.

    Trois DataFrames de même forme : une ligne par jour, une colonne par crypto
    (id CoinGecko). Les dates sont sans fuseau et représentent des jours UTC.
    Une case NaN signifie « pas de donnée ce jour-là ».

    Protection : les données sont copiées à l'entrée (__init__) et à chaque
    lecture (properties). Coût mesuré : environ 20 µs par copie pour
    365 jours x 50 cryptos. Si c'est trop lent, chaque copie a sa version
    « sans copie » en commentaire juste au-dessus d'elle (le contenu redevient
    alors modifiable depuis l'extérieur de la classe).
    """

    def __init__(self, prices: pd.DataFrame, market_caps: pd.DataFrame, volumes: pd.DataFrame) -> None:
        # Copies défensives : modifier les tableaux d'origine après coup
        # ne changera pas le contenu de cet objet.
        # Version sans copie : self._prices = prices
        self._prices = prices.copy()
        # Version sans copie : self._market_caps = market_caps
        self._market_caps = market_caps.copy()
        # Version sans copie : self._volumes = volumes
        self._volumes = volumes.copy()

    @property
    def prices(self) -> pd.DataFrame:
        """Clôtures quotidiennes en USDT (Binance). Renvoie une copie."""
        # Version sans copie : return self._prices
        return self._prices.copy()

    @property
    def market_caps(self) -> pd.DataFrame:
        """Capitalisations quotidiennes en USD (CoinGecko). Renvoie une copie."""
        # Version sans copie : return self._market_caps
        return self._market_caps.copy()

    @property
    def volumes(self) -> pd.DataFrame:
        """Volumes quotidiens échangés en USDT (Binance). Renvoie une copie."""
        # Version sans copie : return self._volumes
        return self._volumes.copy()

    def __repr__(self) -> str:
        if self._prices.empty:
            return "MarketData(vide)"
        start, end = self._prices.index[0], self._prices.index[-1]
        return (
            f"MarketData({self._prices.shape[1]} crypto(s), "
            f"du {start:%Y-%m-%d} au {end:%Y-%m-%d})"
        )
    

    # Pour éviter les biais d'anticipation dans les backtests
    
    def snapshot(self, date: str | pd.Timestamp, min_history_days: int) -> "MarketData":
        """Ce que l'on sait à la clôture de `date`, réduit aux cryptos éligibles.

        Deux règles du sujet, appliquées ici et nulle part ailleurs :
        - pas de biais d'anticipation : seules les lignes jusqu'à `date` incluse restent ;
        - historique minimal : une crypto est éligible si elle a au moins
          `min_history_days` jours de prix jusqu'à `date`, et un prix à `date`.

        Pour que la règle soit juste dès le premier jour du backtest, charger les
        données au moins `min_history_days` jours avant le début (période de chauffe).
        """
        date = pd.Timestamp(date)
        if date not in self._prices.index:
            raise MissingDataError(f"aucune donnée au {date:%Y-%m-%d}")

        known_prices = self._prices.loc[:date]
        history_days = known_prices.notna().sum()  # nombre de jours de prix connus, par crypto
        has_price = known_prices.loc[date].notna()  # encore cotée à cette date ?
        eligible = history_days.index[(history_days >= min_history_days) & has_price]
        return MarketData(
            prices=known_prices[eligible],
            market_caps=self._market_caps.loc[:date, eligible],
            volumes=self._volumes.loc[:date, eligible],
        )


    
    def market_caps_at(self, date: str | pd.Timestamp, min_history_days: int) -> pd.Series:
        """Market caps à `date` des cryptos éligibles, pour classer ou pondérer par capitalisation.

        CoinGecko gratuit ne fournit que les 365 derniers jours : avant, on refuse
        (MarketCapUnavailableError), car prendre une market cap plus récente serait
        un biais d'anticipation. Les cryptos sans market cap ce jour-là sont retirées.
        À appeler uniquement si la stratégie a besoin des market caps.
        """
        date = pd.Timestamp(date)
        known_dates = self._market_caps.dropna(how="all").index
        if known_dates.empty:
            raise MissingDataError("aucune market cap sur la période chargée (CoinGecko : 365 derniers jours)")
        if date < known_dates[0]:
            raise MarketCapUnavailableError(date, known_dates[0])

        eligible = self.snapshot(date, min_history_days).prices.columns
        return self._market_caps.loc[date, eligible].dropna()