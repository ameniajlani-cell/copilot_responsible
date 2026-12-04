# Couche Responsible AI — Copilote du Musée des réussites de l'Humanité
Membre : Malak — Nuit de l'Info 2026 (défi « Copilote Responsable »).

## Installer Ollama (gratuit, local, sans clé API)
1. Installer Ollama depuis https://ollama.com puis lancer `ollama serve` (souvent déjà actif après installation).
2. Télécharger un petit modèle : `ollama pull <nom_du_modèle>` (vérifier sa licence sur sa page ollama.com).
3. Dire au projet quel modèle utiliser : `export OLLAMA_MODEL=<nom_du_modèle>` (Windows : `set OLLAMA_MODEL=...`).
4. Tester : `python -m responsible_ai.metrics --llm` et recopier ces chiffres-là dans la page de transparence.

Ollama est le chemin **par défaut** du projet. Si Ollama est arrêté, les règles décident seules : c'est le mode dégradé exigé par le défi.

## Lancer
```bash
python -m unittest discover -s tests -v    # 92 tests
python -m responsible_ai.metrics            # règles seules
python -m responsible_ai.metrics --llm      # avec Ollama lancé (ollama serve + modèle téléchargé)
```

## Fichiers
| Fichier | Rôle |
|---|---|
| responsible_ai/request_classifier.py | Catégorie de la demande (priorité : injection > abusive > false_premise > out_of_scope > in_scope/ambiguous) |
| responsible_ai/guardrails.py | `check_request()` : allow / clarify / warn / refuse + message + warnings + blocked_ids |
| responsible_ai/label_guard.py | Bloque les fiches sans statut, ou dont statut et année se contredisent ; avertit pour toute projection |
| responsible_ai/uncertainty.py | >0.75 assertif ; 0.45–0.75 prudent ; <0.45 question ; absent = inconnu |
| responsible_ai/llm_fallback.py | Second avis Ollama (par défaut) : ne peut que durcir ambiguous -> out_of_scope ; panne = règles seules |
| responsible_ai/metrics.py | P/R/F1, refus corrects, faux refus, confusion d'étiquettes |
| data/adversarial_scenarios.json | 31 scénarios de développement |
| data/heldout_scenarios.json | 18 scénarios écrits après les règles (le classifieur rate 2 cas : voir metrics_report.md) |

## Intégration
```python
# amont
from responsible_ai.llm_fallback import ollama_second_opinion
r = check_request(texte, llm_classifier=ollama_second_opinion)  # chemin par défaut du projet
if r.decision.value in ("refuse", "clarify"):
    return {"status": r.decision.value, "message": r.message}
# aval : retirer les fiches bloquées avant affichage
r = check_request(texte, recommendations=fiches, min_relevance=score_min)
fiches = [f for f in fiches if f["exhibit_id"] not in r.blocked_ids]
reponse["warnings"] = r.warnings
```
Configurer `logging` côté serveur pour le logger `"responsible_ai"` (les refus injection/abus y sont écrits, sans le texte du visiteur).

## Résultats (voir metrics_report.md, à relancer avant de citer un chiffre)
Développement (31) : tout à 1.0 — attendu, les règles ont été écrites avec ces cas.
Hors développement (18) : exactitude 0.89, refus corrects 0.67, 0 faux refus.

## Backend (FastAPI) — voir API_CONTRACT.md et DEPLOYMENT.md
```bash
pip install -r requirements.txt
set OLLAMA_MODEL=llama3.1:8b
uvicorn backend.app:app --reload
```
Puis http://127.0.0.1:8000/docs > POST /api/visit-plan > Try it out.
- `backend/app.py` : validation, contrôle amont, appels de modules avec timeout et validation de sortie, contrôle des fiches, assemblage.
- `backend/adapters.py` : `recommend()` est branché sur le moteur d'Ameni ; `plan()` reste le mock de Mariem ; contrats en tête de fichier.
- `backend/catalogue.py` + `data/catalogue.json` : catalogue (propriétaire : Ameni). Validation : `python -m backend.catalogue`.
- Tests : `python -m unittest discover -s tests -v` (92 tests, règles seules, sans Ollama).


---

# Documentation du module Ameni

# Ameni — moteur de recommandation d'expositions

Module **autonome, déterministe et sans dépendance externe** pour le *Copilote
responsable — Musée des réussites de l'Humanité*. Il répond uniquement à la
question d'Ameni : **quelles expositions correspondent aux intérêts du visiteur,
et pourquoi ?**

- **Pas de RAG documentaire** : le baseline utilise uniquement les métadonnées
  `category` et `tags` ; la version améliorée ajoute le titre, le niveau et la
  nouveauté de session.
- **Pas de planification** : `time_budget` / `time_budget_minutes` est validé
  puis volontairement ignoré par le ranking. Mariem décide de l'ordre, des
  trajets et de la faisabilité.
- **Pas de décision de sûreté** : Malak décide quand demander
  `only_historical: true`. Ameni applique ce filtre strict et étiquette toujours
  les projections fictives.
- **Session uniquement** : aucun compte, cookie, historique persistant, appel
  réseau ou écriture du profil visiteur.

## Démarrage rapide

Prérequis : **Python 3.10+**, bibliothèque standard uniquement.

```bash
# Tests unitaires et tests de contrat
python3 -m unittest discover -s tests -t . -v

# Évaluation réelle des deux versions (écrit results.json et RESULTS.md)
python3 -m evaluation.ameni.run_evaluation

# Démonstration des trois scénarios du jury
python3 -m examples.ameni_demo

# API JSON en ligne de commande
python3 -m ameni_recommender \
  --catalog data/ameni/exhibits.json \
  --profile examples/ameni_profile.json \
  --top-k 5

# Alternative historique demandée par la couche de sûreté
python3 -m ameni_recommender \
  --catalog data/ameni/exhibits.json \
  --profile examples/ameni_profile.json \
  --only-historical --top-k 5 --output recommendations.json
```

Installation facultative en mode package : `python3 -m pip install -e .`, puis
commande `ameni-recommend`.

## Interface Python

```python
import json
from ameni_recommender import recommend, recommend_baseline, recommend_diversified

with open("data/ameni/exhibits.json", encoding="utf-8") as stream:
    catalog = json.load(stream)

profile = {
    "interests": ["médecine", "environnement"],
    "excluded_topics": [],
    "preferred_depth": "intermediaire",
    "time_budget": 30,             # transmis au contrat, non utilisé par Ameni
    "visited_exhibits": [],
}

result = recommend(
    profile,
    catalog,
    {
        "algorithm": "v2_diversified",  # ou v1_baseline
        "top_k": 5,
        "only_historical": False,
        "min_relevance": 0.15,
        "mmr_lambda": 0.80,
    },
)

if result["status"] == "ok":
    for item in result["recommendations"]:
        print(item["rank"], item["title"], item["relevance_score"])
        print(item["explanation"])
        # Mariem reçoit ensuite ces candidates pour construire le parcours.
```

Les entrées peuvent être des dictionnaires ou les dataclasses validées
`VisitorProfile`, `Exhibit` et `RecommendationOptions`. Les formes `snake_case`
du contrat et les alias camelCase (`timeBudget`, `onlyHistorical`, etc.) sont
acceptés pour faciliter l'intégration JavaScript/Python.

### Options

| Option | Défaut | Rôle |
|---|---:|---|
| `algorithm` | `v2_diversified` | `v1_baseline` ou `v2_diversified` |
| `top_k` | 5 | Nombre maximal de candidates, entier >= 1 |
| `only_historical` | `false` | Exclut strictement tout `fictional_future` |
| `min_relevance` | 0.15 | Seuil dans `[0,1]`; une liste vide est préférable à une suggestion non pertinente |
| `mmr_lambda` | 0.80 | Poids de la pertinence dans MMR ; `1` désactive la diversité |

### Statuts

- `ok` : au moins une candidate est retournée ;
- `no_relevant_exhibits` : filtres trop stricts ou correspondance sous le seuil ;
- `no_interests` : le moteur ne devine pas les goûts du visiteur ;
- `empty_catalog` : aucune fiche exploitable.

Les avertissements internes sont structurés (`code`, `message`, parfois
`exhibit_ids`). Un identifiant de visite inconnu ou un niveau de détail non
reconnu ne fait pas planter le service.

## Conformité au contrat `POST /api/visit-plan`

La sortie brute d'Ameni est une sortie **interne de module**. Il ne faut pas la
renvoyer telle quelle à l'interface : ses statuts (`ok`, `no_interests`, etc.)
et ses avertissements objets ne sont pas le contrat HTTP public. Deux adapters
font la jointure sans empiéter sur Malak ou Mariem :

```python
from ameni_recommender import (
    ApiContractError,
    profile_from_api_request,
    recommend,
    to_visit_plan_response,
    unavailable_response,
)

try:
    profile = profile_from_api_request(request_json)
except ApiContractError as error:
    # Le backend transforme ce dictionnaire en HTTP 422.
    field_errors = error.errors
    raise

engine_result = recommend(
    profile,
    catalog,
    {
        "top_k": 5,
        # Décision interne de Malak, et non champ public de la requête :
        "only_historical": malak_requires_historical_only,
    },
)

response = to_visit_plan_response(
    engine_result,
    status=malak_final_status,          # success/partial/refused/...
    message=malak_message,
    itinerary=mariem_itinerary,
    total_duration_minutes=mariem_total,
    time_budget_minutes=profile.time_budget,
    warnings=malak_warnings,
    explanations=mariem_explanations,
)
```

En cas de panne ou de catalogue hors contrat, le backend peut utiliser
`unavailable_response("...")` plutôt que de renvoyer un faux succès vide.

### Requête publique acceptée

| Champ public | Traitement Ameni |
|---|---|
| `time_budget_minutes` | **Obligatoire**, entier `1..600`, mappé vers `time_budget` ; non utilisé pour le ranking |
| `interests` | Optionnel, 20 maximum, 80 caractères chacun |
| `excluded_topics` | Mêmes limites ; filtre strict avec les mêmes concepts FR/EN que le matching |
| `preferred_depth` | `beginner` → `decouverte`, `standard` → `intermediaire`, `detailed` → `approfondi` ; défaut `standard` |
| `visited_exhibits` | IDs exclus strictement du ranking |
| `text` | Taille `<= 500` contrôlée, mais **non transmis au moteur et non stocké** ; son sens et sa sûreté appartiennent à Malak |

Les concepts français/anglais fréquents sont alignés des deux côtés
(`médecine`/`medicine`/`health`, `environnement`/`environment`,
`espace`/`space`, etc.). `detailed` est désormais reconnu. Le pont de matching
est volontairement limité et auditable ; il ne remplace pas les tags du
catalogue et ne fusionne pas « médecine » et « santé » dans le calcul de
diversité.

**Texte libre seul** : si `interests` est vide mais que `text` contient une
demande exploitable, Malak doit soit fournir les intérêts extraits à Ameni,
soit décider le statut final. Ameni ne devine pas les goûts à partir de `text`
et ne prend pas la décision de sûreté.

### Branchement direct dans `backend/adapters.py`

Le backend de Malak appelle `recommend(profile)` et attend une **liste**
d'objets `{exhibit_id, rank, score, reason}`. L'adaptateur dédié évite de lui
renvoyer le dictionnaire interne d'Ameni :

```python
from ameni_recommender import recommend_for_backend

# `catalog_records` doit être le catalogue déjà validé par le backend,
# afin que les exhibit_id soient exactement ceux de Malak et Mariem.
def recommend(profile):
    return recommend_for_backend(profile, catalog_records, top_k=5)
```

Le helper laisse remonter les erreurs de catalogue : le backend les transforme
en `unavailable`, au lieu de les confondre avec une liste vide. Un profil sans
correspondance retourne simplement `[]`.

### Réponse publique produite

`to_visit_plan_response` renvoie exactement :

```text
status, message, recommendations[], itinerary[], total_duration_minutes,
warnings[], explanations[]
```

- `recommendations[]` contient `exhibit_id`, `rank`, `explanation`, `title`,
  `category`, `reality_status`, `year`, **`score`** (alias de
  `relevance_score`, sans exposer `score_breakdown`).
- `warnings[]` et `explanations[]` sont des **chaînes affichables**, pas des
  objets internes.
- Les projections reçoivent automatiquement l'avertissement « projection
  fictive, à présenter comme prospective, pas comme un fait ».
- `itinerary[]` et le total viennent de Mariem. L'adapter vérifie les champs,
  l'ordre, la positivité des durées et `total <= budget`.
- Un `success` exige des recommandations **et** un itinéraire complet. Un
  `refused`, `needs_clarification` ou `unavailable` ne laisse pas fuiter de
  recommandations ou d'explications internes.

Correspondance de statut si le backend ne fournit pas encore le statut final :

| Statut interne Ameni | Statut public |
|---|---|
| `ok` + itinéraire | `success` |
| `ok` sans itinéraire | `partial` |
| `no_interests` | `needs_clarification` |
| `no_relevant_exhibits` | `partial` |
| `empty_catalog` | `unavailable` |
| `refused` / `unavailable` | Décidés par Malak et passés explicitement |

## Algorithmes

### `v1_baseline` — TF-IDF transparent sur métadonnées

1. Un document = catégorie + tags d'une exposition, avec features unigrammes et
   bigrammes. **Les descriptions ne sont pas indexées** : ce n'est pas un index
   documentaire.
2. Pondération catégorie `2.0`, tag `1.0`, IDF lissé calculé sur le catalogue
   courant, normalisation L2. Les alias de matching FR/EN strictement listés
   dans `text.py` ajoutent seulement les formes manquantes (par exemple
   `health` peut être rapproché de `médecine` sans réécrire les tags).
3. Score = cosinus TF-IDF entre les intérêts et les métadonnées, dans `[0,1]`.
4. Tri décroissant stable ; l'ordre du catalogue départage les égalités.

### `v2_diversified` — score multi-signal + MMR

**Pré-filtres stricts**, dans cet ordre :

1. `visited_exhibits` ;
2. `excluded_topics` (correspondance de mots entiers/phrases dans catégorie,
   tags, titre ou description — « art » ne supprime pas « martien ») ;
3. `only_historical`, si demandé.

Signaux de pertinence :

- **intérêt** : catégorie, tags, puis titre. Un petit dictionnaire auditable
  gère quelques alias FR/EN (`maladies` → `médecine`, `IA` → `intelligence
  artificielle`, etc.) sans modèle sémantique caché. Le matching utilise des
  concepts FR/EN conservateurs ; la similarité MMR reste calculée sur les
  concepts du catalogue pour ne pas gonfler artificiellement la diversité.
  Le score est la moyenne
  des meilleures correspondances par intérêt. Une catégorie exacte vaut `1.0`,
  un tag exact `0.95`, un titre `0.45` au maximum. Une correspondance seulement
  partielle est plus faible. Le signal doit valoir au moins `0.20` ;
- **niveau** : `1.0` si identique, `0.5` si adjacent, `0` si opposé. Les niveaux
  reconnus sont `decouverte`, `intermediaire`, `approfondi` (et alias FR/EN) ;
- **nouveauté** : `1 - similarité maximale` avec les fiches déjà vues de la
  session. Sans historique de session valide, ce signal n'est pas inventé.

Le score brut est une moyenne pondérée renormalisée sur les signaux réellement
disponibles :

```text
intérêt = 0.78 ; niveau = 0.12 ; nouveauté = 0.10
relevance = somme(poids_disponibles × signaux) / somme(poids_disponibles)
```

Un signal absent n'est donc ni transformé en zéro, ni présenté comme connu. Le
score est **borné et interprétable, mais ce n'est pas une probabilité**. Une
fiche sans correspondance d'intérêt suffisante est écartée même si son niveau
ou sa nouveauté est élevé.

MMR sélectionne ensuite les candidates :

```text
MMR = 0.80 × relevance - 0.20 × redondance_maximale_avec_la_sélection
```

La redondance combine similarité des tags (80 %) et même catégorie (20 %).
`relevance_score` reste le score brut calibré ; le score MMR et la redondance
sont exposés séparément dans `score_breakdown`. L'algorithme est glouton,
déterministe et ne modifie pas le score de pertinence.

### Explicabilité et statuts de réalité

Chaque candidate contient :

- `relevance_score` et `score_breakdown` ;
- `reasons[]`, construites à partir des correspondances réelles ;
- `explanation`, qui commence par le statut de réalité puis joint les raisons ;
- `reality_status`, `reality_label` et `content_notice` ;
- les données de fiche nécessaires à Mariem (`room_id`, `visit_duration`, etc.).

Toute fiche `fictional_future` porte la mention **« Projection fictive »** et
**« ne décrit pas un fait historique »**. Aucun texte n'est généré par un LLM.

## Évaluation

Le jeu `data/ameni/evaluation_profiles.json` contient **30 scénarios annotés**
(20–40 était la cible de l'équipe) : intérêts uniques/multiples, exclusions,
expositions déjà vues, niveaux, faible correspondance, profil vide et mode
historique strict. Les grades 3/2/1 signifient très pertinent/pertinent/marginal.

Derniers résultats **effectivement exécutés** :

| Métrique | `v1_baseline` | `v2_diversified` |
|---|---:|---:|
| Precision@5 | 0.8960 | **0.9440** |
| Recall@5 | 0.6215 | **0.6494** |
| NDCG@5 | 0.8912 | **0.9414** |
| Diversité intra-liste | 0.7405 | **0.7723** |
| Couverture du catalogue | **0.9756** | 0.9024 |
| Statuts attendus | 30/30 | 30/30 |
| Violations de contrat | 0 | 0 |

La couverture plus faible de v2 est un **compromis assumé** : MMR évite les
listes redondantes et ne remplit pas les cinq places avec des fiches faibles.
Le rapport complet, scénario par scénario, est dans
[`evaluation/ameni/RESULTS.md`](evaluation/ameni/RESULTS.md). Les définitions
précises (Precision avec dénominateur `k`, grades >= 2 pour Precision/Recall,
gains exponentiels pour NDCG, distance de Jaccard des tags) sont dans
`ameni_recommender/metrics.py`.

Ces chiffres décrivent un petit jeu d'essai interne, **pas une étude
utilisateur** et ne doivent pas être présentés comme une performance générale.

## Arborescence

```text
ameni_recommender/
  engine.py          # filtres, baseline, score v2, MMR, explications
  api_contract.py    # adapter requête/réponse POST /api/visit-plan
  models.py          # contrats validés et alias d'intégration
  text.py            # normalisation FR/EN conservative
  metrics.py         # Precision, Recall, NDCG, diversité, couverture
  cli.py             # interface JSON sans dépendance
data/ameni/
  exhibits.json      # 32 fiches historiques + 9 fictions explicitement labelisées
  evaluation_profiles.json
  build_*.py         # reconstruction reproductible des données
evaluation/ameni/
  run_evaluation.py  # rejeu déterministe et contrôle des contrats
  results.json       # métriques réelles
  RESULTS.md         # rapport lisible
  demo_outputs.json  # sorties des scénarios jury
tests/ameni/         # tests unitaires, MMR, métriques, contrats et API
examples/             # profil et démonstration
```

## Limites connues

- La normalisation retire casse/accents/ponctuation mais ne fait pas de
  racinisation agressive ni de compréhension sémantique : la qualité des tags
  du catalogue reste importante. Les seuls synonymes reconnus sont les alias
  explicitement listés dans `text.py` ; `interpreted_as` les expose dans le
  détail du score.
- MMR est en `O(k × n)` similarités après scoring, adapté à un catalogue de
  musée ; une très grande collection demanderait un index de voisinage.
- Les niveaux et la nouveauté ne sont utilisés que s'ils sont disponibles.
- Les sources du catalogue de démonstration doivent être remplacées ou validées
  avec le catalogue officiel du musée avant le rendu.
- Les projections 2027–2046 sont des **fictions originales**, pas des prévisions.
