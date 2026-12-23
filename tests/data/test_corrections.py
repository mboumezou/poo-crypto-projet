"""Tests des corrections de données brutes (crypto_backtest/data/corrections.py).

Lancer : python -m pytest tests/data/test_corrections.py -v
"""

import pandas as pd

from crypto_backtest.data.corrections import adjust_redenominations
from crypto_backtest.data.importers.csv_importer import CsvImporter

# Prix bruts de Binance autour de la redénomination de SUN (1 ancien = 1 000 nouveaux)
RAW_SUN = pd.DataFrame(
    {"close": [27.572, 0.03305], "volume": [5e6, 6e6]},
    index=pd.DatetimeIndex(["2021-06-14", "2021-06-18"], name="date"),
)


def test_prices_before_redenomination_are_divided_by_the_ratio():
    """Avant le 18/06/2021 : prix / 1 000. Après : inchangé. Volumes en USDT : inchangés."""
    adjusted = adjust_redenominations("sun-token", RAW_SUN)

    assert adjusted["close"].tolist() == [0.027572, 0.03305]
    assert adjusted["volume"].tolist() == [5e6, 6e6]
    assert RAW_SUN.loc["2021-06-14", "close"] == 27.572  # le tableau reçu n'est pas modifié


def test_other_coins_are_left_unchanged():
    """Une crypto sans redénomination connue ressort telle quelle."""
    adjusted = adjust_redenominations("bitcoin", RAW_SUN)

    assert adjusted["close"].tolist() == [27.572, 0.03305]


def test_load_market_data_corrects_the_raw_csv(tmp_path):
    """Le CSV reste brut, mais load_market_data livre des prix corrigés : plus de fausse chute."""
    for sub_folder in ("prices", "market_caps"):
        (tmp_path / sub_folder).mkdir()
    RAW_SUN.to_csv(tmp_path / "prices" / "sun-token.csv")
    (tmp_path / "market_caps" / "sun-token.csv").write_text("date,market_cap\n2021-06-18,1.0e8\n")

    data = CsvImporter(tmp_path).load_market_data(["sun-token"], "2021-06-01", "2021-06-30")

    daily_return = data.prices["sun-token"].pct_change().dropna().iloc[0]
    assert round(daily_return, 3) == 0.199  # +19,9 % en 4 jours, au lieu de -99,9 %
    assert pd.read_csv(tmp_path / "prices" / "sun-token.csv")["close"].iloc[0] == 27.572  # CSV brut
