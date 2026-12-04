# Évaluation réelle — moteur d'Ameni

Résultats produits par `python -m evaluation.ameni.run_evaluation`.
Aucun chiffre n'est saisi manuellement : ce fichier est régénéré depuis les sorties du moteur.

- Catalogue : **41 expositions** (32 historiques, 9 projections fictives).
- Scénarios annotés : **30**, dont **25 scénarios de classement** et **5 cas limites**.
- Profondeur : **k = 5** ; seuil de pertinence : **0.15** ; graine aléatoire : sans objet (moteur déterministe).

## Comparaison globale

| Métrique | v1_baseline | v2_diversified | Δ v2 - v1 |
|---|---:|---:|---:|
| Precision@5 | 0.8960 | 0.9440 | +0.0480 |
| Recall@5 | 0.6215 | 0.6494 | +0.0280 |
| NDCG@5 | 0.8912 | 0.9414 | +0.0502 |
| Diversité intra-liste | 0.7405 | 0.7723 | +0.0318 |
| Couverture du catalogue | 0.9756 | 0.9024 | -0.0732 |

La diversité est la distance de Jaccard moyenne entre ensembles de tags (0 pour une liste de moins de deux fiches). La couverture est la part des 41 fiches recommandées au moins une fois sur l'ensemble des scénarios de classement.

## Validité des contrats

| Contrôle | v1_baseline | v2_diversified |
|---|---:|---:|
| Statuts attendus respectés | 30/30 | 30/30 |
| Violations de filtres/contrat | 0 | 0 |

## Résultats par scénario

| Scénario | Type | P@5 v1 | P@5 v2 | NDCG@5 v1 | NDCG@5 v2 | Top v2 |
|---|---|---:|---:|---:|---:|---|
| S01_single_medecine | single_interest | 0.800 | 1.000 | 0.677 | 0.910 | H001, H008, H002, H025, F001 |
| S02_single_environnement | single_interest | 1.000 | 1.000 | 1.000 | 1.000 | H012, F008, H013, H014, H009 |
| S03_single_espace | single_interest | 1.000 | 1.000 | 1.000 | 0.878 | H018, H011, H023, H020, F005 |
| S04_single_intelligence_artificielle | single_interest | 1.000 | 1.000 | 0.984 | 0.954 | H024, F004, H025, H026, F008 |
| S05_multi_medecine_environnement | multi_interest | 0.800 | 1.000 | 0.786 | 1.000 | H001, H011, H010, H008, F003 |
| S06_multi_espace_physique | multi_interest | 1.000 | 1.000 | 1.000 | 0.917 | H023, H017, H020, H011, H015 |
| S07_multi_energie_climat | multi_interest | 1.000 | 1.000 | 1.000 | 1.000 | H010, F003, H009, F006, H012 |
| S08_multi_education_accessibilite | multi_interest | 1.000 | 1.000 | 1.000 | 0.991 | H030, F004, H031, F001, H029 |
| S09_multi_agriculture_alimentation | multi_interest | 0.600 | 0.600 | 1.000 | 1.000 | H003, F007, H005 |
| S10_exclusion_genetique | exclusions | 1.000 | 1.000 | 0.723 | 0.842 | H001, H008, H002, H025, F001 |
| S11_exclusion_energie | exclusions | 0.800 | 0.800 | 0.939 | 0.939 | H013, F008, H014, H011 |
| S12_exclusion_ia | exclusions | 1.000 | 1.000 | 0.903 | 0.828 | H011, H029, H023, H028, H007 |
| S13_visited_espace | visited_exhibits | 1.000 | 1.000 | 0.925 | 0.723 | H011, H020, H023, H031, F005 |
| S14_visited_medecine | visited_exhibits | 0.800 | 1.000 | 0.655 | 1.000 | F001, H007, H006, H025, H008 |
| S15_depth_decouverte_medecine | preferred_depth | 0.800 | 1.000 | 0.582 | 1.000 | H006, F001, H007, H002, H001 |
| S16_depth_approfondi_physique | preferred_depth | 0.800 | 0.800 | 1.000 | 0.963 | H016, H023, H017, H015 |
| S17_historical_trap_medecine | only_historical | 1.000 | 1.000 | 0.991 | 0.910 | H001, H008, H002, H025, H004 |
| S18_historical_environnement_climat | only_historical | 1.000 | 1.000 | 1.000 | 1.000 | H011, H010, H009, H013, H012 |
| S19_known_and_unknown_interest | low_match_component | 0.800 | 1.000 | 0.677 | 0.910 | H001, H008, H002, H025, F001 |
| S20_innovation_sociale_inclusion | multi_interest | 1.000 | 1.000 | 1.000 | 1.000 | H027, H029, H032, F004, H030 |
| S21_single_oceans | single_interest | 0.400 | 0.400 | 0.958 | 0.958 | H014, F008 |
| S22_droits_humains_equite | multi_interest | 1.000 | 1.000 | 1.000 | 1.000 | F009, H029, H008, H026, H032 |
| S23_unknown_preferred_depth | data_quality | 1.000 | 1.000 | 0.925 | 0.878 | H024, H007, H029, H026, H028 |
| S24_multi_climat_agriculture | multi_interest | 0.800 | 1.000 | 0.869 | 1.000 | F007, H010, H011, H005, F003 |
| S25_depth_intermediaire_numerique | preferred_depth | 1.000 | 1.000 | 0.688 | 0.936 | H026, H011, F004, H023, H029 |
| S26_all_medecine_excluded | exclusions_edge_case | 0.000 | 0.000 | 0.000 | 0.000 | — |
| S27_unknown_interest | low_match | 0.000 | 0.000 | 0.000 | 0.000 | — |
| S28_unrelated_interest | low_match | 0.000 | 0.000 | 0.000 | 0.000 | — |
| S29_no_interests | empty_profile | 0.000 | 0.000 | 0.000 | 0.000 | — |
| S30_historical_low_match | low_match | 0.000 | 0.000 | 0.000 | 0.000 | — |

## Limites de cette évaluation

- Les 30 profils sont des scénarios fictifs annotés pour ce prototype, pas une étude utilisateur.
- Les jugements non listés valent 0 ; les métriques mesurent ce jeu d'essai, pas la satisfaction réelle.
- Le seuil de pertinence est une heuristique bornée, pas une probabilité de satisfaction.
- La diversité ne compense jamais un filtre strict : exclusions, expositions vues et mode historique sont vérifiés séparément.
- Le temps de visite est volontairement ignoré par Ameni : la faisabilité de l'itinéraire appartient à Mariem.
