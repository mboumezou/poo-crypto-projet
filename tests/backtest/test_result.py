"""Test du point d'entrée public et des sorties sur les CSV fournis."""

from pathlib import Path

import pandas as pd
import pytest

from crypto_backtest import run_backtest


def test_end_to_end(tmp_path, monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    result = run_backtest({
        "start_date": "2026-01-01", "end_date": "2026-02-02",
        "universe": {"assets": ["bitcoin", "ethereum"]},
        "signal": {"type": "market_cap"}, "n_assets": 2,
        "weighting": {"type": "market_cap"},
        "constraints": {"max_weight": 0.6},
    })
    assert len(result.track_record) == 33
    assert len(result.target_weights) == 2
    assert len(result.turnover) == 1
    assert result.target_weights.max().max() == pytest.approx(0.6)
    assert "Rendement total" in str(result)
    assert "33 jours" in repr(result)
    result.export_csv(tmp_path)
    assert {file.stem for file in tmp_path.glob("*.csv")} == {
        "metrics", "track_record", "effective_weights", "target_weights", "turnover"
    }
    exported = pd.read_csv(tmp_path / "metrics.csv", index_col="metric")
    assert exported["value"].to_dict() == pytest.approx(result.compute_metrics())
    record = pd.read_csv(tmp_path / "track_record.csv")
    assert record["track_record"].tolist() == pytest.approx(result.track_record.tolist())


def test_documented_demo_is_reproducible(monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[2])
    # Ancien dictionnaire, sans les paramètres sur les données manquantes.
    result = run_backtest({
        "start_date": "2026-01-01", "end_date": "2026-12-22",
        "universe": {"theme": "decentralized-finance-defi"},
        "signal": {"type": "momentum", "lookback": 30}, "n_assets": 10,
        "weighting": {"type": "inverse_volatility", "lookback": 30},
        "constraints": {"max_weight": 0.30, "max_concentration": 0.15},
    })
    # Valeur finale annoncée dans le README.
    assert result.track_record.iloc[-1] == pytest.approx(91.88, abs=0.005)
    assert len(result.target_weights) == 12
