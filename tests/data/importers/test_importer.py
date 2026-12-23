"""Tests de DataImporter : contrat abstrait et Template Method load_market_data.

Les tests utilisent un faux importateur en mémoire (FakeImporter) :
aucun appel réseau, aucun fichier.

Lancer : python -m pytest tests/data/importers/test_importer.py -v
"""

import pandas as pd
import pytest

from crypto_backtest.data.importers.importer import DataImporter
from crypto_backtest.exceptions import MissingDataError


class FakeImporter(DataImporter):
    """Importateur de test.

    - bitcoin : coté du 01/01 au 10/01 ;
    - solana : coté seulement à partir du 05/01, dates dans le désordre ;
    - market caps : disponibles du 03/01 au 08/01 seulement.
    """

    def get_universe(self, theme=None):
        return ["bitcoin", "solana"]

    def get_prices(self, coin_id):
        if coin_id == "bitcoin":
            dates = pd.date_range("2026-01-01", "2026-01-10")
            return pd.DataFrame({"close": 100.0, "volume": 5e9}, index=dates)
        dates = pd.date_range("2026-01-05", "2026-01-12")
        return pd.DataFrame({"close": 10.0, "volume": 1e9}, index=dates[::-1])

    def get_market_caps(self, coin_id):
        dates = pd.date_range("2026-01-03", "2026-01-08")
        return pd.Series(1e9, index=dates)


def test_incomplete_importer_cannot_be_created():
    """Un importateur qui oublie une méthode abstraite est refusé à la création."""

    class IncompleteImporter(DataImporter):
        def get_universe(self, theme=None):
            return []

        def get_prices(self, coin_id):
            return pd.DataFrame()

        # get_market_caps oubliée

    with pytest.raises(TypeError, match="get_market_caps"):
        IncompleteImporter()


def test_prices_and_market_caps_share_the_same_sorted_dates():
    """Prix, volumes et market caps sont alignés, triés, bornes de la période incluses."""
    data = FakeImporter().load_market_data(["bitcoin", "solana"], "2026-01-02", "2026-01-11")

    assert data.prices.shape == data.market_caps.shape == data.volumes.shape
    assert data.prices.index.is_monotonic_increasing
    assert data.prices.index[0] == pd.Timestamp("2026-01-02")
    assert data.prices.index[-1] == pd.Timestamp("2026-01-11")


def test_missing_data_is_nan():
    """NaN avant la cotation d'une crypto et hors de la fenêtre des market caps."""
    data = FakeImporter().load_market_data(["bitcoin", "solana"], "2026-01-02", "2026-01-11")

    assert pd.isna(data.prices.loc["2026-01-04", "solana"])  # pas encore cotée
    assert data.prices.loc["2026-01-05", "solana"] == 10.0  # cotée
    assert data.volumes.loc["2026-01-05", "solana"] == 1e9
    assert pd.isna(data.market_caps.loc["2026-01-02", "bitcoin"])  # avant la fenêtre


@pytest.mark.parametrize(
    "coin_ids, start, end",
    [
        ([], "2026-01-01", "2026-01-10"),  # liste vide
        (["bitcoin"], "2027-01-01", "2027-02-01"),  # période sans aucun prix
    ],
    ids=["liste_vide", "periode_sans_prix"],
)
def test_load_market_data_raises_missing_data_error(coin_ids, start, end):
    """Plutôt que de livrer un tableau vide, on lève une erreur claire."""
    with pytest.raises(MissingDataError):
        FakeImporter().load_market_data(coin_ids, start, end)
