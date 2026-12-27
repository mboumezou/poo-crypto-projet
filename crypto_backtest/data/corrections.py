"""Corrections des données brutes de Binance, appliquées au chargement.

Les CSV du dossier data_csv/ restent une copie exacte de ce que Binance a renvoyé.
Les corrections sont appliquées par DataImporter.load_market_data, donc de la
même façon pour la source API et pour la source CSV. Toutes les corrections
connues sont listées ici, et nulle part ailleurs.
"""

import pandas as pd

# Redénominations : à partir de cette date, 1 ancien jeton = `ratio` nouveaux jetons.
# Binance ne corrige pas l'historique : sans ajustement, le prix semble chuter de 99,9 %.
REDENOMINATIONS = {
    "sun-token": ("2021-06-18", 1000),  # SUN : 1 ancien = 1 000 nouveaux (juin 2021)
}


def adjust_redenominations(coin_id: str, candles: pd.DataFrame) -> pd.DataFrame:
    """Met les prix d'avant une redénomination à l'échelle des nouveaux jetons.

    Comme pour le fractionnement d'une action : les clôtures d'avant la date sont
    divisées par le ratio. Les volumes, comptés en USDT, ne changent pas.
    """
    if coin_id not in REDENOMINATIONS:
        return candles
    first_new_day, ratio = REDENOMINATIONS[coin_id]
    adjusted = candles.copy()  # on ne modifie jamais le tableau reçu
    adjusted.loc[adjusted.index < first_new_day, "close"] /= ratio
    return adjusted
