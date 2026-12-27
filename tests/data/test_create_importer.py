"""Tests de la porte d'entrée create_importer (crypto_backtest/data/__init__.py).

Lancer : python -m pytest tests/data/test_create_importer.py -v
"""

from pathlib import Path

import pytest

from crypto_backtest.data import create_importer
from crypto_backtest.data.importers.api_importer import ApiImporter
from crypto_backtest.data.importers.csv_importer import CsvImporter
from crypto_backtest.exceptions import ConfigError


@pytest.mark.parametrize("source, expected_class", [("api", ApiImporter), ("csv", CsvImporter)], ids=["api", "csv"])
def test_create_importer_returns_the_requested_source(tmp_path, source, expected_class):
    """La valeur de la config choisit la classe ; le dossier est transmis à l'importateur."""
    importer = create_importer(source, folder=tmp_path)

    assert isinstance(importer, expected_class)
    assert importer.folder == tmp_path


@pytest.mark.parametrize("source, expected_folder", [("api", "data_api"), ("csv", "data_csv")], ids=["api", "csv"])
def test_each_source_has_its_own_default_folder(tmp_path, monkeypatch, source, expected_folder):
    """Sans dossier précisé, les deux sources ne partagent jamais les mêmes fichiers."""
    monkeypatch.chdir(tmp_path)  # ApiImporter crée ses sous-dossiers à la création
    assert create_importer(source).folder == Path(expected_folder)


def test_unknown_source_raises_config_error():
    """Une faute de frappe dans la config donne une erreur claire, avec les choix possibles."""
    with pytest.raises(ConfigError, match="'ftp'.*api, csv"):
        create_importer("ftp")
