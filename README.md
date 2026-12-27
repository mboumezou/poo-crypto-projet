# Backtests de stratégies crypto long-only

Projet de programmation orientée objet · Paris Dauphine – PSL · M2 272 · 2026–2027

À partir d’un dictionnaire Python, `run_backtest` construit un indice de marché, un indice thématique ou une stratégie quantitative. Le portefeuille est investi à 100 % et valorisé chaque jour, week-ends compris. Les données fournies permettent de reproduire les résultats hors ligne.

**Pour découvrir le projet**, commencer par [demo_backtests.ipynb](demo_backtests.ipynb). Pour comprendre les classes et suivre un calcul à la main, lire le [guide de lecture](docs/guide_lecture.md). Le notebook [demo_donnees.ipynb](demo_donnees.ipynb) détaille les importateurs et les tests intermédiaires.

## 1. Installation et premier lancement

Décompresser l’archive. Ouvrir un terminal dans le dossier contenant ce README et `requirements.txt`. Les chemins des données sont relatifs à ce dossier. Le projet a été vérifié avec Python 3.12.16.

**macOS ou Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows avec PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Sur les deux systèmes**

```bash
python -m pip install -r requirements-dev.txt
python -m crypto_backtest
python -m pytest -q
```

La première commande installe les dépendances, pytest et le noyau IPython. Pour utiliser uniquement le moteur, `requirements.txt` suffit. Pour les notebooks, sélectionner l’interpréteur de `.venv` dans VS Code avec l’extension Jupyter ou dans un environnement Jupyter existant. Exécuter les cellules dans l’ordre.

La commande `python -m crypto_backtest` lance l’exemple ci-dessous. Le résultat attendu est **91,88 en base 100** pour 356 valorisations et 12 allocations. Elle régénère les cinq fichiers du dossier `resultats/`. Utiliser un autre dossier dans `export_csv` pour conserver plusieurs simulations.

## 2. Un dictionnaire pour définir un scénario

```python
from crypto_backtest import run_backtest

config = {
    "start_date": "2026-01-01",
    "end_date": "2026-12-22",
    "source": "csv",
    "universe": {"theme": "decentralized-finance-defi"},
    "signal": {"type": "momentum", "lookback": 30},
    "n_assets": 10,
    "weighting": {"type": "inverse_volatility", "lookback": 30},
    "constraints": {"max_weight": 0.30, "max_concentration": 0.15},
    "rebalance": "monthly",
    "min_history_days": 30,
    "min_data_ratio": 0.90,
    "max_fill_days": 3,
    "initial_value": 100,
    "risk_free_rate": 0.0,
}

resultat = run_backtest(config)
print(resultat)
print(resultat.target_weights.iloc[0].nlargest(10))
resultat.export_csv("resultats")
resultat.plot()
```

### Paramètres

| Clé | Rôle et valeurs | Défaut |
|---|---|---|
| `start_date`, `end_date` | Dates incluses `AAAA-MM-JJ`. Le début précède la fin. | Obligatoires |
| `n_assets` | Nombre entier de positions strictement positif | Obligatoire |
| `signal.type` | `market_cap`, `momentum` ou `low_volatility` | Obligatoire |
| `weighting.type` | `market_cap`, `equal` ou `inverse_volatility` | Obligatoire |
| `signal.lookback`, `weighting.lookback` | Fenêtres indépendantes en jours. Au moins 1 pour le momentum, 2 pour la volatilité. Ignorées par les règles sans fenêtre. | 30 chacune |
| `universe` | `{}` pour le marché, `{"theme": "layer-1"}` ou `{"assets": ["bitcoin", "ethereum"]}`. Choisir un seul mode. Identifiants CoinGecko uniques. | `{}` |
| `source` | `csv` pour les données livrées ou `api` pour une collecte en direct | `csv` |
| `constraints` | Dictionnaire facultatif. `max_weight` borne chaque poids. `max_concentration` borne le HHI. Omettre une clé ou lui donner la valeur `None` désactive la règle. | `{}` |
| `rebalance` | `daily` chaque jour, `weekly` chaque lundi ou `monthly` le premier jour du mois | `monthly` |
| `initial_value` | Valeur initiale strictement positive | 100 |
| `min_history_days` | Minimum de clôtures journalières réellement observées, entier strictement positif | 30 |
| `min_data_ratio` | Taux minimal de disponibilité, nombre fini dans ]0, 1] | 0,90 |
| `max_fill_days` | Ancienneté maximale d’une valeur de secours en jours calendaires, entier non négatif. Zéro désactive le report. | 3 |
| `risk_free_rate` | Taux annuel décimal supérieur à −1. Exemple de taux de 2 % avec `0.02` | 0 |

Le moteur classe les actifs éligibles par capitalisation disponible à la date de décision, par performance sur la fenêtre ou par volatilité croissante. Les ex æquo sont départagés par identifiant. La pondération utilise ensuite les capitalisations, des poids égaux ou l’inverse des volatilités, puis normalise à 100 %.

Avec N lignes, chaque plafond doit appartenir à l’intervalle [1/N, 1]. Le moteur plafonne les positions trop importantes et redistribue l’excédent au prorata des autres. Si le HHI (somme des poids au carré) reste trop élevé, il rapproche les poids de 1/N. Il vérifie les deux contraintes après cette opération. Ces limites s’appliquent aux dates de décision. Les poids effectifs peuvent les dépasser ensuite.

### Trois variantes à partir du premier exemple

```python
# Indice de marché par capitalisation, plafonné à 30 % par actif.
marche = config.copy()
marche["universe"] = {}
marche["signal"] = {"type": "market_cap"}
marche["weighting"] = {"type": "market_cap"}
marche["constraints"] = {"max_weight": 0.30}
indice = run_backtest(marche)

# Indice thématique des grandes capitalisations de la DeFi à poids égaux.
theme = marche.copy()
theme["universe"] = {"theme": "decentralized-finance-defi"}
theme["weighting"] = {"type": "equal"}
indice_defi = run_backtest(theme)

# Les deux actifs les moins volatils parmi trois, revus chaque lundi.
selection = config.copy()
selection["universe"] = {"assets": ["bitcoin", "ethereum", "solana"]}
selection["n_assets"] = 2
selection["signal"] = {"type": "low_volatility", "lookback": 60}
selection["weighting"] = {"type": "equal"}
selection["constraints"] = {}
selection["rebalance"] = "weekly"
portefeuille = run_backtest(selection)
```

## 3. Résultats sur le jeu livré

Du 1ᵉʳ janvier au 22 décembre 2026, 10 lignes, révision mensuelle, taux sans risque nul. Les indices pondérés par capitalisation sont plafonnés à 30 %. Les fenêtres quantitatives couvrent 30 jours. Les calculs et la figure sont reproductibles dans `demo_backtests.ipynb`.

| Stratégie | Rendement total | Annualisé | Vol. annualisée | Sharpe | Baisse maximale | Rotation moyenne |
|---|---:|---:|---:|---:|---:|---:|
| Marché, capitalisation | −46,87 % | −47,81 % | 52,22 % | −0,98 | −57,05 % | 2,23 % |
| DeFi, capitalisation | −33,27 % | −34,02 % | 62,87 % | −0,35 | −52,28 % | 7,49 % |
| DeFi, grandes capitalisations à poids égaux | −31,45 % | −32,17 % | 63,14 % | −0,30 | −54,75 % | 12,40 % |
| DeFi, faible volatilité à poids égaux | −24,30 % | −24,89 % | 48,26 % | −0,35 | −43,54 % | 50,62 % |
| DeFi, momentum à poids égaux | −12,30 % | −12,63 % | 57,86 % | 0,06 | −50,75 % | 69,24 % |
| DeFi, momentum pondéré en 1/vol | −8,12 % | −8,34 % | 54,32 % | 0,11 | −47,77 % | 75,03 % |

![Six trajectoires quotidiennes à la même échelle, de janvier à décembre 2026](docs/comparaison.png)

**Les six stratégies terminent en perte.** À sélection momentum identique, la pondération inverse de la volatilité avec contraintes réduit la perte de 4,19 points. Elle augmente la rotation moyenne de 5,80 points. La faible volatilité enregistre la plus petite baisse depuis un sommet. Ces écarts sont calculés avant arrondi.

### Sorties de BacktestResult

| Fichier et accès Python | Contenu |
|---|---|
| `track_record.csv` · `resultat.track_record` | Valeur quotidienne, constitution comprise |
| `target_weights.csv` · `resultat.target_weights` | Cibles après contraintes lors de chaque allocation |
| `effective_weights.csv` · `resultat.effective_weights` | Poids quotidiens après variation des prix et éventuels ordres |
| `turnover.csv` · `resultat.turnover` | Demi-somme des écarts absolus entre les poids avant et après ordres. Les entrées et sorties sont incluses. La constitution initiale est exclue. |
| `metrics.csv` · `resultat.compute_metrics()` | Cinq mesures numériques, rendements en décimal et Sharpe sans unité |

Pour `n` variations journalières et une valeur `V`, le rendement total est `V_fin / V_début − 1`. Son annualisation géométrique vaut `(V_fin / V_début) ** (365/n) − 1`. La volatilité utilise l’écart-type empirique des rendements simples, multiplié par √365. Le Sharpe annualisé utilise leur moyenne moins le taux journalier équivalent `(1 + taux_annuel) ** (1/365) − 1`, divisée par leur écart-type, puis multipliée par √365. Le maximum drawdown est le minimum de `V / sommet_passé − 1`. Une seule variation laisse la volatilité et le Sharpe indéfinis. Un écart-type nul laisse le Sharpe indéfini.

## 4. Données et choix de simulation

### Données locales ou collecte en direct

Le dossier `data_csv/` contient les CSV collectés le 23 décembre 2026. Ses quatre univers se recouvrent et représentent **142 actifs distincts**. Le marché général (`all.csv`) compte 48 actifs, `decentralized-finance-defi` 48, `layer-1` 62 et `artificial-intelligence` 36. Les dernières clôtures sont datées du 22 décembre. Les capitalisations commencent au plus tôt le 24 décembre 2025.

```python
from crypto_backtest.data import create_importer

local = create_importer("csv")
print(local.get_universe("layer-1")[:5])

# Après une nouvelle collecte, relire les fichiers téléchargés.
# donnees_recentes = create_importer("csv", folder="data_api")

# Facultatif, pour trouver les identifiants des thèmes en ligne.
# from pycoingecko import CoinGeckoAPI
# themes = CoinGeckoAPI().get_coins_categories_list()
# print([theme["category_id"] for theme in themes])
```

La source `api` utilise les identifiants de catégories pour demander à CoinGecko les membres, les paires et les capitalisations en USD. La liste complète des thèmes peut être consultée séparément avec l’exemple ci-dessus. Binance fournit les clôtures et volumes des paires USDT. Les bougies en cours sont écartées. La pagination des paires est explicite et celle des bougies est déléguée à `python-binance`. Le client CoinGecko espace les appels de 12 secondes dans un même processus. Le quota est partagé par IP. Une collecte complète peut prendre plus de 30 minutes.

Pour lancer une collecte facultative, exécuter `python -m crypto_backtest.data.download`. Les nouvelles données vont dans `data_api/`. Chaque source a son propre dossier par défaut : `data_csv/` pour `csv`, `data_api/` pour `api`. Même l’appel `ApiImporter("data_csv")` est redirigé vers `data_api/` depuis la racine du projet, pour protéger les CSV livrés. Le document de passation dans `docs/` décrit la première version de la collecte, où `data_csv/` s’appelait encore `data/`. Le [relevé de la partie 1](docs/modifications_partie_1.html) indique les changements.

### Éligibilité et données manquantes

Les seuils de **90 %** et de **3 jours** sont des conventions méthodologiques paramétrables choisies pour le projet. Un prix ou une capitalisation valide doit être strictement positif et fini. Les jours sont calendaires, y compris les dates absentes du tableau.

**Historique minimal.** Le moteur compte les clôtures réellement observées dans les `history_window = floor(min_history_days / min_data_ratio)` derniers jours, jour de décision inclus. Cette propriété est calculée automatiquement. Par défaut, il faut 30 observations sur 33 jours, dont la clôture du jour. Un actif coté depuis 30 jours avec 30 observations convient déjà. Une clôture reportée ne compte jamais. Le signal et la pondération ont ensuite chacun leurs propres besoins.

**Capitalisations.** L’offre gratuite du sujet couvre les 365 derniers jours glissants. Le moteur les demande uniquement si le signal ou la pondération les utilise. Sinon, `PricesOnlyImporter` réutilise le chargement de la partie 1 avec une série vide pour les capitalisations. Le moteur privilégie la capitalisation datée du jour, généralement à 00 h UTC. À défaut, il retient la dernière valeur valide des `max_fill_days` jours précédents, jamais une valeur future. Le classement et la pondération utilisent la même observation. Sans valeur exploitable, le candidat est écarté avant la sélection des N actifs. Une couverture qui commence après la date demandée déclenche `MarketCapUnavailableError` si la première date est identifiable. Une période sans capitalisations ou un nombre insuffisant de candidats déclenche `MissingDataError`.

**Momentum.** Pour un horizon L, le moteur calcule `P(t) / P(t−L) − 1`. Les prix intermédiaires peuvent manquer. Si le prix de départ manque, le moteur remonte au plus de `max_fill_days` jours à partir de t−L. Pour L = 30 et un délai de 3 jours, le prix à t−33 est accepté, ceux à t−34 et t−29 sont exclus du remplacement. Sans départ valide, le candidat est écarté.

**Volatilité.** La sélection par faible volatilité et la pondération inverse utilisent les mêmes L+1 dates théoriques. Un rendement exige deux clôtures observées sur deux jours consécutifs. Un trou intermédiaire fait donc perdre deux rendements. L’écart-type empirique (diviseur n−1) exige au moins `max(2, ceil(L × min_data_ratio))` rendements valides, soit 27 sur 30 par défaut. La pondération inverse exclut avant le classement les volatilités insuffisamment documentées, non finies ou inférieures ou égales à 10⁻¹².

### Chronologie d’une journée

1. **Avant le départ**, charger les jours antérieurs nécessaires à la fenêtre d’éligibilité, au signal, à la pondération et aux éventuels reports de capitalisation ou de prix de départ. Un momentum à 30 jours avec 3 jours de secours peut demander jusqu’à 33 jours avant la première décision.
2. **Au départ**, investir à la clôture du premier jour, même hors calendrier. Le rendement initial est absent. Le premier rendement couvre les deux premières clôtures.
3. **Chaque jour suivant**, valoriser les quantités détenues la veille. Les poids évoluent avec les prix. En cas de décision, utiliser les seules observations connues jusqu’à cette date, puis passer les ordres. Les nouveaux poids interviennent dans le rendement du lendemain.
4. **En cas de prix manquant**, conserver la clôture précédente pendant au plus `max_fill_days` jours calendaires pour valoriser une position détenue. Les prix bruts restent disponibles. Aucun achat ni vente sur un prix reporté. Si une position est suspendue, la révision entière est différée et recalculée au retour des prix. Au-delà de ce délai, `MissingDataError` interrompt le calcul. Le calendrier ne dépasse pas la plage de données chargée.
5. **Cas SUN**, les prix antérieurs au 18 juin 2021 sont divisés par 1 000 au chargement pour tenir compte de la redénomination. Le report des 15, 16 et 17 juin conserve la valeur de la ligne. Le 18 juin, la variation est mesurée par rapport au dernier prix ajusté.

Les erreurs du projet héritent de `BacktestError` dans `crypto_backtest/exceptions.py`. Une configuration invalide lève `ConfigError`, une défaillance réseau `ApiError`, un fichier absent ou une sélection trop petite `MissingDataError`. Les importateurs supposent les colonnes attendues présentes. Un CSV mal formé ou une réponse API inattendue peut encore déclencher une exception Python ou pandas.

### Limites d’interprétation

- **Biais de survivance.** Chaque univers initial provient du top 100 CoinGecko du marché ou du thème lors de la collecte, filtré pour exclure les stablecoins et les jetons adossés à l’or, puis restreint aux paires USDT disponibles sur Binance. Les actifs disparus ou sortis du classement peuvent manquer. Recalculer les scores historiques ne reconstitue pas les univers passés.
- **Exécution.** Le signal et les transactions utilisent la même clôture. C’est une hypothèse optimiste. Les frais, le glissement de prix et l’impact de marché sont ignorés. Une rotation moyenne élevée augmente la sensibilité à ces coûts.
- **Disponibilité.** Les prix reportés lissent la valorisation pendant une interruption et concentrent la variation à la reprise. Une capitalisation ancienne peut décaler le classement ou les poids. Le secours du momentum allonge parfois son horizon effectif. La volatilité peut sous-estimer le risque si les journées absentes correspondent à de fortes variations.
- **Périmètre.** Une configuration associe un signal de sélection à une pondération et à des contraintes. Un double classement successif nécessiterait un nouveau signal.

## 5. Architecture et vérification

| Emplacement | Responsabilité |
|---|---|
| `crypto_backtest/data/` | Clients, décorateurs, importateurs et objet `MarketData` |
| `crypto_backtest/strategy/` | Signaux, pondérations, contraintes et fabriques. `HistoryRules` y rassemble les règles sur les données manquantes, communes au signal et à la pondération. |
| `crypto_backtest/backtest/` | Configuration, calendrier, valorisation, métriques et résultats |
| `crypto_backtest/__main__.py` | Démonstration en ligne de commande |
| `tests/` | Tests hors ligne, données en mémoire et contrôles sur les CSV fournis |

Le moteur utilise la composition. Une même boucle convient aux trois familles de stratégies. Le [guide de lecture](docs/guide_lecture.md) détaille les interfaces, le rôle des classes abstraites et les étapes pour ajouter une règle.

```bash
python -m pytest -q
python -m pytest -q tests/backtest/test_missing_prices.py
python -m tests.verification_scenarios
```

La dernière commande est facultative et plus longue. Elle croise les quatre univers, trois tailles de portefeuille (5, 10, 15) et trois fréquences sur toute la période de démonstration. Chaque scénario sélectionne par capitalisation et pondère en inverse de volatilité, avec un plafond de 30 %. Les tests unitaires utilisent des données synthétiques et des réponses API simulées pour rester indépendants du réseau.
