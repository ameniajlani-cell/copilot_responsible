import json
import heapq
from pathlib import Path

BASE_DIR = Path(__file__).parent


# Algorithme Dijkstra
def distance_minimale(graphe, depart, arrivee, salles_fermees=None):

    if salles_fermees is None:
        salles_fermees = []

    if depart in salles_fermees or arrivee in salles_fermees:
        return float("inf")

    if depart not in graphe or arrivee not in graphe:
        return float("inf")

    file = [(0, depart)]
    visites = set()

    while file:

        distance, salle = heapq.heappop(file)

        if salle in visites:
            continue

        visites.add(salle)

        if salle == arrivee:
            return distance

        for voisin, duree in graphe[salle].items():

            if voisin not in visites and voisin not in salles_fermees:

                nouvelle_distance = distance + duree

                heapq.heappush(
                    file,
                    (nouvelle_distance, voisin)
                )

    return float("inf")


# Algorithme Greedy
def planifier_parcours(expositions, graphe, temps_max,
                       salles_fermees=None,
                       mode="equilibre",
                       exposition_prioritaire=None):

    if mode not in ["rapide", "equilibre", "pertinence"]:
        raise ValueError("Mode de parcours inconnu")

    if temps_max < 0:
        raise ValueError("Le temps doit etre positif ou nul")

    parcours = []
    explanations = []
    warnings = []

    temps_total = 0
    position = "entree"

    restantes = expositions.copy()

    priority_satisfied = None if exposition_prioritaire is None else False

    # Verifier l'exposition prioritaire
    if exposition_prioritaire is not None:

        prioritaire = next(
            (e for e in restantes
             if e["exhibit_id"] == exposition_prioritaire),
            None
        )

        if prioritaire is None:

            warnings.append(
                "Exposition prioritaire inconnue ou non recommandee."
            )

        else:

            trajet = distance_minimale(
                graphe,
                position,
                prioritaire["room_id"],
                salles_fermees
            )

            if trajet == float("inf"):

                warnings.append(
                    "Exposition prioritaire inaccessible."
                )

            elif trajet + prioritaire["visit_duration"] > temps_max:

                warnings.append(
                    "Temps insuffisant pour l'exposition prioritaire."
                )

    # Construire le parcours
    while restantes:

        meilleur = None
        meilleure_priorite = -1

        for expo in restantes:

            trajet = distance_minimale(
                graphe,
                position,
                expo["room_id"],
                salles_fermees
            )

            # Ignorer les salles inaccessibles
            if trajet == float("inf"):
                continue

            cout = trajet + expo["visit_duration"]

            if temps_total + cout <= temps_max:

                # Donner la priorite a l'exposition obligatoire
                if not parcours and expo["exhibit_id"] == exposition_prioritaire:

                    priorite = float("inf")

                elif mode == "rapide":

                    priorite = 1 / max(cout, 1)

                elif mode == "pertinence":

                    priorite = expo["score"]

                else:

                    priorite = expo["score"] / max(cout, 1)

                if priorite > meilleure_priorite:

                    meilleure_priorite = priorite
                    meilleur = expo
                    meilleur_trajet = trajet
                    meilleur_cout = cout

        if meilleur is None:
            break

        temps_total += meilleur_cout

        parcours.append({
            "exhibit_id": meilleur["exhibit_id"],
            "title": meilleur["title"],
            "room_id": meilleur["room_id"],
            "visit_duration": meilleur["visit_duration"],
            "travel_duration": meilleur_trajet,
            "reality_status": meilleur["reality_status"]
        })

        # Expliquer les choix
        if meilleur["exhibit_id"] == exposition_prioritaire:

            priority_satisfied = True
            raison = "exposition prioritaire demandee par le visiteur"

        elif mode == "rapide":

            raison = "cout de visite et deplacement minimal"

        elif mode == "pertinence":

            raison = "meilleur score de pertinence"

        else:

            raison = "meilleur rapport pertinence/temps"

        explanations.append(
            f"{meilleur['title']} : {raison} "
            f"parmi les choix possibles, "
            f"pour un cout de {meilleur_cout} minutes."
        )

        position = meilleur["room_id"]

        restantes.remove(meilleur)

    # Expliquer les expositions non selectionnees
    for expo in restantes:

        trajet = distance_minimale(
            graphe,
            position,
            expo["room_id"],
            salles_fermees
        )

        if trajet == float("inf"):

            warnings.append(
                f"{expo['title']} : salle inaccessible."
            )

        else:

            warnings.append(
                f"{expo['title']} : temps restant insuffisant."
            )

    # Determiner le statut du parcours
    if not parcours:

        status = "no_route"

        warnings.append(
            "Aucune exposition ne peut etre proposee "
            "avec ces donnees et contraintes."
        )

    elif restantes:

        status = "partial"

    else:

        status = "success"

    return {
        "mode": mode,
        "priority_exhibit": exposition_prioritaire,
        "priority_satisfied": priority_satisfied,
        "itinerary": parcours,
        "total_duration": temps_total,
        "remaining_time": temps_max - temps_total,
        "explanations": explanations,
        "warnings": warnings,
        "status": status
    }


# Tester le programme
if __name__ == "__main__":

    # Charger les expositions
    with open(BASE_DIR / "catalogue_test.json", encoding="utf-8") as fichier:
        expositions = json.load(fichier)

    # Charger le graphe
    with open(BASE_DIR / "museum_graph.json", encoding="utf-8") as fichier:
        graphe = json.load(fichier)

    # Tester les trois modes
    for mode in ["rapide", "equilibre", "pertinence"]:

        print("\nPARCOURS :", mode)

        resultat = planifier_parcours(
            expositions,
            graphe,
            30,
            [],
            mode
        )

        print(json.dumps(
            resultat,
            indent=4,
            ensure_ascii=False
        ))

    # Tester une exposition prioritaire
    print("\nTEST : Robotique prioritaire")

    resultat = planifier_parcours(
        expositions,
        graphe,
        30,
        [],
        "equilibre",
        "E4"
    )

    print(json.dumps(
        resultat,
        indent=4,
        ensure_ascii=False
    ))
