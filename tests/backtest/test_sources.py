"""Compatibilité des backtests avec les importateurs de la partie 1."""

from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from crypto_backtest import run_backtest
from crypto_backtest.data import ApiImporter, create_importer


@pytest.mark.parametrize("folder", [None, "data_csv", "./data_csv", "collecte"])
def test_api_keeps_demo_files(tmp_path, monkeypatch, folder):
    monkeypatch.chdir(tmp_path)
    demo = Path("data_csv/market_caps/bitcoin.csv")
    demo.parent.mkdir(parents=True)
    demo.write_text("date,market_cap\n2026-01-01,10\n")
    if folder is None:
        api = create_importer("api")
    else:
        api = ApiImporter(folder)

    api._coingecko = Mock()
    api._coingecko.market_caps.return_value = pd.Series(
        [25], index=pd.DatetimeIndex(["2026-02-01"], name="date"), name="market_cap"
    )
    api.get_market_caps("bitcoin")
    expected = "collecte" if folder == "collecte" else "data_api"
    assert create_importer("csv").get_market_caps("bitcoin").tolist() == [10]
    assert create_importer("csv", expected).get_market_caps("bitcoin").tolist() == [25]


def test_momentum_with_prices_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = Path("data_csv/prices")
    folder.mkdir(parents=True)
    (folder / "bitcoin.csv").write_text(
        "date,close,volume\n2026-01-01,90,1\n2026-01-02,100,1\n2026-01-03,110,1\n"
    )
    result = run_backtest({
        "start_date": "2026-01-02", "end_date": "2026-01-03",
        "universe": {"assets": ["bitcoin"]}, "n_assets": 1,
        "signal": {"type": "momentum", "lookback": 1},
        "weighting": {"type": "equal"}, "min_history_days": 1,
    })
    assert result.track_record.tolist() == pytest.approx([100, 110])
