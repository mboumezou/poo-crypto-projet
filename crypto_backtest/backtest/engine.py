"""Simulation quotidienne long-only, à la clôture UTC, sans frais de transaction."""

from math import isfinite

import pandas as pd

from crypto_backtest.backtest.config import BacktestConfig
from crypto_backtest.backtest.metrics import PerformanceMetrics
from crypto_backtest.backtest.prices import PricesOnlyImporter
from crypto_backtest.backtest.result import BacktestResult
from crypto_backtest.data import DataImporter, MarketData, create_importer
from crypto_backtest.exceptions import ConfigError, MissingDataError
from crypto_backtest.strategy import StrategyFactory
from crypto_backtest.strategy.constraints import Constraint
from crypto_backtest.strategy.history import HistoryRules


class BacktestEngine:
    """Le moteur gère le calendrier et la valorisation, la stratégie choisit les poids."""

    def __init__(self, config: BacktestConfig, importer: DataImporter | None = None):
        self.config = config
        self.signal = StrategyFactory.create_signal(config.signal, config.signal_lookback)
        self.weighting = StrategyFactory.create_weighting(
            config.weighting, config.weighting_lookback
        )
        self.constraints = config.build_constraints()

        self.history = HistoryRules(config.min_data_ratio, config.max_fill_days)
        self.signal.history = self.history
        self.weighting.history = self.history
        self.needs_market_caps = self.signal.needs_market_caps or self.weighting.needs_market_caps

        # Jour de décision inclus. Le départ du momentum peut reculer de max_fill_days.
        self.required_history = max(
            config.history_window,
            self.signal.lookback + 1 + config.max_fill_days,
            self.weighting.lookback + 1,
        )

        # Un importateur en mémoire peut être fourni pour les tests.
        if importer is None:
            importer = create_importer(config.source)
        if not self.needs_market_caps:
            importer = PricesOnlyImporter(importer)
        self.importer = importer

    def _load_data(self) -> MarketData:
        """Charge aussi les clôtures nécessaires avant le premier investissement."""
        config = self.config
        if config.assets is None:
            assets = self.importer.get_universe(config.theme)
        else:
            assets = list(config.assets)

        warmup = self.required_history - 1
        start = pd.Timestamp(config.start_date) - pd.Timedelta(days=warmup)
        return self.importer.load_market_data(assets, start, config.end_date)

    def _is_rebalance_day(self, date: pd.Timestamp) -> bool:
        """Après le premier investissement, suivre le calendrier civil UTC."""
        if self.config.rebalance == "daily":
            return True
        if self.config.rebalance == "weekly":
            return date.weekday() == 0  # lundi
        return date.day == 1  # premier jour du mois

    def _has_enough_prices(self, prices: pd.DataFrame, date: pd.Timestamp) -> pd.Series:
        """Indique par actif si l'historique suffit et si la clôture du jour est observée."""
        # Une date absente ne compte pas et ne repousse pas le début de la fenêtre.
        start = date - pd.Timedelta(days=self.config.history_window - 1)
        observed = self.history.valid_values(prices.loc[start:date])

        enough = observed.count() >= self.config.min_history_days
        tradable = observed.loc[date].notna()
        return enough & tradable

    def _usable_market_caps(self, data: MarketData, date: pd.Timestamp) -> pd.Series:
        """Capitalisation du jour ou, à défaut, dernière valeur assez récente par actif."""
        known_caps = data.market_caps.loc[:date]
        caps = self.history.last_valid(known_caps, date)
        if caps.isna().all():
            # Conserver le diagnostic de la partie 1 si la couverture est dépassée.
            data.market_caps_at(date, self.config.min_history_days)
        return caps

    def _eligible_snapshot(self, data: MarketData, date: pd.Timestamp) -> MarketData:
        """Réunit, avant le classement, les seuls actifs utilisables par la stratégie."""
        snapshot = data.snapshot(date, self.config.min_history_days)
        prices = snapshot.prices
        market_caps = snapshot.market_caps
        eligible = self._has_enough_prices(prices, date)

        if self.needs_market_caps:
            # La sélection et la pondération liront exactement les mêmes valeurs.
            # La property renvoie une copie : les données chargées restent intactes.
            caps = self._usable_market_caps(data, date)[prices.columns]
            market_caps.loc[date] = caps
            eligible = eligible & caps.notna()

        candidates = prices.columns[eligible]
        assets = self.weighting.eligible_assets(prices[candidates])
        if len(assets) < self.config.n_assets:
            raise MissingDataError(
                f"{len(assets)} actifs éligibles pour {self.config.n_assets} demandés. "
                f"Il faut {self.config.min_history_days} clôtures "
                f"sur {self.config.history_window} jours "
                "dont celle du jour, et les données requises par la stratégie."
            )
        return MarketData(
            prices=prices[assets],
            market_caps=market_caps[assets],
            volumes=snapshot.volumes[assets],
        )

    def _rebalance(self, data: MarketData, date: pd.Timestamp) -> pd.Series:
        """Les signaux et les pondérations ne voient que les données connues à date."""
        try:
            snapshot = self._eligible_snapshot(data, date)
            assets = self.signal.select(snapshot, self.config.n_assets)
            raw_weights = self.weighting.compute(snapshot, assets)
            weights = Constraint.apply_all(raw_weights, self.constraints)
        except ConfigError as exc:
            raise ConfigError(f"Rebalancement du {date:%Y-%m-%d} : {exc}") from exc
        except MissingDataError as exc:
            raise MissingDataError(f"Rebalancement du {date:%Y-%m-%d} : {exc}") from exc

        # Les positions nulles n'ont pas besoin de prix le lendemain.
        return weights[weights > 0]

    def _check_prices(self, prices: pd.Series, date: pd.Timestamp) -> None:
        """Refuse une valorisation impossible, y compris au-delà du délai de report."""
        for asset, price in prices.items():
            if pd.isna(price):
                raise MissingDataError(
                    f"{asset} au {date:%Y-%m-%d} : plus de "
                    f"{self.config.max_fill_days} jours sans clôture."
                )
            if not isfinite(price) or price <= 0:
                raise MissingDataError(f"Prix invalide pour {asset} au {date:%Y-%m-%d}.")

    def run(self) -> BacktestResult:
        """Valorise d'abord les positions de la veille, puis passe les ordres du jour."""
        data = self._load_data()
        dates = pd.date_range(self.config.start_date, self.config.end_date, freq="D")
        observed = data.prices
        prices = PricesOnlyImporter.valuation_prices(observed, self.config.max_fill_days)
        observed = observed.reindex(dates)

        # Ne pas prolonger artificiellement la période couverte par les données.
        missing = dates.difference(prices.index)
        if not missing.empty:
            raise MissingDataError(f"Clôture absente le {missing[0]:%Y-%m-%d}.")

        # Jour initial : aucun rendement avant la constitution du portefeuille.
        first = dates[0]
        weights = self._rebalance(data, first)
        self._check_prices(observed.loc[first, weights.index], first)
        value = self.config.initial_value

        values = {first: value}
        targets = {first: weights}
        holdings = {first: weights}
        turnover = {}
        pending = False

        for i in range(1, len(dates)):
            yesterday = dates[i - 1]
            today = dates[i]

            # 1. Seuls les actifs détenus à la clôture précédente rapportent aujourd'hui.
            old_prices = prices.loc[yesterday, weights.index]
            new_prices = prices.loc[today, weights.index]
            self._check_prices(new_prices, today)

            # 2. La valeur de chaque ligne évolue avec son prix.
            growth = new_prices / old_prices  # 1 + rendement de chaque actif
            positions = weights * growth
            portfolio_growth = positions.sum()
            value = value * portfolio_growth
            if not isfinite(value) or value <= 0:
                raise MissingDataError(f"Valorisation invalide au {today:%Y-%m-%d}.")

            # 3. Poids effectifs juste avant les ordres, après variation des prix.
            weights = positions / portfolio_growth

            # 4. Les nouveaux poids s'appliqueront au rendement du lendemain.
            # Si une ligne détenue n'est pas négociable, différer tous les ordres.
            # Recalculer les cibles au retour des cotations, sans anticiper la reprise.
            if self._is_rebalance_day(today):
                pending = True
            if pending and observed.loc[today, weights.index].notna().all():
                before = weights
                weights = self._rebalance(data, today)
                self._check_prices(observed.loc[today, weights.index], today)
                targets[today] = weights
                turnover[today] = PerformanceMetrics.compute_turnover(before, weights)
                pending = False

            values[today] = value
            holdings[today] = weights

        # Un zéro signifie ici « actif non détenu ». Aucun prix n'est remplacé par zéro.
        return BacktestResult(
            track_record=pd.Series(values, name="track_record", dtype=float),
            target_weights=self._weights_table(targets, prices.columns),
            effective_weights=self._weights_table(holdings, prices.columns),
            turnover=pd.Series(turnover, name="turnover", dtype=float),
            risk_free_rate=self.config.risk_free_rate,
        )

    @staticmethod
    def _weights_table(history: dict, assets: pd.Index) -> pd.DataFrame:
        """Une ligne par date et une colonne par actif de l'univers."""
        table = pd.DataFrame(history).T
        return table.reindex(columns=assets).fillna(0.0)

    @classmethod
    def run_backtest(cls, config: dict) -> BacktestResult:
        """Point d'entrée unique pour lancer la simulation depuis un dictionnaire."""
        params = BacktestConfig.from_dict(config)
        engine = cls(params)
        return engine.run()
