"""Interface publique du package de backtest."""

from .config import BacktestConfig
from .engine import BacktestEngine
from .result import BacktestResult

# Raccourci public : run_backtest(config) appelle la méthode de classe du moteur.
run_backtest = BacktestEngine.run_backtest


__all__ = [
    "BacktestConfig",
    "BacktestEngine",
    "BacktestResult",
    "run_backtest",
]
