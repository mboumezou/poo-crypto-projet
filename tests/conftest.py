"""Fixtures pytest partagées par tous les tests."""

from pathlib import Path

import pytest


@pytest.fixture
def project_root(monkeypatch):
    """Se place à la racine du projet, où se trouvent les CSV livrés."""
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
