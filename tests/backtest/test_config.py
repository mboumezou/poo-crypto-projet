"""Contrat du dictionnaire fourni par l'utilisateur."""

from dataclasses import FrozenInstanceError

import pytest

from crypto_backtest.backtest import BacktestConfig
from crypto_backtest.exceptions import ConfigError


@pytest.fixture
def config():
    return {
        "start_date": "2026-01-01",
        "end_date": "2026-01-10",
        "n_assets": 2,
        "signal": {"type": "momentum"},
        "weighting": {"type": "equal"},
    }


def test_defaults_and_immutable_parameters(config):
    config["universe"] = {"assets": ["bitcoin", "ethereum"]}
    config["constraints"] = {"max_weight": None}
    params = BacktestConfig.from_dict(config)
    config["universe"]["assets"].clear()
    assert params.assets == ("bitcoin", "ethereum")
    assert params.build_constraints() == []
    assert params.source == "csv"
    assert params.initial_value == 100
    assert params.rebalance == "monthly"
    assert params.signal_lookback == 30
    with pytest.raises(FrozenInstanceError):
        params.n_assets = 5


def test_constraint_priority(config):
    config["constraints"] = {"max_concentration": 0.6, "max_weight": 0.7}
    rules = BacktestConfig.from_dict(config).build_constraints()
    assert [type(rule).__name__ for rule in rules] == ["MaxWeight", "MaxConcentration"]


@pytest.mark.parametrize("changes", [
    {"start_date": "01/01/2026"}, {"end_date": "2026-01-01"},
    {"n_assets": True}, {"initial_value": 0}, {"risk_free_rate": -1},
    {"signal": {"type": "momentum", "lookbak": 5}}, {"source": "test"},
    {"signal": {"type": "momentun"}}, {"weighting": {"type": "risk_parity"}},
    {"signal": {"type": "low_volatility", "lookback": 1}},
    {"universe": {"assets": ["a", "a"]}},
    {"universe": {"assets": ["a", "b"], "theme": "layer-1"}},
    {"constraints": {"max_weight": 0.4}},
    {"constraints": {"max_concentration": 0.49}},
    {"constraints": {"max_turnover": 0.3}},
    {"constraints": {"max_weight": float("nan")}},
])
def test_bad_parameters(config, changes):
    config.update(changes)
    with pytest.raises(ConfigError):
        BacktestConfig.from_dict(config)


def test_default_min_history_days(config):
    params = BacktestConfig.from_dict(config)
    assert params.min_history_days == 30
    assert params.min_data_ratio == 0.90
    assert params.max_fill_days == 3


@pytest.mark.parametrize("days, ratio, expected", [
    (30, 0.90, 33), (60, 0.90, 66), (90, 0.90, 100),
    (30, 0.95, 31), (30, 1, 30), (55, 0.55, 100),
])
def test_history_window(config, days, ratio, expected):
    config.update(min_history_days=days, min_data_ratio=ratio, max_fill_days=0)
    params = BacktestConfig.from_dict(config)
    assert params.history_window == expected
    assert params.max_fill_days == 0


@pytest.mark.parametrize("key, value", [
    ("min_history_days", 0), ("min_history_days", True),
    ("min_data_ratio", 0), ("min_data_ratio", -0.5), ("min_data_ratio", 1.01),
    ("min_data_ratio", float("inf")), ("min_data_ratio", float("nan")),
    ("min_data_ratio", True), ("max_fill_days", -1), ("max_fill_days", 1.5),
    ("max_fill_days", False), ("history_window", 30),
])
def test_invalid_history_parameters(config, key, value):
    config[key] = value
    with pytest.raises(ConfigError, match=key):
        BacktestConfig.from_dict(config)
