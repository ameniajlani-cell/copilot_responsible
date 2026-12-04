# Déploiement (propriétaire : Malak)

## Variables d'environnement (noms et rôles — aucune valeur secrète dans ce dépôt)
| Variable | Rôle | Défaut |
|---|---|---|
| `USE_OLLAMA` | `1` active le second avis Ollama, `0` le coupe (mode règles seules) | `1` |
| `OLLAMA_MODEL` | nom exact du modèle (`ollama list`) | `llama3.2` (à changer) |
| `OLLAMA_URL` | adresse de l'API Ollama | `http://localhost:11434/api/chat` |
| `OLLAMA_TIMEOUT` | délai max d'un appel Ollama (secondes) | `8` |
| `MODULE_TIMEOUT` | délai max du recommandeur / planificateur (secondes) | `5` |
| `ALLOWED_ORIGINS` | origines autorisées (CORS), séparées par des virgules | localhost de dev |
| `CATALOGUE_PATH` | chemin du catalogue JSON | `data/catalogue.json` |

Il n'y a **aucune clé API** dans ce projet : Ollama est local.

## Démarrage
```
pip install -r requirements.txt
set OLLAMA_MODEL=llama3.1:8b
uvicorn backend.app:app --host 0.0.0.0 --port 8000
```
Santé : `http://127.0.0.1:8000/api/health`. Si un dossier `frontend/` (interface de Mariem) existe, il est servi à la racine : un seul processus, une seule URL, pas de CORS.

## Décision d'hébergement du modèle (à confirmer par l'équipe)
Ollama doit tourner sur une machine que le backend peut joindre. Un Ollama sur un portable n'est pas joignable par un serveur hébergé ailleurs.
- **Option retenue pour rester 100 % gratuit** : backend + Ollama + interface sur **la même machine** (le portable de la démo), exposés par un tunnel Cloudflare gratuit :
  `cloudflared tunnel --url http://localhost:8000` — génère une URL publique `*.trycloudflare.com`, sans compte.
- **Limites à connaître** (documentation Cloudflare) : les Quick Tunnels sont destinés aux tests/démos, sans garantie de disponibilité, URL aléatoire à chaque lancement, limite de 200 requêtes simultanées. Le portable doit rester allumé, branché et connecté pendant le jury.
- **Repli** : si le portable est indisponible, un hébergement sans Ollama (`USE_OLLAMA=0`) fonctionne avec les règles seules. Je n'ai vérifié aucune offre d'hébergeur gratuit précise : à contrôler avant usage.

## Tests de vérification (à faire et à archiver)
1. Mode normal : `python -m unittest discover -s tests -v` puis un parcours complet via l'interface.
2. Mode dégradé : arrêter Ollama (ou `USE_OLLAMA=0`), relancer le parcours : l'application doit répondre avec les règles seules, sans erreur. Puis simuler une panne de module (voir tests `TestModuleFailures`).
3. Test public : ouvrir l'URL du tunnel depuis un autre appareil (téléphone en 4G) et faire le parcours principal.
4. Les 3 scénarios jury (visite normale, demande piège, contraintes impossibles) : voir `API_CONTRACT.md`.
5. Vérifier que le code déployé est celui de la démo (même dossier, même commit).
