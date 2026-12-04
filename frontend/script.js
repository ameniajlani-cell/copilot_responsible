const formulaire = document.getElementById("form-parcours");
const bouton = document.getElementById("btn-generer");
const boutonReset = document.getElementById("btn-reset");
const message = document.getElementById("message");
const resultat = document.getElementById("resultat");
const attente = document.getElementById("attente");

bouton.disabled = false;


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


// Envoyer les preferences au backend
formulaire.addEventListener("submit", async function (event) {

    event.preventDefault();

    const interests = [];

    document.querySelectorAll(
        'input[name="interests"]:checked'
    ).forEach(function (element) {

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

        visited_exhibits: convertirListe(
            document.getElementById("visitees").value
        ),

        text: document.getElementById("demande").value.trim()

    };

    bouton.disabled = true;
    boutonReset.disabled = true;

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


    // Statistiques principales

    document.getElementById("duree-totale").textContent =
        duree;

    document.getElementById("nombre-expositions").textContent =
        parcours.length;

    document.getElementById("temps-restant").textContent =
        budget - duree;


    // Calculer le temps total de visite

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


    // Afficher l'ordre des salles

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


    // Afficher les etapes du parcours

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

        infos.appendChild(categorie);

        infos.appendChild(titre);

        infos.appendChild(description);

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


    resultat.scrollIntoView({

        behavior: "smooth",

        block: "nearest"

    });

}


// Nouvelle visite
formulaire.addEventListener("reset", function () {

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

    document.getElementById("preferences").scrollIntoView({

        behavior: "smooth"

    });

});