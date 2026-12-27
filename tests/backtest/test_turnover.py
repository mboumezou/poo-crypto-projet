"""Le turnover mesure les transactions réalisées lors d'un rebalancement."""

import pandas as pd
import pytest

from crypto_backtest.backtest.metrics import PerformanceMetrics


def test_portefeuille_inchange():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"B": 0.4, "A": 0.6})
    assert PerformanceMetrics.compute_turnover(before, after) == pytest.approx(0.0)


def test_reallocation_partielle():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"A": 0.5, "B": 0.5})
    assert PerformanceMetrics.compute_turnover(before, after) == pytest.approx(0.1)


def test_entree_et_sortie():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"A": 0.6, "C": 0.4})
    assert PerformanceMetrics.compute_turnover(before, after) == pytest.approx(0.4)


def test_remplacement_total():
    before = pd.Series({"A": 1.0})
    after = pd.Series({"B": 1.0})
    assert PerformanceMetrics.compute_turnover(before, after) == pytest.approx(1.0)
