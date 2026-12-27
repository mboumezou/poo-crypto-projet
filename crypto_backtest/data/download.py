"""Télécharge une fois toutes les données de la partie 1 dans le dossier data_api/.

Lancer depuis la racine du projet :  python -m crypto_backtest.data.download
Durée : environ 30 minutes, à cause de la limite de CoinGecko (5 appels par minute).
Ensuite, on relit ces fichiers hors-ligne avec CsvImporter("data_api").
Les CSV livrés avec le projet, dans data_csv/, ne sont jamais modifiés.
"""

from tqdm import tqdm

from crypto_backtest.data.importers.api_importer import ApiImporter
from crypto_backtest.exceptions import BacktestError

# Thèmes téléchargés en plus du marché complet (identifiants CoinGecko de /coins/categories/list)
THEMES = ["layer-1", "decentralized-finance-defi", "artificial-intelligence"]


def main() -> None:
    importer = ApiImporter()

    # 1. Les univers : le marché complet (None), puis chaque thème (sans doublon dans coin_ids)
    coin_ids = []
    for theme in tqdm([None] + THEMES, desc="univers", unit="univers"):
        members = importer.get_universe(theme)
        tqdm.write(f"{theme or 'marché complet'} : {len(members)} cryptos")
        coin_ids += [coin_id for coin_id in members if coin_id not in coin_ids]

    # 2. Prix et market caps de chaque crypto : un échec est noté, le téléchargement continue
    failures = []
    progress = tqdm(coin_ids, desc="prix + market caps", unit="crypto")
    for coin_id in progress:
        progress.set_postfix_str(coin_id)  # crypto en cours, affichée au bout de la barre
        try:
            importer.get_prices(coin_id)
            importer.get_market_caps(coin_id)
        except BacktestError as exc:
            failures.append(coin_id)
            tqdm.write(f"{coin_id} : ÉCHEC ({exc})")  # tqdm.write écrit sans casser la barre

    print(f"terminé : {len(coin_ids) - len(failures)} cryptos téléchargées, échecs : {failures or 'aucun'}")


if __name__ == "__main__":
    main()
