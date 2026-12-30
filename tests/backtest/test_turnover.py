"""Le turnover mesure les transactions réalisées lors d'un rebalancement."""

import pandas as pd
import pytest

from crypto_backtest.backtest.metrics import compute_turnover


def test_unchanged_portfolio():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"B": 0.4, "A": 0.6})
    assert compute_turnover(before, after) == pytest.approx(0.0)


def test_partial_reallocation():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"A": 0.5, "B": 0.5})
    assert compute_turnover(before, after) == pytest.approx(0.1)


def test_entry_and_exit():
    before = pd.Series({"A": 0.6, "B": 0.4})
    after = pd.Series({"A": 0.6, "C": 0.4})
    assert compute_turnover(before, after) == pytest.approx(0.4)


def test_full_replacement():
    before = pd.Series({"A": 1.0})
    after = pd.Series({"B": 1.0})
    assert compute_turnover(before, after) == pytest.approx(1.0)
