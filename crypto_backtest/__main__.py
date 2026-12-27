"""Exemple reproductible en local avec python -m crypto_backtest."""

from crypto_backtest import run_backtest


class Demo:
    """Scénario d'exemple lancé depuis le terminal."""

    @staticmethod
    def main() -> None:
        """Lance le scénario, affiche le rapport et exporte les CSV."""
        config = {
            "start_date": "2026-01-01",
            "end_date": "2026-12-22",
            "source": "csv",
            "universe": {"theme": "decentralized-finance-defi"},
            "signal": {"type": "momentum", "lookback": 30},
            "n_assets": 10,
            "weighting": {"type": "inverse_volatility", "lookback": 30},
            "constraints": {"max_weight": 0.30, "max_concentration": 0.15},
            "rebalance": "monthly",
            "min_history_days": 30,
            "initial_value": 100,
            "risk_free_rate": 0.0,
        }
        result = run_backtest(config)
        print(result)
        result.export_csv("resultats")
        print("Cinq fichiers CSV enregistrés dans le dossier resultats/.")


if __name__ == "__main__":
    Demo.main()
