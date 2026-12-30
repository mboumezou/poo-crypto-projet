"""Décorateurs des appels API : @rate_limited et @retry."""

import time
from functools import wraps


def rate_limited(calls_per_minute: int):
    """Impose un délai minimal entre deux appels de la fonction décorée.

    Exemple : @rate_limited(5) garantit au moins 12 s entre deux appels,
    pour respecter la limite gratuite de CoinGecko (5 appels par minute).
    """
    min_interval = 60 / calls_per_minute

    def decorator(func):
        last_call = None  # instant du dernier appel : None tant qu'aucun appel

        @wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal last_call
            if last_call is not None:
                wait = min_interval - (time.perf_counter() - last_call)
                if wait > 0:
                    time.sleep(wait)
            last_call = time.perf_counter()
            return func(*args, **kwargs)

        return wrapper

    return decorator


def retry(exceptions: tuple[type[Exception], ...], times: int = 3, delay: float = 1.0):
    """Relance la fonction décorée si elle lève une des exceptions listées.

    Entre deux essais, l'attente double : delay, puis 2 x delay, 4 x delay...
    (backoff exponentiel). Au dernier échec, l'erreur d'origine est relancée.
    Ne lister que des erreurs passagères : une erreur définitive (donnée
    inexistante) ne doit jamais être réessayée.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == times:
                        raise  # plus d'essai : on relance l'erreur d'origine
                    time.sleep(delay * 2 ** (attempt - 1))

        return wrapper

    return decorator
