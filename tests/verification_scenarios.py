"""Contrôle facultatif plus long. Lancer python -m tests.verification_scenarios."""

from itertools import product

from crypto_backtest import run_backtest


def main():
    themes = [None, "artificial-intelligence", "decentralized-finance-defi", "layer-1"]
    sizes = [5, 10, 15]
    frequencies = ["monthly", "weekly", "daily"]
    count = 0

    for theme, n, frequency in product(themes, sizes, frequencies):
        print(f"Vérification de {theme or 'marché'} avec {n} actifs en fréquence {frequency}")
        config = {
            "start_date": "2026-01-01",
            "end_date": "2026-12-22",
            "universe": {"theme": theme},
            "n_assets": n,
            "signal": {"type": "market_cap"},
            "weighting": {"type": "inverse_volatility", "lookback": 30},
            "constraints": {"max_weight": 0.30},
            "rebalance": frequency,
        }
        result = run_backtest(config)
        assert len(result.track_record) == 356
        assert result.target_weights.max().max() <= 0.30 + 1e-10
        assert result.target_weights.gt(0).sum(axis=1).eq(n).all()
        assert (result.effective_weights.sum(axis=1) - 1).abs().max() < 1e-10
        count += 1
    print(f"{count} scénarios validés.")


if __name__ == "__main__":
    main()
