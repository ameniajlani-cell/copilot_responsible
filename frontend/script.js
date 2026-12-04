const formulaire = document.getElementById("form-parcours");
const bouton = document.getElementById("btn-generer");
const boutonReset = document.getElementById("btn-reset");
const boutonHistorique = document.getElementById("btn-effacer-historique");

const message = document.getElementById("message");
const resultat = document.getElementById("resultat");
const attente = document.getElementById("attente");

const CLE_HISTORIQUE = "musee2046_visites";

let visites = [];
let parcoursActuel = [];


// Recuperer les visites enregistrees
try {

    const historique = JSON.parse(
        localStorage.getItem(CLE_HISTORIQUE) || "[]"
    );

    if (Array.isArray(historique)) {

        visites = historique.filter(expo =>
            expo &&
            typeof expo.id === "string" &&
            typeof expo.titre === "string"
        );

    }

} catch (erreur) {

    visites = [];

}


// Enregistrer les visites
function sauvegarderVisites() {

    try {

        localStorage.setItem(
            CLE_HISTORIQUE,
            JSON.stringify(visites)
        );

    } catch (erreur) {

        message.textContent =
            "Historique disponible uniquement pour cette session.";

    }

}


// Transformer un texte en liste
function convertirListe(texte) {

    return texte.split(",")
        .map(element => element.trim())
        .filter(element => element !== "");

}


// Afficher une liste
function afficherListe(id, elements) {

    const liste = document.getElementById(id);

    liste.innerHTML = "";

    for (const element of elements) {

        const li = document.createElement("li");

        li.textContent = element;

        liste.appendChild(li);

    }

}


// Identifier la nature de l'exposition
function natureExposition(statut) {

    if (statut === "fictional_future") {
        return "Projection fictive";
    }

    if (statut === "historical") {
        return "Historique";
    }

    return "Statut non précisé";

}


// Verifier si une exposition est deja visitee
function estVisitee(id) {

    return visites.some(expo => expo.id === id);

}


// Afficher l'historique
function afficherHistorique() {

    document.getElementById("total-visitees").textContent =
        visites.length;

    const titres = visites.map(expo => expo.titre);

    afficherListe(
        "historique-visites",
        titres
    );

    boutonHistorique.disabled = visites.length === 0;

}


// Calculer la progression
function afficherProgression() {

    const total = parcoursActuel.length;

    const nombreVisitees = parcoursActuel.filter(
        expo => estVisitee(expo.exhibit_id)
    ).length;

    const pourcentage = total > 0
        ? Math.round(nombreVisitees / total * 100)
        : 0;

    document.getElementById("bloc-progression").hidden =
        total === 0;

    document.getElementById("texte-progression").textContent =
        nombreVisitees + " / " + total +
        " exposition(s) visitée(s) — " +
        pourcentage + " %";

    document.getElementById("progression-remplissage")
        .style.width = pourcentage + "%";

    document.getElementById("fin-visite").hidden =
        total === 0 || nombreVisitees !== total;

}


// Marquer ou demarquer une exposition
function modifierVisite(expo) {

    if (estVisitee(expo.exhibit_id)) {

        visites = visites.filter(
            element => element.id !== expo.exhibit_id
        );

    } else {

        visites.push({

            id: expo.exhibit_id,

            titre: expo.title

        });

    }

    sauvegarderVisites();

    afficherHistorique();

    afficherProgression();

    actualiserBoutonsVisite();

}


// Actualiser les boutons des expositions
function actualiserBoutonsVisite() {

    const boutons = document.querySelectorAll(".btn-visitee");

    for (const element of boutons) {

        const visitee = estVisitee(element.dataset.id);

        element.textContent = visitee
            ? "✓ Exposition visitée"
            : "Marquer comme visitée";

        element.classList.toggle("terminee", visitee);

        element.setAttribute("aria-pressed", String(visitee));

    }

}


// Effacer l'historique
boutonHistorique.addEventListener("click", function () {

    const confirmation = confirm(
        "Voulez-vous effacer toutes vos expositions visitées ?"
    );

    if (confirmation) {

        visites = [];

        sauvegarderVisites();

        afficherHistorique();

        afficherProgression();

        actualiserBoutonsVisite();

    }

});


// Envoyer les preferences au backend
formulaire.addEventListener("submit", async function (event) {

    event.preventDefault();

    const interests = [];

    document.querySelectorAll(
        'input[name="interests"]:checked'
    ).forEach(element => {

        interests.push(element.value);

    });

    const budget = Number(
        document.getElementById("temps").value
    );

    const donnees = {

        interests: interests,

        time_budget_minutes: budget,

        preferred_depth:
            document.getElementById("niveau").value,

        excluded_topics: convertirListe(
            document.getElementById("exclusions").value
        ),

        // Envoyer automatiquement les expositions deja visitees
        visited_exhibits: visites.map(expo => expo.id),

        text: document.getElementById("demande").value.trim()

    };

    bouton.disabled = true;
    boutonReset.disabled = true;
    boutonHistorique.disabled = true;

    message.textContent = "Calcul du parcours en cours...";

    resultat.hidden = true;
    attente.hidden = false;

    document.getElementById("statut").textContent = "";

    try {

        const reponse = await fetch("/api/visit-plan", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(donnees)

        });

        const data = await reponse.json();

        if (!reponse.ok) {

            if (reponse.status === 422) {

                throw new Error(
                    "Veuillez vérifier les données saisies."
                );

            }

            throw new Error("Erreur du serveur.");

        }

        afficherResultat(data, budget);

        message.textContent = "";

    } catch (erreur) {

        message.textContent = erreur.message;

        console.error(erreur);

    } finally {

        bouton.disabled = false;
        boutonReset.disabled = false;

        boutonHistorique.disabled = visites.length === 0;

    }

});


// Afficher les resultats
function afficherResultat(data, budget) {

    attente.hidden = true;
    resultat.hidden = false;

    const statuts = {

        success: "PARCOURS GÉNÉRÉ",

        partial: "RÉSULTAT PARTIEL",

        refused: "DEMANDE REFUSÉE",

        needs_clarification: "À PRÉCISER",

        unavailable: "INDISPONIBLE"

    };

    document.getElementById("statut").textContent =
        statuts[data.status] || data.status;

    document.getElementById("message-api").textContent =
        data.message || "";

    const parcours = data.itinerary || [];

    const recommandations = data.recommendations || [];

    const duree = data.total_duration_minutes || 0;

    parcoursActuel = parcours;


    // Statistiques principales
    document.getElementById("duree-totale").textContent =
        duree;

    document.getElementById("nombre-expositions").textContent =
        parcours.length;

    document.getElementById("temps-restant").textContent =
        budget - duree;


    // Calculer le temps de visite
    let tempsVisite = 0;

    for (const expo of parcours) {

        tempsVisite += expo.visit_duration;

    }


    // Calculer le temps de deplacement
    const tempsDeplacement = duree - tempsVisite;

    document.getElementById("temps-visite").textContent =
        tempsVisite;

    document.getElementById("temps-deplacement").textContent =
        tempsDeplacement >= 0 ? tempsDeplacement : "—";


    // Afficher les salles
    const salles = ["Entrée"];

    for (const expo of parcours) {

        if (salles[salles.length - 1] !== expo.room_id) {

            salles.push(expo.room_id);

        }

    }

    document.getElementById("trajet-salles").textContent =
        parcours.length > 0
            ? salles.join(" → ")
            : "Aucun déplacement prévu.";


    // Afficher les expositions du parcours
    const listeParcours =
        document.getElementById("liste-parcours");

    listeParcours.innerHTML = "";

    if (parcours.length === 0) {

        const li = document.createElement("li");

        li.textContent = "Aucun itinéraire proposé.";

        listeParcours.appendChild(li);

    }

    for (const expo of parcours) {

        const fiche = recommandations.find(
            element => element.exhibit_id === expo.exhibit_id
        );

        const nature = natureExposition(
            fiche?.reality_status
        );

        const li = document.createElement("li");

        const numero = document.createElement("div");

        numero.className = "numero";
        numero.textContent = expo.order;

        const infos = document.createElement("div");

        infos.className = "etape-info";

        const categorie = document.createElement("span");

        categorie.className = "nature";

        if (fiche?.reality_status === "fictional_future") {

            categorie.classList.add("fiction");

        }

        categorie.textContent =
            "SALLE " + expo.room_id + " · " + nature;

        const titre = document.createElement("h3");

        titre.textContent = expo.title;

        const description = document.createElement("p");

        description.textContent =
            expo.visit_duration + " min de visite";


        // Bouton pour enregistrer une visite
        const boutonVisite = document.createElement("button");

        boutonVisite.type = "button";

        boutonVisite.className = "btn-visitee";

        boutonVisite.dataset.id = expo.exhibit_id;

        boutonVisite.addEventListener("click", function () {

            modifierVisite(expo);

        });


        // Ajouter les elements
        infos.appendChild(categorie);

        infos.appendChild(titre);

        infos.appendChild(description);

        infos.appendChild(boutonVisite);

        li.appendChild(numero);

        li.appendChild(infos);

        listeParcours.appendChild(li);

    }


    // Afficher les recommandations
    const listeRecommandations = recommandations.map(
        expo => expo.title + " — " +
            natureExposition(expo.reality_status) +
            " — " + expo.explanation
    );

    afficherListe(
        "recommandations",
        listeRecommandations.length > 0
            ? listeRecommandations
            : ["Aucune recommandation."]
    );


    // Afficher les explications
    afficherListe(
        "explications",
        data.explanations || []
    );


    // Afficher les avertissements
    afficherListe(
        "avertissements",
        data.warnings || []
    );

    document.getElementById("bloc-avertissements").hidden =
        !data.warnings?.length;

    document.getElementById("bloc-explications").hidden =
        !data.explanations?.length;


    // Mettre a jour la progression
    afficherProgression();

    actualiserBoutonsVisite();

    resultat.scrollIntoView({

        behavior: "smooth",

        block: "nearest"

    });

}


// Nouvelle visite
formulaire.addEventListener("reset", function () {

    parcoursActuel = [];

    resultat.hidden = true;
    attente.hidden = false;

    message.textContent = "";

    document.getElementById("statut").textContent = "";

    document.getElementById("message-api").textContent = "";

    document.getElementById("duree-totale").textContent = "0";

    document.getElementById("nombre-expositions").textContent = "0";

    document.getElementById("temps-restant").textContent = "0";

    document.getElementById("temps-visite").textContent = "—";

    document.getElementById("temps-deplacement").textContent = "—";

    document.getElementById("trajet-salles").textContent = "";

    afficherListe("liste-parcours", []);

    afficherListe("recommandations", []);

    afficherListe("explications", []);

    afficherListe("avertissements", []);

    afficherProgression();

    afficherHistorique();

    document.getElementById("preferences").scrollIntoView({

        behavior: "smooth"

    });

});


// Initialisation de la page
afficherHistorique();

afficherProgression();

bouton.disabled = false;