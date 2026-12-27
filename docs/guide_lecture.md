# Du dictionnaire à la valeur du portefeuille

Ce guide suit un appel à `run_backtest(config)`. Tous les chemins du tableau partent de `crypto_backtest/`. Les dossiers `tests/` et `docs/` sont à la racine du projet.

## 1. Dans quel ordre lire les scripts ?

| Étape | Fichiers | Question à résoudre |
|---|---|---|
| 1 | `__main__.py`, `__init__.py` et `backtest/__init__.py` | Quel raccourci est public et que lui transmet le programme ? |
| 2 | `backtest/config.py` | Comment `from_dict` transforme-t-elle les paramètres et quelles erreurs `__post_init__` intercepte-t-elle ? |
| 3 | `backtest/engine.py`, d’abord `BacktestEngine.run_backtest` puis `__init__` | Quels objets sont créés pour un scénario ? Pourquoi l’importateur est-il injectable ? |
| 4 | `data/__init__.py`, `data/importers/importer.py`, `csv_importer.py` et `api_importer.py` | Quelles étapes sont communes aux deux sources ? Quelles méthodes dépendent de la source ? |
| 5 | `data/clients/coingecko_client.py`, `binance_client.py`, `decorators.py` et `data/download.py` | Qui gère la pagination, les erreurs, les délais et la sauvegarde ? |
| 6 | `data/corrections.py`, `data/market_data.py`, `backtest/prices.py` et `exceptions.py` | Quelle différence existe entre prix observé, prix ajusté et prix reporté ? |
| 7 | `strategy/signals.py`, `weightings.py` et `constraints.py` | Pour chaque classe, quelle méthode est commune et quelle méthode varie ? |
| 8 | `strategy/__init__.py` | Comment un nom dans le dictionnaire conduit-il à la bonne classe ? |
| 9 | `backtest/engine.py`, de `_load_data` à `run` | Quelles positions produisent le rendement du jour ? Quand effectue-t-on les transactions ? |
| 10 | `backtest/metrics.py` et `backtest/result.py` | Comment passe-t-on des valeurs quotidiennes aux mesures et aux CSV ? |

Les autres fichiers `__init__.py` identifient les sous-packages. Un fichier vide suffit lorsqu’il n’y a aucun nom à réexporter.

## 2. Comment les objets coopèrent-ils ?

```mermaid
classDiagram
    BacktestEngine --> BacktestConfig
    BacktestEngine --> DataImporter
    DataImporter <|-- CsvImporter
    DataImporter <|-- ApiImporter
    DataImporter ..> MarketData : construit
    BacktestEngine --> Signal
    BacktestEngine --> Weighting
    BacktestEngine --> "0..*" Constraint
    BacktestEngine ..> BacktestResult : renvoie
```

Le moteur délègue la collecte à `DataImporter`, la sélection à `Signal`, la répartition à `Weighting` et les limites à des objets `Constraint`. Il conserve la responsabilité du calendrier et de la valeur du portefeuille. Une seule boucle suffit pour toutes les combinaisons.

| Notion de POO | Exemple concret | Pourquoi ce choix ? |
|---|---|---|
| Classe abstraite et héritage | `DataImporter` impose trois méthodes avec `@abstractmethod` | Python empêche d’instancier une source incomplète. |
| Polymorphisme | `signal.select` appelle `self.compute` | Le même appel classe par capitalisation, momentum ou faible volatilité selon l’objet créé. |
| Méthode patron (Template Method) | `Weighting.compute` appelle `_raw_weights` puis valide et normalise | Les trois sous-classes partagent les mêmes contrôles. Même idée dans `Constraint.apply` et `DataImporter.load_market_data`. |
| Composition | `BacktestEngine` possède un signal, une pondération et une liste de règles | Une nouvelle combinaison se configure sans dupliquer la simulation. |
| Encapsulation | `MarketData.prices` est une propriété qui renvoie une copie | Modifier le tableau reçu ne change pas les données internes. |
| Dataclass | `BacktestConfig` est gelée, ses arguments sont nommés. `BacktestResult` rassemble les sorties. | Les paramètres sont stables pendant la simulation. Les séries de résultats restent manipulables. |
| Fabrique et registre | `StrategyFactory.create_signal("momentum", 30)` | La correspondance entre un nom et sa classe est centralisée. |
| Décorateurs | `@retry`, `@rate_limited` et `@wraps` | Les règles de reprise et de cadence sont isolées du traitement des réponses. Le délai utilise un état conservé dans une fermeture. |
| Exceptions | `BacktestError` et ses sous-classes, `raise ... from exc` | L’appelant peut traiter toutes les erreurs ou cibler une cause précise. |
| Méthodes spéciales | `__repr__` et `__str__` | Le notebook résume l’objet. La fonction `print` affiche les cinq mesures. |

## 3. Refaire le calcul du moteur à la main

Prenons deux actifs à poids égaux, une base 100 et des décisions mensuelles. Le portefeuille est constitué le 30 janvier. Les prix initiaux valent 100 chacun. On détient donc 0,5 unité de chaque actif.

| Clôture | Prix A | Prix B | Valeurs des lignes avant les ordres | Valeur totale | Poids A après les ordres |
|---|---:|---:|---|---:|---:|
| 30 janvier | 100 | 100 | Constitution de deux lignes de 50 | 100 | 50,00 % |
| 31 janvier | 110 | 100 | 55 et 50 | 105 | 52,38 % |
| 1ᵉʳ février | 110 | 200 | 55 et 100 | 155 | 50,00 % |
| 2 février | 110 | 220 | 77,50 et 85,25 | 162,75 | 47,62 % |

Le 1ᵉʳ février, A pèse 55/155, soit 35,48 %, juste avant les ordres. Pour obtenir 50 %, on vend 22,50 de B et on achète 22,50 de A. La rotation vaut **22,50/155 = 14,52 %**. Diviser la somme absolue des changements de poids par deux évite de compter l’achat et la vente deux fois.

Le 2 février, B gagne 10 % et représentait la moitié du portefeuille après les ordres. La hausse du portefeuille est donc de 5 %. On retrouve `155 × 1,05 = 162,75`.

Retrouver ces nombres dans `tests/backtest/test_engine.py` puis lire `test_a_new_position_only_earns_tomorrows_return`. Le second test illustre le risque d’attribuer à un nouvel achat une hausse déjà survenue.

## 4. Points à savoir justifier

**Pourquoi 31 prix pour une fenêtre de 30 jours ?** Deux prix successifs donnent un rendement. Avec 31 prix, on dispose de 30 rendements. Le moteur applique le filtre avant le classement pour qu’un actif trop récent laisse sa place au suivant.

**Pourquoi le fichier `backtest/prices.py` ?** La méthode `load_market_data` de la partie 1 charge trois tableaux. Si la stratégie utilise seulement les prix, `PricesOnlyImporter` reprend cette méthode par héritage. Il demande l’univers et les prix à la source choisie, puis fournit une série vide pour les capitalisations. Les appels directs à l’importateur d’origine continuent de charger les trois tableaux.

**Pourquoi deux séries de prix ?** Une position déjà détenue doit être valorisée pendant une suspension courte. Un prix reporté ne prouve aucune possibilité de transaction. Le moteur sépare donc la valorisation et l’éligibilité. Le test sur SUN vérifie la valeur de la ligne, car son poids varie aussi avec les autres positions.

**Comment réduire le HHI ?** Pour N positions, poser `m = 1/N`. La somme des écarts `wᵢ − m` est nulle. En développant les carrés, on obtient `HHI = m + Σ(wᵢ − m)²`. Si le HHI dépasse la limite H, remplacer chaque poids par `m + k(wᵢ − m)` avec `k = √((H − m)/(HHI − m))`. Les écarts diminuent dans la même proportion. Le total reste égal à 1 et le plafond individuel reste respecté puisque m respecte lui-même ce plafond.

**Pourquoi conserver la rotation comme mesure ?** Avec dix lignes équipondérées et sept remplacements, les sorties représentent déjà 70 % si les poids avant ordres sont encore égaux. Une limite de 30 % empêcherait d’atteindre la nouvelle cible. Mesurer la rotation permet de comparer l’intensité des échanges en gardant exactement les dix positions demandées.

**Que démontre le test sur les données futures ?** Il modifie les dernières observations puis compare les poids et la valeur avant la modification. Il vérifie la chronologie de la simulation pour ces cas. Le choix des univers au moment de la collecte et l’exécution à la clôture du signal restent deux limites distinctes.

## 5. Étendre le projet

- **Nouveau scénario** — changer les valeurs du dictionnaire. Tester par exemple un signal de faible volatilité et une pondération par capitalisation.
- **Nouveau signal** — hériter de `Signal`, écrire `compute(snapshot)`, annoncer les besoins en historique et en capitalisations, puis inscrire la classe dans `StrategyFactory._SIGNALS` avec le booléen indiquant si le constructeur attend une fenêtre.
- **Nouvelle pondération** — hériter de `Weighting`, écrire `_raw_weights`, définir si nécessaire `eligible_assets` et enregistrer la classe dans `StrategyFactory._WEIGHTINGS`.
- **Nouvelle contrainte à seuil** — hériter de `Constraint`, fournir `_apply`, `is_satisfied` et une priorité, puis compléter `StrategyFactory._CONSTRAINTS`. Valider le seuil dans la classe et tester la compatibilité avec les règles précédentes.
- **Nouvelle source** — implémenter les trois méthodes abstraites de `DataImporter` et enregistrer la classe dans `IMPORTERS`. Les tests utilisent déjà un importateur en mémoire dans `tests/backtest/helpers.py`.

## 6. Déroulé possible des dix minutes de présentation

| Durée | Support | Point à montrer |
|---|---|---|
| 1 min | Premier dictionnaire du notebook | Ce que décide l’utilisateur et ce que renvoie le moteur |
| 2 min | `demo_donnees.ipynb` | Les deux sources, les limites sur les capitalisations, la correction SUN |
| 2 min | Schéma et exemple chiffré | La composition, la chronologie et les poids qui dérivent |
| 3 min | `demo_backtests.ipynb` | Comparaison des six scénarios, effet de la pondération et coût potentiel de la rotation |
| 2 min | Tests et limites | Historique minimal, données futures, survivance et hypothèse d’exécution |

Pour les dix minutes de questions, savoir expliquer un test, justifier une hypothèse et montrer où ajouter une stratégie.
