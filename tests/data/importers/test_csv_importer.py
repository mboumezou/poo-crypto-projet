"""Tests de CsvImporter : relecture des fichiers CSV.

Chaque test écrit de petits fichiers dans un dossier temporaire (fixture
tmp_path de pytest), puis les relit : aucun fichier du projet n'est touché.

Lancer : python -m pytest tests/data/importers/test_csv_importer.py -v
"""

import pandas as pd
import pytest

from crypto_backtest.data.importers.csv_importer import CsvImporter
from crypto_backtest.exceptions import MissingDataError


@pytest.fixture
def data_folder(tmp_path):
    """Un mini dossier data_csv/ : un univers, puis prix et market caps de 2 cryptos."""
    for sub_folder in ("universes", "prices", "market_caps"):
        (tmp_path / sub_folder).mkdir()

    (tmp_path / "universes" / "layer-1.csv").write_text("coin_id\nbitcoin\nsolana\n")
    (tmp_path / "prices" / "bitcoin.csv").write_text(
        "date,close,volume\n2026-01-01,100.0,5.0e9\n2026-01-02,101.0,6.0e9\n2026-01-03,102.0,7.0e9\n"
    )
    (tmp_path / "prices" / "solana.csv").write_text(  # cotée un jour plus tard
        "date,close,volume\n2026-01-02,10.0,1.0e9\n2026-01-03,11.0,1.1e9\n"
    )
    (tmp_path / "market_caps" / "bitcoin.csv").write_text(
        "date,market_cap\n2026-01-02,2.0e12\n2026-01-03,2.1e12\n"
    )
    (tmp_path / "market_caps" / "solana.csv").write_text(
        "date,market_cap\n2026-01-02,5.0e10\n2026-01-03,5.1e10\n"
    )
    return tmp_path


def test_get_universe_reads_the_theme_file(data_folder):
    """L'univers d'un thème est relu depuis universes/<thème>.csv."""
    assert CsvImporter(data_folder).get_universe("layer-1") == ["bitcoin", "solana"]


def test_get_prices_returns_closes_and_volumes_indexed_by_date(data_folder):
    """Les prix sont un tableau clôture + volume, indexé par de vraies dates."""
    prices = CsvImporter(data_folder).get_prices("bitcoin")

    assert isinstance(prices.index, pd.DatetimeIndex)
    assert prices["close"].tolist() == [100.0, 101.0, 102.0]
    assert prices["volume"].tolist() == [5e9, 6e9, 7e9]


def test_missing_file_raises_missing_data_error(data_folder):
    """Un fichier absent lève notre MissingDataError, en gardant la cause d'origine."""
    with pytest.raises(MissingDataError, match="ethereum") as excinfo:
        CsvImporter(data_folder).get_prices("ethereum")

    assert isinstance(excinfo.value.__cause__, FileNotFoundError)


def test_load_market_data_works_from_csv(data_folder):
    """La Template Method de DataImporter fonctionne telle quelle avec les CSV."""
    importer = CsvImporter(data_folder)

    data = importer.load_market_data(importer.get_universe("layer-1"), "2026-01-01", "2026-01-03")

    assert data.prices.shape == (3, 2)
    assert pd.isna(data.prices.loc["2026-01-01", "solana"])  # pas encore cotée
    assert pd.isna(data.market_caps.loc["2026-01-01", "bitcoin"])  # pas de market cap ce jour-là
