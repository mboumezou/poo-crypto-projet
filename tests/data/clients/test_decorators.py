"""Tests des décorateurs @rate_limited et @retry.

Lancer : python -m pytest tests/data/clients/test_decorators.py -v
"""

import time

import pytest

from crypto_backtest.data.clients.decorators import rate_limited, retry
from crypto_backtest.exceptions import ApiError, MissingDataError


def test_retry_tries_again_until_success():
    """Deux échecs passagers puis un succès : le résultat final est renvoyé."""
    calls = []

    @retry(exceptions=(ApiError,), times=3, delay=0)
    def flaky_call():
        calls.append(1)
        if len(calls) < 3:
            raise ApiError("coupure réseau")
        return "ok"

    assert flaky_call() == "ok"
    assert len(calls) == 3


def test_retry_reraises_after_the_last_attempt():
    """Si tous les essais échouent, l'erreur d'origine remonte à l'appelant."""
    calls = []

    @retry(exceptions=(ApiError,), times=3, delay=0)
    def always_failing():
        calls.append(1)
        raise ApiError("serveur indisponible")

    with pytest.raises(ApiError, match="serveur indisponible"):
        always_failing()
    assert len(calls) == 3


def test_retry_does_not_retry_definitive_errors():
    """Une erreur non listée (donnée inexistante) remonte dès le premier essai."""
    calls = []

    @retry(exceptions=(ApiError,), times=3, delay=0)
    def unknown_coin():
        calls.append(1)
        raise MissingDataError("crypto inconnue")

    with pytest.raises(MissingDataError):
        unknown_coin()
    assert len(calls) == 1


def test_rate_limited_waits_between_calls():
    """600 appels/min = 0,1 s minimum entre deux appels : 3 appels prennent >= 0,2 s."""

    @rate_limited(calls_per_minute=600)
    def api_call():
        return "ok"

    start = time.perf_counter()
    for _ in range(3):
        api_call()
    elapsed = time.perf_counter() - start

    assert elapsed >= 0.2
    assert api_call.__name__ == "api_call"  # @wraps conserve le nom
