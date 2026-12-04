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
python -m unittest discover -s tests -v    # 45 tests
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
- `backend/adapters.py` : mocks à remplacer par Ameni (`recommend`) et Mariem (`plan`) ; contrats en tête de fichier.
- `backend/catalogue.py` + `data/catalogue.json` : catalogue (propriétaire : Ameni). Validation : `python -m backend.catalogue`.
- Tests : `python -m unittest discover -s tests -v` (45 tests, règles seules, sans Ollama).
