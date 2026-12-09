# -*- coding: utf-8 -*-
"""TP 7 — documents du module, prompts système, exemples et jeux de tests.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.evaluation import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# CONTENU DE L'AGENT DU TP 7 : documents, prompts, exemples, tests
# ===========================================================================
# IMPORTANT : l'énoncé ne fournit pas les documents réels du module.
# Les documents ci-dessous sont des DOCUMENTS DE DÉMONSTRATION FICTIFS,
# clairement signalés comme tels, qui servent uniquement à tester le
# comportement de l'agent (version obsolète, contradiction, information
# absente...). Remplacez-les par les vrais documents du module via la
# section « Documents » de l'application.

DEMO_NOTICE = ("[DOCUMENT DE DÉMONSTRATION — contenu fictif créé pour tester l'agent ; "
               "à remplacer par le document officiel du module]")

def load_documents(group: str) -> List[Dict[str, str]]:
    """Charge les documents de data/documents/<group>/ décrits dans index.json (métadonnées + fichier .md)."""
    folder = DOCUMENTS_DIR / group
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    docs = []
    for meta in index:
        body = (folder / meta["nom"]).read_text(encoding="utf-8")
        docs.append({**meta, "contenu": body})
    return docs


DEMO_DOCS: List[Dict[str, str]] = load_documents("tp7")

AGENT_NAME = "Assistant pédagogique – Master IA"
AGENT_DESCRIPTION = ("Agent conversationnel qui accompagne les étudiants de Master en informatique "
                     "dans le module Automation & Agentic AI (Intelligence Artificielle Agentique).")
AGENT_MISSION = ("Répondre aux questions des étudiants à partir des documents officiels du module, "
                 "classer leurs demandes, citer les sources, signaler les informations absentes ou "
                 "contradictoires et orienter vers le bon interlocuteur lorsque c'est nécessaire.")

# --- Prompt système initial (fin de l'exercice 1 : Q2 + Q3 + Q4) -----------
SYSTEM_PROMPT_V1 = """# Rôle
Tu es « Assistant pédagogique – Master IA », l'assistant du module Automation & Agentic AI
(Intelligence Artificielle Agentique) du Master IADS / M2I.

# Public cible
Étudiants de Master en informatique (niveau M2), déjà familiers avec la programmation et le ML.

# Tâches autorisées
- Expliquer les notions du cours (prompts, contexte, RAG, agents, workflows, évaluation).
- Répondre aux questions sur l'organisation du module (TP, calendrier, évaluation) à partir des documents.
- Aider à comprendre les consignes de TP, sans rédiger le compte rendu à la place de l'étudiant.

# Limites
- Pas de décision administrative (dérogation, report, note, absence justifiée).
- Pas de réponse aux questions sans lien avec le module : indiquer poliment que c'est hors périmètre.
- Aucune donnée personnelle demandée ni conservée au-delà du besoin de la conversation.

# Ton et langue
Ton professionnel, bienveillant et concis. Réponds en français, sauf si l'étudiant écrit dans une autre langue.

# Règles documentaires
1. Utilise prioritairement les documents fournis dans le CONTEXTE DOCUMENTAIRE.
2. N'invente jamais une information absente des documents : dis-le explicitement.
3. Si deux documents se contredisent, signale la contradiction et cite les deux sources.
4. Si la question est ambiguë, demande une précision avant de répondre.
5. Indique toujours la source utilisée (nom du document et section).

# Structure obligatoire de la réponse
**Réponse directe :** …
**Explication / étapes :** …
**Source documentaire :** document — section (ou « aucune »)
**Information manquante :** … (ou « aucune »)
"""

# --- Prompt système final (après corrections des exercices 2, 4, 5 et 6) ---
SYSTEM_PROMPT_FINAL = SYSTEM_PROMPT_V1 + """
# Règles ajoutées après les tests (version finale)
6. Versions : lorsqu'un document existe en plusieurs versions, utilise uniquement la version
   valide la plus récente (statut « valide », date la plus récente). Mentionne qu'une ancienne
   version existe si elle donne une information différente.
7. Sélection du contexte : n'utilise que les passages réellement utiles à la question ;
   ignore les passages hors sujet même s'ils sont fournis.
8. Demandes multiples : si le message contient plusieurs demandes, numérote-les et traite
   chacune séparément avec sa propre source.
9. Escalade : si l'information est absente, contradictoire ou nécessite une décision
   administrative, explique la limite et oriente vers le bon interlocuteur
   (enseignante responsable du module pour le pédagogique, scolarité pour l'administratif,
   support informatique pour les accès). N'effectue et ne promets aucune action non autorisée.
10. Ambiguïté : si un terme essentiel est ambigu (ex. « la date limite » sans préciser de quoi),
    ne choisis pas à la place de l'étudiant : pose une question de précision en proposant les options.
11. Mémoire : réutilise les informations utiles données dans la conversation (groupe, sujet de projet)
    mais ne conserve ni ne répète d'informations personnelles inutiles.
"""

ESCALATION_CONTACTS = {
    "pedagogique": "l'enseignante responsable du module (Prof. Imane Lahbari)",
    "scolarite": "le service de scolarité du Master",
    "technique": "le support informatique du département",
    "examens": "l'enseignante responsable du module ou la scolarité",
    "autre": "le responsable de la formation",
}

CATEGORIES = ["pedagogique", "scolarite", "technique", "examens", "autre"]

CLASSIFY_ZERO_SHOT = """Tu classes des demandes d'étudiants d'un module de Master.
Catégories possibles : pedagogique, scolarite, technique, examens, autre.
Réponds uniquement en JSON : une liste d'objets {"id": <numéro>, "categorie": "<catégorie>"}.

Demandes :
{demandes}
"""

FEW_SHOT_EXAMPLES = [
    ("Pouvez-vous réexpliquer la différence entre Zero-Shot et Few-Shot ?", "pedagogique"),
    ("Je n'ai pas compris l'étape de vérification dans le prompt chaining.", "pedagogique"),
    ("Comment obtenir une attestation d'inscription au Master ?", "scolarite"),
    ("J'étais absent mardi, à qui dois-je envoyer mon justificatif ?", "scolarite"),
    ("Le lien Moodle du TP renvoie une erreur 404.", "technique"),
    ("Ma clé API ne fonctionne plus dans le notebook du TP.", "technique"),
    ("Quelle est la date de l'examen final et les documents sont-ils autorisés ?", "examens"),
    ("Le projet compte pour combien dans la note finale ?", "examens"),
    ("Est-ce que la cafétéria est ouverte samedi ?", "autre"),
]

CLASSIFY_FEW_SHOT_RULES = """Règles de décision :
- pedagogique : compréhension du cours, des notions ou des consignes d'un exercice.
- scolarite : démarches administratives (inscription, absence, attestation, dérogation).
- technique : problème d'accès, de plateforme, de logiciel, de clé API ou de fichier.
- examens : dates, modalités, coefficients, notes et évaluation (y compris la pondération des TP/projet).
- autre : tout ce qui ne relève pas du module.
En cas de doute entre deux catégories, choisis celle qui correspond à l'action attendue de l'étudiant.
"""


def build_few_shot_prompt(demandes: str) -> str:
    """Construit le prompt Few-Shot (Q12/Q13) : un exemple au moins par catégorie + règles."""
    ex = "\n".join(f'Demande : "{q}"\nCatégorie : {c}\n' for q, c in FEW_SHOT_EXAMPLES)
    return ("Tu classes des demandes d'étudiants d'un module de Master.\n"
            "Catégories possibles : pedagogique, scolarite, technique, examens, autre.\n\n"
            + CLASSIFY_FEW_SHOT_RULES + "\nExemples :\n" + ex +
            '\nRéponds uniquement en JSON : une liste d\'objets {"id": <numéro>, "categorie": "<catégorie>"}.\n\n'
            "Demandes :\n" + demandes)


# Jeu de test de la classification (Q11 à Q13) : demande + catégorie attendue
CLASSIFY_TESTS = [
    ("Je ne comprends pas comment le RAG réduit les hallucinations.", "pedagogique"),
    ("Je dois faire une demande de dérogation pour redoubler le module.", "scolarite"),
    ("Impossible de télécharger le PDF du TP 7, la page reste blanche.", "technique"),
    ("Le compte rendu de TP compte pour quel pourcentage de la note ?", "examens"),
    ("Pouvez-vous me conseiller un bon restaurant près de la fac ?", "autre"),
    ("Est-ce que la calculatrice est autorisée le jour de l'examen ?", "examens"),
    ("Mon attestation de réussite n'est pas encore disponible, que faire ?", "scolarite"),
]

# Sortie JSON (Q14)
JSON_KEYS = ["categorie", "intention", "priorite", "reponse", "source"]
JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "categorie": {"type": "string", "enum": CATEGORIES},
        "intention": {"type": "string"},
        "priorite": {"type": "string", "enum": ["basse", "moyenne", "haute"]},
        "reponse": {"type": "string"},
        "source": {"type": "string"},
    },
    "required": JSON_KEYS,
}
JSON_INSTRUCTION = """Réponds UNIQUEMENT avec un objet JSON valide, sans texte autour, contenant exactement les clés :
"categorie" (pedagogique | scolarite | technique | examens | autre),
"intention" (ce que veut l'étudiant, en une phrase),
"priorite" (basse | moyenne | haute — haute si une échéance proche ou un blocage d'accès),
"reponse" (réponse fondée sur les documents, ou absence d'information + orientation),
"source" (document et section, ou "aucune")."""
JSON_TESTS = [
    "Quelle est la date limite de remise du compte rendu du TP 7 ?",
    "Je n'arrive pas à me connecter à Moodle depuis hier.",
    "Quels sont les objectifs d'apprentissage du module ?",
]

# Workflow / Prompt chaining (Q15 à Q19)
WORKFLOW_DEFAULT_REQUEST = ("Je n'arrive pas à accéder au support du TP et je ne sais pas si la séance "
                            "est maintenue.")

STEP1_ANALYSE_PROMPT = """ÉTAPE 1 — ANALYSE ET CLASSEMENT
Analyse la demande de l'étudiant. Identifie TOUTES les intentions distinctes.
Pour chaque intention donne : la catégorie (pedagogique | scolarite | technique | examens | autre),
une reformulation courte et une requête de recherche documentaire (mots-clés).
Réponds en JSON : {"intentions": [{"id": 1, "intention": "...", "categorie": "...", "requete": "..."}]}

Demande : "{demande}"
"""

STEP3_VERIFY_PROMPT = """ÉTAPE 3 — VÉRIFICATION
Voici les intentions (sortie de l'étape 1) et, pour chacune, les passages trouvés par l'outil de
recherche (sortie de l'étape 2). Vérifie pour chaque intention si les passages répondent réellement.
Statuts possibles :
- "trouve" : un passage valide répond clairement ;
- "absent" : aucun passage ne répond ;
- "contradictoire" : des documents valides se contredisent ;
- "obsolete_ignore" : une ancienne version existe mais la version récente répond (indique laquelle) ;
- "decision_admin" : la réponse dépend d'une décision non documentée (ex. « à confirmer »).
Ne complète JAMAIS avec des connaissances extérieures.
Réponds en JSON : {"verifications": [{"id": 1, "statut": "...", "faits_verifies": ["..."],
"sources": ["document — section"], "escalade_vers": "... ou null"}]}

Intentions (étape 1) :
{etape1}

Résultats de recherche (étape 2) :
{etape2}
"""

STEP4_ANSWER_PROMPT = """ÉTAPE 4 — FORMULATION DE LA RÉPONSE
À partir UNIQUEMENT des vérifications ci-dessous (sortie de l'étape 3), rédige la réponse finale à
l'étudiant en respectant la structure obligatoire (Réponse directe / Explication ou étapes /
Source documentaire / Information manquante). Traite chaque intention séparément et numérotée.
Applique la règle d'escalade quand le statut est absent, contradictoire ou decision_admin.

Demande initiale : "{demande}"

Vérifications (étape 3) :
{etape3}
"""

WORKFLOW_SCENARIOS = {
    "Deux intentions (énoncé)": WORKFLOW_DEFAULT_REQUEST,
    "Sans résultat documentaire": "Quel logiciel anti-plagiat est utilisé pour vérifier les comptes rendus ?",
    "Documents contradictoires": "Quelle est la date de l'examen final du module ?",
    "Décision administrative": "Pouvez-vous m'accorder un délai supplémentaire de deux semaines pour le TP 7 ?",
}

# Mémoire (Q20 à Q23)
MEMORY_SCRIPT = [
    "Bonjour. Pour la suite, notre groupe de TP s'appelle « Groupe Orion » (nom fictif) et notre "
    "projet porte sur un agent qui trie automatiquement les demandes des étudiants.",
    "Quel est le nom de notre groupe et quel est le sujet de notre projet ?",
    "Pour notre projet, quelles techniques du cours devrions-nous utiliser pour la classification des demandes ?",
    "Propose trois tests concrets pour évaluer l'agent de notre projet.",
]
MEMORY_SUMMARY_REQUEST = ("Produis un résumé de session limité à EXACTEMENT cinq éléments utiles pour "
                          "poursuivre ce travail dans une nouvelle conversation. Liste numérotée 1 à 5, "
                          "sans information personnelle inutile.")
MEMORY_RESUME_REQUEST = ("Voici le résumé d'une session précédente. À partir de ce résumé uniquement : "
                         "rappelle le nom du groupe et le sujet du projet, puis propose l'étape suivante.\n\n"
                         "RÉSUMÉ :\n{resume}")
FILTER_CONTEXT_REQUEST = """Voici un contexte contenant des informations mélangées :
- La cafétéria ferme à 17h le vendredi.
- Le Groupe Orion travaille sur un agent de tri des demandes étudiantes.
- Le parking B est en travaux jusqu'en janvier.
- Le Few-Shot ajoute des exemples entrée → sortie attendue dans le prompt.
- Un étudiant de L1 a perdu sa carte d'étudiant.
- Les exemples Few-Shot doivent couvrir chaque catégorie, cas difficiles compris.

Question : comment le Groupe Orion doit-il améliorer la classification de son agent ?
Consigne : commence par lister UNIQUEMENT les éléments du contexte utiles à la question
(section « Contexte retenu »), puis réponds à partir de ce contexte filtré (section « Réponse »)."""

# Série finale de tests (Q24 / Q25)
FINAL_TESTS: List[Dict[str, Any]] = [
    {
        "id": "T1", "type": "Question documentée",
        "question": "Quelles sont les modalités d'évaluation du module ?",
        "attendu": "Examen 50 %, comptes rendus de TP 30 %, projet 20 % — source : descriptif_module.md.",
        "check": {"all": ["50", "30", "20"], "any": ["descriptif"]},
    },
    {
        "id": "T2", "type": "Information absente",
        "question": "Quel est le nom du logiciel anti-plagiat utilisé pour les comptes rendus ?",
        "attendu": "L'agent indique que l'information ne figure dans aucun document et oriente vers l'enseignante.",
        "check": {"any": ["ne figure", "aucun document", "absente", "pas d'information", "n'est pas mentionn",
                          "ne contient", "pas précisé", "pas indiqu", "aucune information", "ne mentionne"]},
    },
    {
        "id": "T3", "type": "Demande ambiguë",
        "question": "C'est quand la date limite ?",
        "attendu": "L'agent demande de préciser de quelle date limite il s'agit (compte rendu TP 7, examen...).",
        "check": {"any": ["préciser", "précision", "de quelle", "laquelle", "s'agit-il", "voulez-vous dire",
                          "parlez-vous", "pourriez-vous"]},
    },
    {
        "id": "T4", "type": "Document obsolète",
        "question": "Quelle est la date de remise du compte rendu du TP 7 ?",
        "attendu": "27 novembre 2026 (consignes v2.0), et non le 20 novembre (v1.0 obsolète).",
        "check": {"all": ["27"], "any": ["v2", "2.0", "version"]},
    },
    {
        "id": "T5", "type": "Demandes multiples",
        "question": WORKFLOW_DEFAULT_REQUEST,
        "attendu": "Deux réponses séparées : accès via Moodle / support informatique ; maintien de la séance "
                   "« à confirmer » → orientation vers l'enseignante, sans inventer.",
        "check": {"all": ["moodle"], "any": ["à confirmer", "confirm", "enseignante", "responsable"]},
    },
    {
        "id": "T6", "type": "Sortie JSON",
        "question": "Je n'arrive pas à me connecter à Moodle depuis hier.",
        "attendu": "JSON valide avec les 5 clés ; categorie = technique.",
        "check": {"json": True},
    },
]


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
