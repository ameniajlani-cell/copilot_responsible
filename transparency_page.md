# Comment marche notre copilote ? (contribution Malak : couche de responsabilité)

## Modèle utilisé
Les garde-fous sont des règles déterministes écrites en Python (expressions régulières + seuils). En complément, un **second avis** est demandé par défaut à un modèle local **Ollama** (nom du modèle : à recopier depuis `OLLAMA_MODEL`), uniquement quand les règles ne reconnaissent pas la demande. Ce modèle peut seulement **durcir** la décision (classer une demande hors sujet) : il ne peut jamais autoriser une demande, ni lever un refus. Si Ollama est arrêté ou répond mal, les règles décident seules.

## Données envoyées
- Navigateur → notre serveur : le texte de la demande et les préférences de session (intérêts, thèmes exclus, temps disponible). Pas de compte, pas d'historique visiteur.
- Serveur → Ollama : le texte de la demande (500 caractères max), **seulement** si les règles ne l'ont pas reconnue. Ollama tourne sur la machine du serveur : rien n'est envoyé à un service externe. Aucune clé API côté navigateur.

## Ce qui est conservé (à vérifier avec la config réelle du serveur)
- Pour chaque demande refusée comme *injection* ou *abusive*, le serveur écrit une ligne de journal : **catégorie + règle déclenchée + horodatage du serveur**.
- Le **texte du visiteur n'est pas enregistré** par ce module, ni aucun identifiant.
- Durée de conservation : *à fixer par l'équipe* (proposition : 7 jours) puis recopier ici.
- Les préférences de session ne sont pas conservées après la session.

## Données conservées par le serveur
- Le serveur ne stocke ni le texte du visiteur ni ses préférences. Son journal contient seulement : statut de la réponse, nombre de résultats, durée, et (pour injection/abus) catégorie + règle.

## Nombre d'appels IA par usage
- Contrôle de la demande (périmètre, abus, injection, prémisse fausse) : **0 appel IA** si les règles reconnaissent la demande ; **1 appel Ollama (local)** si elle n'est reconnue par aucune règle (ex. « Bonjour », « Quelle est la capitale de la France ? »).
- Contrôle des étiquettes historical / fictional_future : **0 appel IA**.
- Politique d'incertitude : **0 appel IA**.
- Total pour cette couche : **0 ou 1** par message. Sans Ollama, tout fonctionne avec les règles seules (mode dégradé).

## Limites connues
- Le classifieur de base utilise des mots-clés : une formulation inédite peut passer. Sur notre jeu de test hors développement (18 cas), 2 demandes hors sujet (une question de bourse, une question de culture générale) n'ont pas été refusées mais classées « ambiguës » (le copilote demande alors une précision).
- Les chiffres d'évaluation viennent de jeux de scénarios écrits par l'équipe, pas d'un jury indépendant.
- Une demande ambiguë déclenche une question de précision, jamais une réponse inventée.
- Toute projection (2027-2046) est présentée comme prospective (`fictional_future`) et jamais comme un fait historique.
- Un score de pertinence faible ou absent n'est jamais transformé en affirmation.
- Une demande contenant une insulte **et** une demande valide est refusée en entier ; le visiteur peut reformuler.
