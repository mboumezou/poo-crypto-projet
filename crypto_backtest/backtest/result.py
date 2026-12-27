"""Résultats d'un backtest, affichage et export."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from crypto_backtest.backtest.metrics import PerformanceMetrics


@dataclass(eq=False)
class BacktestResult:
    """Les poids, le turnover et le taux annuel sont exprimés en décimal."""

    track_record: pd.Series           # valeur du portefeuille à chaque clôture
    target_weights: pd.DataFrame      # cibles après contraintes, aux rebalancements
    effective_weights: pd.DataFrame   # poids quotidiens après les ordres
    turnover: pd.Series               # rotation hors investissement initial
    risk_free_rate: float = 0.0

    @property
    def start_date(self) -> pd.Timestamp:
        """Date de constitution du portefeuille."""
        return self.track_record.index[0]

    @property
    def end_date(self) -> pd.Timestamp:
        """Dernière date de valorisation."""
        return self.track_record.index[-1]

    def compute_metrics(self) -> dict:
        """Utilise le taux sans risque transmis par le moteur."""
        return PerformanceMetrics.compute_metrics(self.track_record, self.risk_free_rate)

    def __repr__(self) -> str:
        """Résumé compact lorsque le notebook affiche directement l'objet."""
        return (
            f"BacktestResult(du {self.start_date:%Y-%m-%d} au {self.end_date:%Y-%m-%d}, "
            f"{len(self.track_record)} jours, {len(self.target_weights)} allocations)"
        )

    def __str__(self) -> str:
        """Rapport lisible avec print(resultat)."""
        stats = self.compute_metrics()
        volatility = stats["annualized_volatility"]
        sharpe = stats["sharpe_ratio"]

        # Une série trop courte ne permet pas d'estimer la volatilité.
        vol_text = "N/D" if pd.isna(volatility) else f"{volatility:.2%}"
        sharpe_text = "N/D" if pd.isna(sharpe) else f"{sharpe:.4f}"

        return (
            f"Backtest du {self.start_date:%d/%m/%Y} au {self.end_date:%d/%m/%Y}\n"
            f"Valeur initiale         {self.track_record.iloc[0]:.2f}\n"
            f"Valeur finale           {self.track_record.iloc[-1]:.2f}\n"
            f"Rendement total         {stats['total_return']:.2%}\n"
            f"Rendement annualisé     {stats['annualized_return']:.2%}\n"
            f"Volatilité annualisée   {vol_text}\n"
            f"Taux sans risque annuel {self.risk_free_rate:.2%}\n"
            f"Ratio de Sharpe         {sharpe_text}\n"
            f"Maximum drawdown        {stats['max_drawdown']:.2%}"
        )

    def export_csv(self, directory: str | Path = "resultats") -> None:
        """Crée le dossier et remplace les cinq CSV du même nom s'ils existent."""
        folder = Path(directory)
        folder.mkdir(parents=True, exist_ok=True)

        # Conserver les données numériques sans l'arrondi de l'affichage.
        stats = pd.Series(self.compute_metrics(), name="value")
        stats.to_csv(folder / "metrics.csv", index_label="metric", na_rep="NaN")
        self.track_record.to_csv(folder / "track_record.csv", index_label="date")
        self.target_weights.to_csv(folder / "target_weights.csv", index_label="date")
        self.effective_weights.to_csv(folder / "effective_weights.csv", index_label="date")
        self.turnover.to_csv(folder / "turnover.csv", index_label="date")

    def plot(self) -> None:
        """Trace la valeur du portefeuille et son niveau initial."""
        # Matplotlib est nécessaire uniquement pour cette méthode.
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(self.track_record.index, self.track_record, color="#12635e", linewidth=1.6)
        ax.axhline(self.track_record.iloc[0], color="#64748b", linestyle="--",
                   label="Valeur initiale")
        ax.set_title("Évolution quotidienne du portefeuille", loc="left")
        ax.set_ylabel("Valeur du portefeuille")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(frameon=False)
        fig.tight_layout()
        plt.show()
