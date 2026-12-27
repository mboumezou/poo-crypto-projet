"""Métriques comparées à des calculs indépendants."""

from math import isnan, sqrt

import pandas as pd
import pytest

from crypto_backtest.backtest.metrics import PerformanceMetrics
from crypto_backtest.exceptions import MissingDataError


def test_five_metrics_with_nonzero_rate():
    values = pd.Series([100, 110, 99], index=pd.date_range("2026-01-01", periods=3))
    # Les rendements +10 % et -10 % ont une moyenne nulle.
    daily_vol = sqrt(0.1**2 + 0.1**2)
    daily_rate = 1.02**(1/365) - 1
    assert PerformanceMetrics.compute_metrics(values, 0.02) == pytest.approx({
        "total_return": -0.01,
        "annualized_return": 0.99**(365/2) - 1,
        "annualized_volatility": daily_vol * sqrt(365),
        "sharpe_ratio": -daily_rate / daily_vol * sqrt(365),
        "max_drawdown": -0.10,
    })


def test_undefined_ratios():
    values = pd.Series([100, 100, 100], index=pd.date_range("2026-01-01", periods=3))
    assert isnan(PerformanceMetrics.compute_metrics(values)["sharpe_ratio"])
    assert isnan(PerformanceMetrics.compute_metrics(values.iloc[:2])["annualized_volatility"])


def test_calendar_gap():
    values = pd.Series([100, 101], index=pd.to_datetime(["2026-01-01", "2026-01-03"]))
    with pytest.raises(MissingDataError):
        PerformanceMetrics.compute_metrics(values)
