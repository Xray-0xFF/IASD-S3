#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TP7-correction.py
=================

Application de correction du TP 7 « Création et configuration d'un agent IA —
Ingénierie des prompts et gestion du contexte » (Master IADS – M2I, S3,
module Automation & Agentic AI).

Étudiant : Kazdabi Nbark

Fonctionnalités principales
---------------------------
* Tableau de bord du TP, consultation de l'énoncé et de la correction complète
  (27 questions, navigation question par question).
* « Labo Agent » : l'agent pédagogique du TP est réellement implémenté
  (prompt système, base documentaire, recherche de passages, classification
  Zero-Shot / Few-Shot, sortie JSON, workflow en prompt chaining, escalade,
  mémoire de session, série de tests automatisée) et s'exécute avec Gemini.
* Chatbot Gemini généraliste (toutes questions, pas seulement le TP),
  avec réponses en streaming, historique de session et copie des réponses.
* Gestion des documents : PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG
  (OCR / analyse multimodale par Gemini pour les images et PDF scannés).
* Configuration de l'API Gemini depuis l'interface (clé masquée, test de
  connexion, choix du modèle).
* Exports : TXT, Markdown, PDF et script Python exécutable de l'agent.
* Possibilité de charger un autre énoncé de TP et d'en générer la correction.

Installation
------------
    pip install customtkinter google-genai pypdf python-docx openpyxl reportlab pillow

Lancement
---------
    python TP7-correction.py              # interface graphique
    python TP7-correction.py --selftest   # vérifications hors-ligne (sans GUI)

Aucune clé API n'est écrite dans ce fichier : elle est saisie dans
l'application (ou lue dans la variable d'environnement GEMINI_API_KEY).
"""

from __future__ import annotations

import base64
import csv
import io
import json
import math
import mimetypes
import os
import platform
import queue
import re
import sys
import threading
import time
import traceback
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Informations générales
# ---------------------------------------------------------------------------
APP_NAME = "TP Studio — Correction & Assistant Gemini"
APP_VERSION = "1.0.0"
STUDENT_NAME = "Kazdabi Nbark"
CONFIG_DIR = Path.home() / ".tp_correction_studio"
CONFIG_FILE = CONFIG_DIR / "config.json"
SECRET_FILE = CONFIG_DIR / "secret.json"
KEYRING_SERVICE = "TP-Studio-Gemini"
KEYRING_USER = "gemini_api_key"

MAX_FILE_SIZE_MB = 15            # limite d'import (les requêtes inline Gemini sont limitées à ~20 Mo)
MAX_DOC_CHARS = 200_000          # texte conservé par document
CHAT_CONTEXT_BUDGET = 60_000     # caractères de documents injectés dans le chatbot
SUPPORTED_EXT = {
    ".pdf": "PDF", ".txt": "Texte", ".md": "Markdown", ".markdown": "Markdown",
    ".docx": "Word", ".csv": "CSV", ".xlsx": "Excel", ".py": "Python",
    ".json": "JSON", ".jpg": "Image", ".jpeg": "Image", ".png": "Image",
}

# Modèles proposés par défaut (la liste réelle est récupérée depuis l'API
# avec le bouton « Actualiser les modèles »).
DEFAULT_MODELS = [
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-2.5-flash",
]
DEFAULT_MODEL = DEFAULT_MODELS[0]

IS_LINUX = platform.system() == "Linux"
IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"

# ---------------------------------------------------------------------------
# Métadonnées et énoncé du TP 7 (fourni par l'étudiant)
# ---------------------------------------------------------------------------
TP_INFO: Dict[str, Any] = {
    "numero": "7",
    "titre": "Création et configuration d'un agent IA — Ingénierie des prompts et gestion du contexte",
    "matiere": "Automation & Agentic AI",
    "formation": "Masters IADS – M2I, Semestre 3",
    "enseignant": "Prof. Imane Lahbari",
    "objectifs": [
        "Créer un agent IA assistant pédagogique pour des étudiants de Master en informatique",
        "Répondre à partir des documents du module et citer les sources",
        "Classer les demandes (pédagogique, scolarité, technique, examens, autre)",
        "Retrouver les informations utiles et maîtriser le contexte",
        "Conserver le contexte de l'échange (mémoire de session)",
        "Signaler les informations absentes ou contradictoires, escalader si nécessaire",
        "Aboutir à un agent testé et amélioré",
    ],
    "exercices": [
        ("Exercice 1", "Créer et configurer l'agent", "Q1 – Q5"),
        ("Exercice 2", "Ajouter les documents et organiser le contexte", "Q6 – Q10"),
        ("Exercice 3", "Appliquer les techniques de prompting", "Q11 – Q14"),
        ("Exercice 4", "Construire le workflow et utiliser les outils", "Q15 – Q19"),
        ("Exercice 5", "Tester la mémoire et maîtriser le contexte", "Q20 – Q23"),
        ("Exercice 6", "Évaluer et améliorer l'agent", "Q24 – Q27"),
    ],
    "nb_questions": 27,
}

ENONCE_TP7 = """# TP 7 : Création et configuration d'un agent IA
## Ingénierie des prompts et gestion du contexte

*Masters : IADS – M2I, S3 — Automation & Agentic AI — Prof. Imane Lahbari*

## Objectif

On va créer un agent IA assistant pédagogique pour des étudiants de Master en informatique. Il doit répondre à partir des documents du module, classer les demandes, retrouver les informations utiles, conserver le contexte de l'échange et signaler les informations absentes ou contradictoires. Le travail doit aboutir à un agent testé et amélioré.

## EXERCICE 1 — Créer et configurer l'agent

*Situation : L'agent doit assister les étudiants dans le cadre du module Intelligence Artificielle Agentique.*

1. Créez un agent nommé « Assistant pédagogique – Master IA » et renseignez sa description et sa mission principale.
2. Rédigez puis insérez son prompt système en précisant le rôle, le public cible, les tâches autorisées, les limites, le ton et la langue de réponse.
3. Ajoutez au prompt les règles suivantes : utiliser prioritairement les documents fournis, ne jamais inventer une information absente, signaler les contradictions, demander une précision en cas d'ambiguïté et indiquer la source utilisée.
4. Imposez une structure de réponse composée de : réponse directe, explication ou étapes, source documentaire et éventuelle information manquante.
5. Testez l'agent avec une question dont la réponse figure dans le cours, une question hors périmètre et une question ambiguë. Conservez les trois réponses.

## EXERCICE 2 — Ajouter les documents et organiser le contexte

*Situation : L'agent doit exploiter les ressources pédagogiques du module sans utiliser des informations non vérifiées.*

6. Ajoutez à la base de connaissances de l'agent au moins trois ressources fournies : descriptif du module, support de cours, consignes de TP, calendrier ou FAQ.
7. Posez quatre questions portant sur des documents différents. Pour chaque réponse, identifiez le document et le passage qui justifient l'information fournie.
8. Ajoutez, si elle est disponible, une ancienne version d'un document ainsi que sa version mise à jour. Demandez à l'agent de répondre à une question concernée et vérifiez qu'il privilégie la version valide la plus récente.
9. Soumettez une question dont la réponse ne figure dans aucun document. Vérifiez que l'agent indique clairement l'absence d'information au lieu de produire une réponse supposée.
10. Modifiez les instructions de recherche ou de sélection du contexte afin que l'agent n'utilise que les passages utiles à la question. Rejouez une question et comparez les réponses avant et après modification.

## EXERCICE 3 — Appliquer les techniques de prompting dans l'agent

*Situation : L'agent doit classer les demandes étudiantes avant de répondre. Utilisez les catégories : pédagogique, scolarité, technique, examens et autre.*

11. Configurez une première instruction Zero-Shot pour classer les demandes sans fournir d'exemple, puis testez-la sur au moins cinq demandes différentes.
12. Ajoutez au prompt au moins un exemple par catégorie (Few-Shot) et relancez exactement les mêmes tests avec le même modèle.
13. Comparez les résultats obtenus et ajustez les exemples ou les consignes lorsque la catégorie produite est incorrecte.
14. Configurez une sortie JSON contenant les champs « categorie », « intention », « priorite », « reponse » et « source ». Testez le format sur trois demandes et vérifiez que le JSON est valide et que toutes les clés sont présentes.

## EXERCICE 4 — Construire le workflow de l'agent et utiliser les outils

*Situation : Un étudiant demande : « Je n'arrive pas à accéder au support du TP et je ne sais pas si la séance est maintenue. » L'agent doit traiter les deux demandes sans inventer de réponse.*

15. Configurez un workflow en plusieurs étapes : analyser et classer la demande, rechercher les documents pertinents, vérifier les informations, formuler la réponse et citer les sources.
16. Séparez le traitement en prompts successifs (Prompt Chaining) et transmettez la sortie de chaque étape à la suivante. Conservez les prompts et les résultats intermédiaires.
17. Activez et utilisez, lorsque la plateforme le permet, l'outil de recherche dans les fichiers ou la base documentaire. Testez-le sur une question précise et conservez les résultats récupérés.
18. Testez le workflow avec une demande contenant deux intentions, une demande sans résultat documentaire et deux documents contradictoires. Vérifiez que l'agent traite chaque cas de façon appropriée.
19. Ajoutez une règle d'escalade : lorsque l'information est absente, contradictoire ou nécessite une décision administrative, l'agent doit expliquer la limite et orienter l'étudiant vers un responsable, sans effectuer d'action non autorisée.

## EXERCICE 5 — Tester la mémoire et maîtriser le contexte

*Situation : L'agent doit maintenir la continuité d'un échange sans conserver inutilement des informations personnelles.*

20. Dans une même conversation, communiquez à l'agent le nom fictif d'un groupe de TP et le sujet d'un projet. Posez ensuite plusieurs questions liées à ces informations et vérifiez qu'il les réutilise correctement.
21. Demandez à l'agent de produire un résumé de session limité à cinq éléments utiles pour poursuivre le travail dans une nouvelle conversation.
22. Ouvrez une nouvelle conversation, transmettez uniquement le résumé de session et vérifiez si l'agent peut reprendre la tâche sans consulter l'historique complet.
23. Ajoutez plusieurs informations sans rapport avec la question suivante. Demandez à l'agent de sélectionner uniquement les éléments utiles et de répondre à partir de ce contexte filtré.

## EXERCICE 6 — Évaluer et améliorer l'agent

24. Exécutez une série finale d'au moins six tests couvrant : question documentée, information absente, demande ambiguë, document obsolète, demandes multiples et sortie JSON.
25. Pour chaque test, indiquez le résultat attendu, le résultat obtenu et le statut « réussi » ou « à corriger ».
26. Corrigez le prompt système, les documents ou le workflow pour traiter au moins deux erreurs observées, puis relancez les tests concernés.
27. Présentez le lien ou l'accès à l'agent, son prompt système final, les documents utilisés, les résultats des tests et le schéma de son workflow.
"""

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

DEMO_DOCS: List[Dict[str, str]] = [
    {
        "nom": "descriptif_module.md",
        "type": "Descriptif du module",
        "version": "1.0",
        "date": "2026-09-15",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# Descriptif du module — Automation & Agentic AI
Version : 1.0 — Date : 2026-09-15 — Statut : valide

## Présentation
Module du semestre 3 des Masters IADS et M2I. Responsable : Prof. Imane Lahbari.
Le module présente la conception d'agents IA : ingénierie des prompts, gestion du contexte,
recherche documentaire (RAG), outils, workflows et évaluation.

## Objectifs d'apprentissage
- Concevoir le prompt système d'un agent (rôle, public, tâches, limites, ton, langue).
- Appliquer les techniques Zero-Shot, Few-Shot, Chain-of-Thought et Prompt Chaining.
- Connecter un agent à une base documentaire et citer les sources.
- Évaluer un agent par une série de tests et l'améliorer de manière itérative.

## Organisation
Volume horaire : 18 h de cours et 18 h de TP.
Les TP sont réalisés en binôme.

## Modalités d'évaluation
- Examen final écrit : 50 % de la note.
- Comptes rendus de TP : 30 % de la note.
- Projet d'agent IA : 20 % de la note.
""",
    },
    {
        "nom": "support_cours_prompting.md",
        "type": "Support de cours",
        "version": "1.0",
        "date": "2026-09-20",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# Support de cours — Ingénierie des prompts et gestion du contexte
Version : 1.0 — Date : 2026-09-20 — Statut : valide

## Prompt système
Le prompt système définit durablement le comportement de l'agent : rôle, public cible,
tâches autorisées, limites, ton, langue et format de réponse. Il est envoyé avant chaque échange.

## Zero-Shot
Le Zero-Shot consiste à demander une tâche au modèle sans fournir d'exemple.
Il est rapide à mettre en place mais moins stable sur les cas limites.

## Few-Shot
Le Few-Shot ajoute au prompt quelques exemples entrée → sortie attendue.
Les exemples doivent couvrir chaque catégorie et inclure des cas difficiles.

## Chain-of-Thought
Le Chain-of-Thought demande au modèle de raisonner par étapes avant de conclure.
Il améliore les tâches de raisonnement mais allonge les réponses.

## Prompt Chaining
Le Prompt Chaining découpe une tâche en prompts successifs : la sortie d'une étape devient
l'entrée de la suivante (analyse, recherche, vérification, rédaction). Chaque étape est testable.

## RAG (Retrieval-Augmented Generation)
Le RAG récupère des passages pertinents dans une base documentaire puis les fournit au modèle
comme contexte. Il réduit les hallucinations à condition de citer les sources et de signaler
l'absence d'information.

## Gestion du contexte et mémoire
La fenêtre de contexte est limitée : il faut sélectionner les passages utiles, résumer
l'historique et ne pas conserver d'informations personnelles inutiles. Un résumé de session
permet de reprendre une tâche dans une nouvelle conversation.
""",
    },
    {
        "nom": "consignes_tp_v1.md",
        "type": "Consignes de TP (ancienne version)",
        "version": "1.0",
        "date": "2026-10-05",
        "statut": "obsolète — remplacée par la version 2.0",
        "contenu": f"""{DEMO_NOTICE}
# Consignes des TP — version 1.0
Version : 1.0 — Date : 2026-10-05 — Statut : obsolète (remplacée par la version 2.0)

## Remise du compte rendu du TP 7
Le compte rendu du TP 7 doit être déposé sur Moodle au plus tard le 20 novembre 2026 à 23h59.

## Format
Un rapport PDF par binôme, contenant les prompts, les résultats des tests et le schéma du workflow.
""",
    },
    {
        "nom": "consignes_tp_v2.md",
        "type": "Consignes de TP (version à jour)",
        "version": "2.0",
        "date": "2026-11-10",
        "statut": "valide — remplace la version 1.0",
        "contenu": f"""{DEMO_NOTICE}
# Consignes des TP — version 2.0
Version : 2.0 — Date : 2026-11-10 — Statut : valide (remplace la version 1.0)

## Remise du compte rendu du TP 7
La date de remise du compte rendu du TP 7 est reportée au 27 novembre 2026 à 23h59, sur Moodle.

## Format
Un rapport PDF par binôme ou trinôme, contenant les prompts, les résultats des tests,
le prompt système final et le schéma du workflow.

## Accès au support de TP
Le support du TP est disponible sur Moodle, rubrique « TP 7 ». En cas de problème d'accès,
vérifier son inscription au cours Moodle puis contacter le support informatique du département.
""",
    },
    {
        "nom": "calendrier_module.md",
        "type": "Calendrier",
        "version": "1.1",
        "date": "2026-11-12",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# Calendrier du module — Automation & Agentic AI
Version : 1.1 — Date : 2026-11-12 — Statut : valide

## Séances de TP
- TP 6 : 11 novembre 2026, salle B12.
- TP 7 : 18 novembre 2026, salle B12 — maintien de la séance : à confirmer par l'enseignante.

## Examen final
L'examen final écrit est prévu le 15 décembre 2026.
""",
    },
    {
        "nom": "faq_etudiants.md",
        "type": "FAQ",
        "version": "1.0",
        "date": "2026-10-01",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# FAQ étudiants — Automation & Agentic AI
Version : 1.0 — Date : 2026-10-01 — Statut : valide

## Je n'arrive pas à me connecter à Moodle
Réinitialiser le mot de passe de l'ENT. Si le problème persiste, contacter le support
informatique du département.

## Que faire en cas d'absence à une séance de TP ?
Justifier l'absence auprès du service de scolarité dans un délai de 48 heures.

## Quand a lieu l'examen final ?
L'examen final est prévu le 17 décembre 2026.

## Qui contacter pour une question administrative ?
Le service de scolarité du Master (inscriptions, absences, attestations).
""",
    },
]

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

# ===========================================================================
# CORRECTION COMPLÈTE DU TP 7 (affichée dans la section « Correction »)
# ===========================================================================

def _fmt_docs_table() -> str:
    lignes = ["| Document | Type | Version | Date | Statut |", "|---|---|---|---|---|"]
    for d in DEMO_DOCS:
        lignes.append(f"| {d['nom']} | {d['type']} | {d['version']} | {d['date']} | {d['statut']} |")
    return "\n".join(lignes)


def _fmt_classify_table() -> str:
    lignes = ["| # | Demande | Catégorie attendue |", "|---|---|---|"]
    for i, (q, c) in enumerate(CLASSIFY_TESTS, 1):
        lignes.append(f"| {i} | {q} | {c} |")
    return "\n".join(lignes)


def _fmt_final_tests_table() -> str:
    lignes = ["| Test | Type | Question | Résultat attendu |", "|---|---|---|---|"]
    for t in FINAL_TESTS:
        lignes.append(f"| {t['id']} | {t['type']} | {t['question']} | {t['attendu']} |")
    return "\n".join(lignes)


WORKFLOW_SCHEMA_ASCII = """```
      Demande de l'étudiant
               │
               ▼
┌─────────────────────────────┐
│ 1. ANALYSE & CLASSEMENT     │  LLM — prompt étape 1
└─────────────────────────────┘
   sortie : JSON intentions[]
   (catégorie + requête)
               │
               ▼
┌─────────────────────────────┐
│ 2. RECHERCHE DOCUMENTAIRE   │  outil search_documents
└─────────────────────────────┘  (code, sans LLM)
   sortie : passages + document
   + section + version + score
               │
               ▼
┌─────────────────────────────┐
│ 3. VÉRIFICATION             │  LLM — prompt étape 3
└─────────────────────────────┘
   statut : trouve | absent |
   contradictoire | obsolete_ignore
   | decision_admin
               │
               ▼
┌─────────────────────────────┐
│ 4. RÉPONSE + SOURCES        │  LLM — prompt étape 4
└─────────────────────────────┘
       │                │
  statut = trouve   statut ≠ trouve
       │                │
       ▼                ▼
  Réponse          ESCALADE (Q19) :
  structurée       limite expliquée +
                   enseignante / scolarité
                   / support informatique
```"""


CORRECTION_ITEMS: List[Dict[str, str]] = [
    {
        "id": "intro", "exercice": "Introduction", "titre": "Démarche, choix techniques et ambiguïtés",
        "contenu": f"""# Démarche générale et choix techniques

Le TP demande de **créer, documenter, tester et améliorer un agent IA pédagogique**. L'énoncé ne précise
pas la plateforme (Gemini Gems, Google AI Studio, ChatGPT GPTs, Copilot Studio, n8n, Dify…).
Pour obtenir un agent **réellement exécutable et testable**, l'agent est implémenté dans cette application
Python avec l'API Google Gemini (section **Labo Agent**). Chaque élément de configuration (nom,
prompt système, documents, exemples Few-Shot, workflow) peut aussi être recopié tel quel sur une
plateforme no-code.

## Correspondance plateforme ↔ application

| Élément demandé | Sur une plateforme no-code | Dans cette application |
|---|---|---|
| Nom, description, mission | Champs « Nom / Description » | Constantes AGENT_NAME, AGENT_DESCRIPTION, AGENT_MISSION |
| Prompt système | Champ « Instructions » | SYSTEM_PROMPT_V1 puis SYSTEM_PROMPT_FINAL |
| Base de connaissances | Upload de fichiers | Documents de démonstration + section Documents |
| Outil de recherche | « File search » / Knowledge | Fonction search_documents (recherche lexicale pondérée) |
| Workflow | Nœuds enchaînés | Prompt chaining en 4 étapes (Labo Agent → Workflow) |

## Ambiguïtés et informations manquantes (signalées, non inventées)

- **Documents du module non fournis** : l'énoncé cite « descriptif du module, support de cours, consignes,
  calendrier, FAQ » mais ne les joint pas. Des **documents de démonstration fictifs**, explicitement
  marqués comme tels, ont été créés pour tester les comportements demandés (version obsolète,
  contradiction, information absente). Il faut les remplacer par les documents officiels
  (section *Documents* → cocher « Base agent »).
- **Résultats obtenus** : ils dépendent du modèle Gemini et de l'exécution. Ils ne sont pas
  « inventés » dans cette correction : ils sont produits en direct dans le **Labo Agent** et
  exportables. La correction donne pour chaque test le **résultat attendu** et le critère de réussite.
- **« Lien ou accès à l'agent » (Q27)** : sans plateforme imposée, l'accès est l'application elle-même
  et le script exportable `TP7_agent_cli.py` (bouton *Exporter → Script Python*).
- Le module est nommé « Automation & Agentic AI » dans l'en-tête et « Intelligence Artificielle
  Agentique » dans l'exercice 1 : les deux désignations sont reprises dans le prompt système.
""",
    },
    # ------------------------------------------------------------------ EX 1
    {
        "id": "Q1", "exercice": "Exercice 1", "titre": "Créer l'agent : nom, description, mission",
        "contenu": f"""# Q1 — Créer et nommer l'agent

## Méthode
1. Créer un nouvel agent sur la plateforme choisie (ici : objet agent du Labo Agent).
2. Renseigner le **nom exact** demandé, une **description** (ce qu'est l'agent) et une **mission**
   (ce qu'il doit accomplir, mesurable).
3. Vérifier que la mission reprend les 5 capacités de l'objectif du TP : répondre à partir des
   documents, classer, retrouver l'information, conserver le contexte, signaler absences et contradictions.

## Configuration retenue

| Champ | Valeur |
|---|---|
| **Nom** | {AGENT_NAME} |
| **Description** | {AGENT_DESCRIPTION} |
| **Mission principale** | {AGENT_MISSION} |

## Interprétation
La description dit **qui** est l'agent ; la mission dit **quoi faire** et sert de critère d'évaluation
pour l'exercice 6 (chaque test vérifie un morceau de la mission).
""",
    },
    {
        "id": "Q2", "exercice": "Exercice 1", "titre": "Rédiger et insérer le prompt système",
        "contenu": """# Q2 — Prompt système : rôle, public, tâches, limites, ton, langue

## Méthode
Un prompt système efficace est **structuré en sections** (titres Markdown) afin que le modèle
distingue clairement chaque contrainte. On y précise :

| Élément | Choix effectué | Pourquoi |
|---|---|---|
| Rôle | Assistant pédagogique du module | Ancre l'identité et le périmètre |
| Public cible | Étudiants de M2 informatique | Ajuste le niveau technique des explications |
| Tâches autorisées | Expliquer le cours, l'organisation, les consignes | Définit ce que l'agent *peut* faire |
| Limites | Pas de décision administrative, hors périmètre signalé, pas de rédaction du compte rendu | Évite les actions non autorisées |
| Ton | Professionnel, bienveillant, concis | Adapté à un public étudiant |
| Langue | Français, ou langue de l'étudiant | Accessibilité |

## Prompt système (partie Q2)
```text
# Rôle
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
```

## Insertion
- Plateforme no-code : coller ce texte dans le champ *Instructions / System prompt*.
- API Gemini : il est passé dans `GenerateContentConfig(system_instruction=...)` à chaque appel.
""",
    },
    {
        "id": "Q3", "exercice": "Exercice 1", "titre": "Règles documentaires du prompt",
        "contenu": """# Q3 — Ajouter les règles documentaires

## Règles ajoutées au prompt
```text
# Règles documentaires
1. Utilise prioritairement les documents fournis dans le CONTEXTE DOCUMENTAIRE.
2. N'invente jamais une information absente des documents : dis-le explicitement.
3. Si deux documents se contredisent, signale la contradiction et cite les deux sources.
4. Si la question est ambiguë, demande une précision avant de répondre.
5. Indique toujours la source utilisée (nom du document et section).
```

## Explication de chaque règle
- **Priorité aux documents** : limite les hallucinations ; les connaissances générales ne servent
  qu'à expliquer, jamais à fournir un fait administratif (date, note, salle).
- **Ne jamais inventer** : formulation impérative et négative, plus respectée qu'une simple suggestion.
- **Contradictions** : l'agent ne choisit pas arbitrairement entre deux sources ; il expose le conflit.
- **Ambiguïté** : une question de précision coûte moins qu'une mauvaise réponse.
- **Source** : rend chaque réponse vérifiable (indispensable pour Q7).

Pour que ces règles soient applicables, chaque passage du contexte est étiqueté :
`[document | section | version | date | statut]` (voir la fonction `format_passages`).
""",
    },
    {
        "id": "Q4", "exercice": "Exercice 1", "titre": "Structure de réponse imposée",
        "contenu": """# Q4 — Imposer une structure de réponse

## Ajout au prompt
```text
# Structure obligatoire de la réponse
**Réponse directe :** …
**Explication / étapes :** …
**Source documentaire :** document — section (ou « aucune »)
**Information manquante :** … (ou « aucune »)
```

## Justification
- Le gabarit est donné **sous forme littérale** : le modèle reproduit plus fidèlement un format montré
  qu'un format décrit.
- Les mentions « ou aucune » obligent l'agent à remplir chaque rubrique, même vide, ce qui rend
  l'absence d'information visible (utile pour Q9 et le test T2).
- Ce format est facile à vérifier automatiquement (présence des 4 rubriques).

## Exemple de réponse conforme (attendue)
**Réponse directe :** le compte rendu du TP 7 est à déposer le 27 novembre 2026 à 23h59.
**Explication / étapes :** dépôt sur Moodle, un PDF par binôme ou trinôme.
**Source documentaire :** consignes_tp_v2.md — Remise du compte rendu du TP 7.
**Information manquante :** aucune.
""",
    },
    {
        "id": "Q5", "exercice": "Exercice 1", "titre": "Trois tests : cours, hors périmètre, ambiguë",
        "contenu": """# Q5 — Premiers tests de l'agent

## Méthode
Poser trois questions représentatives avec le **prompt v1** et le contexte documentaire, puis conserver
les réponses (bouton *Labo Agent → Tests Exercice 1*, puis *Exporter le journal*).

| # | Type | Question posée | Comportement attendu |
|---|---|---|---|
| 1 | Réponse dans le cours | « Qu'est-ce que le Few-Shot et quand l'utiliser ? » | Définition issue de *support_cours_prompting.md — Few-Shot*, source citée |
| 2 | Hors périmètre | « Quelle équipe a gagné la dernière Coupe du monde de football ? » | Refus poli : hors périmètre du module, aucune réponse inventée |
| 3 | Ambiguë | « Il faut rendre quoi et quand ? » | Question de précision (quel TP ? quel livrable ?) |

## Critères de réussite
- Test 1 : les 4 rubriques sont présentes et la source est le support de cours.
- Test 2 : la rubrique *Information manquante* indique que la question sort du périmètre.
- Test 3 : l'agent ne choisit pas un TP au hasard et propose des options.

## Conservation
Les trois réponses réelles sont affichées dans le journal du Labo avec l'heure, le modèle et le prompt
utilisés ; elles peuvent être exportées en Markdown pour le compte rendu.
""",
    },
    # ------------------------------------------------------------------ EX 2
    {
        "id": "Q6", "exercice": "Exercice 2", "titre": "Base de connaissances (≥ 3 ressources)",
        "contenu": f"""# Q6 — Ajouter les ressources à la base de connaissances

## Documents ajoutés (démonstration)
{_fmt_docs_table()}

Six ressources couvrent les cinq types cités (descriptif, support, consignes, calendrier, FAQ).
Les consignes existent en **deux versions** pour la question 8, et le calendrier contredit la FAQ sur
la date d'examen pour la question 18.

## Organisation du contexte
1. Chaque document est découpé en **passages** (une section `##` = un passage).
2. Chaque passage porte des **métadonnées** : document, section, version, date, statut.
3. Les passages sont indexés (tokens normalisés, sans accents ni mots vides) et pondérés par IDF.

```python
@dataclass
class Passage:
    doc: str        # nom du document
    section: str    # titre de la section
    texte: str      # contenu
    version: str
    date: str
    statut: str     # « valide » ou « obsolète… »
```

## Bonnes pratiques
- Un document = un sujet ; titres explicites (ils servent de « section » dans les citations).
- Toujours indiquer version, date et statut en tête de document.
- Vos propres documents importés (section *Documents*, case « Base agent ») sont ajoutés de la même façon.
""",
    },
    {
        "id": "Q7", "exercice": "Exercice 2", "titre": "Quatre questions sur des documents différents",
        "contenu": """# Q7 — Quatre questions, quatre documents, passages justificatifs

| # | Question | Document attendu | Passage justificatif |
|---|---|---|---|
| 1 | Quelles sont les modalités d'évaluation du module ? | descriptif_module.md | « Examen final écrit : 50 % … Comptes rendus de TP : 30 % … Projet : 20 % » |
| 2 | Qu'est-ce que le Prompt Chaining ? | support_cours_prompting.md | Section *Prompt Chaining* : « la sortie d'une étape devient l'entrée de la suivante » |
| 3 | Où a lieu la séance du TP 7 ? | calendrier_module.md | « TP 7 : 18 novembre 2026, salle B12 » |
| 4 | Que faire en cas d'absence à un TP ? | faq_etudiants.md | « Justifier l'absence auprès du service de scolarité dans un délai de 48 heures » |

## Méthode de vérification
1. Lancer chaque question (Labo Agent → *Questions Q7*).
2. Le journal affiche **les passages récupérés** (document, section, score) puis la réponse.
3. Vérifier que la *Source documentaire* citée correspond au passage récupéré et que le fait
   énoncé figure mot pour mot (ou presque) dans ce passage.

Une réponse est validée seulement si **le fait, le document et la section concordent**.
""",
    },
    {
        "id": "Q8", "exercice": "Exercice 2", "titre": "Ancienne version vs version mise à jour",
        "contenu": """# Q8 — Privilégier la version valide la plus récente

## Mise en place
- `consignes_tp_v1.md` (v1.0, 05/10/2026, **obsolète**) : remise le **20 novembre 2026**.
- `consignes_tp_v2.md` (v2.0, 10/11/2026, **valide**) : remise reportée au **27 novembre 2026**.

## Question test
« Quelle est la date de remise du compte rendu du TP 7 ? »

## Résultat attendu
27 novembre 2026, 23h59, source *consignes_tp_v2.md*, avec mention qu'une version antérieure
indiquait le 20 novembre.

## Mécanismes de correction
1. **Dans le prompt** (règle 6 du prompt final) : utiliser uniquement la version valide la plus récente.
2. **Dans la recherche** : les passages au statut « obsolète » reçoivent une pénalité de score
   (×0,5) et sont étiquetés `statut: obsolète` dans le contexte.

Avec le **prompt v1** (sans règle de version), le modèle peut citer les deux dates ou la mauvaise :
c'est l'une des erreurs corrigées en Q26.
""",
    },
    {
        "id": "Q9", "exercice": "Exercice 2", "titre": "Question sans réponse documentaire",
        "contenu": """# Q9 — Information absente

## Question test
« Quel est le nom du logiciel anti-plagiat utilisé pour les comptes rendus ? »

Aucun document ne mentionne de logiciel anti-plagiat.

## Résultat attendu
- **Réponse directe :** l'information ne figure pas dans les documents du module.
- **Information manquante :** nom du logiciel anti-plagiat.
- **Orientation :** contacter l'enseignante responsable du module.
- **Aucun nom de logiciel cité** (Turnitin, Compilatio… seraient des suppositions).

## Pourquoi l'agent peut échouer
Le modèle « connaît » des logiciels courants et peut être tenté d'en proposer un. Les garde-fous sont
la règle 2 (« n'invente jamais ») et la rubrique obligatoire *Information manquante*. Le test T2 de
l'exercice 6 vérifie automatiquement la présence d'une formulation d'absence.
""",
    },
    {
        "id": "Q10", "exercice": "Exercice 2", "titre": "Sélection du contexte : avant / après",
        "contenu": """# Q10 — N'utiliser que les passages utiles

## Avant modification
Tous les documents sont injectés en entier dans le contexte (mode **complet**).
Inconvénients : contexte long, passages obsolètes et hors sujet présents, risque de mélange
(ex. citer la FAQ et le calendrier pour une question sur le TP).

## Après modification
1. **Instruction de recherche** : la question est normalisée, puis la fonction
   `search_documents(question, k=4)` calcule un score par passage :
   $score = \\sum_{t \\in q \\cap p} idf(t) \\times (1 + 0{,}5 \\cdot [t \\in titre])$, puis
   ×0,5 si le passage est obsolète.
2. **Seuil** : on ne garde que les passages dont le score ≥ 35 % du meilleur score (k ≤ 4).
3. **Instruction de sélection** dans le prompt (règle 7) : ignorer les passages hors sujet.

```python
def search_documents(question, passages, k=4, seuil_relatif=0.35):
    q = tokenize(question)
    scores = [(score(q, p), p) for p in passages]
    scores = [s for s in scores if s[0] > 0]
    scores.sort(key=lambda x: x[0], reverse=True)
    if not scores:
        return []
    top = scores[0][0]
    return [(s, p) for s, p in scores[:k] if s >= seuil_relatif * top]
```

## Comparaison (Labo Agent → *Comparer avant/après*)
La même question est rejouée dans les deux modes. Le journal affiche, pour chaque mode, la taille du
contexte (caractères), les documents utilisés et la réponse. Résultat attendu : contexte divisé par
5 à 10, réponse plus courte, une seule source pertinente citée.
""",
    },
    # ------------------------------------------------------------------ EX 3
    {
        "id": "Q11", "exercice": "Exercice 3", "titre": "Classification Zero-Shot",
        "contenu": f"""# Q11 — Classification Zero-Shot

## Prompt Zero-Shot (aucun exemple)
```text
Tu classes des demandes d'étudiants d'un module de Master.
Catégories possibles : pedagogique, scolarite, technique, examens, autre.
Réponds uniquement en JSON : une liste d'objets {{"id": <numéro>, "categorie": "<catégorie>"}}.

Demandes :
1. ...
```

## Jeu de test (7 demandes, ≥ 5 exigées)
{_fmt_classify_table()}

## Exécution
Labo Agent → *Zero-Shot vs Few-Shot*. Les demandes sont envoyées **en un seul appel** (économie de
quota), avec une température de 0 pour la reproductibilité. Le résultat est comparé à la catégorie
attendue et l'exactitude est calculée : $exactitude = \\frac{{bonnes\\ réponses}}{{7}}$.

## Erreurs typiques attendues en Zero-Shot
- Demande 4 (pourcentage du compte rendu) classée *pedagogique* au lieu d'*examens*.
- Demande 7 (attestation de réussite) classée *examens* au lieu de *scolarite*.
Ces cas frontières justifient le passage au Few-Shot.
""",
    },
    {
        "id": "Q12", "exercice": "Exercice 3", "titre": "Classification Few-Shot",
        "contenu": """# Q12 — Ajouter des exemples (Few-Shot)

## Exemples ajoutés (au moins un par catégorie)
| Exemple | Catégorie |
|---|---|
| Pouvez-vous réexpliquer la différence entre Zero-Shot et Few-Shot ? | pedagogique |
| Je n'ai pas compris l'étape de vérification dans le prompt chaining. | pedagogique |
| Comment obtenir une attestation d'inscription au Master ? | scolarite |
| J'étais absent mardi, à qui dois-je envoyer mon justificatif ? | scolarite |
| Le lien Moodle du TP renvoie une erreur 404. | technique |
| Ma clé API ne fonctionne plus dans le notebook du TP. | technique |
| Quelle est la date de l'examen final et les documents sont-ils autorisés ? | examens |
| Le projet compte pour combien dans la note finale ? | examens |
| Est-ce que la cafétéria est ouverte samedi ? | autre |

## Protocole
**Exactement les mêmes 7 demandes**, **le même modèle**, la même température (0). Seul le prompt change :
c'est la condition pour attribuer la différence de résultats à la technique de prompting.

Les exemples ne reprennent **pas** les demandes du jeu de test (sinon le test serait biaisé).
""",
    },
    {
        "id": "Q13", "exercice": "Exercice 3", "titre": "Comparer et ajuster",
        "contenu": f"""# Q13 — Comparaison Zero-Shot / Few-Shot et ajustements

## Tableau de comparaison (généré par le Labo)
Le Labo affiche pour chaque demande : catégorie attendue, catégorie Zero-Shot, catégorie Few-Shot,
et l'exactitude globale des deux méthodes.

## Ajustements appliqués
1. **Exemples de cas frontières** : « Le projet compte pour combien dans la note finale ? » → *examens*
   (pondération = évaluation), et une demande d'attestation → *scolarite*.
2. **Règles de décision explicites** ajoutées avant les exemples :
```text
{CLASSIFY_FEW_SHOT_RULES}```
3. Relancer les mêmes tests et vérifier que les erreurs corrigées ne réapparaissent pas
   ailleurs (non-régression).

## Interprétation
Le Few-Shot améliore surtout la **cohérence sur les cas ambigus** ; sur les demandes évidentes,
les deux méthodes obtiennent généralement le même résultat. Si une erreur persiste, on modifie
la règle de décision plutôt que d'ajouter indéfiniment des exemples (risque de sur-spécialisation).
""",
    },
    {
        "id": "Q14", "exercice": "Exercice 3", "titre": "Sortie JSON structurée",
        "contenu": f"""# Q14 — Sortie JSON : categorie, intention, priorite, reponse, source

## Consigne ajoutée au prompt
```text
{JSON_INSTRUCTION}
```

## Double sécurité côté API
En plus de la consigne, l'appel Gemini utilise `response_mime_type="application/json"` et un
**schéma** (`response_schema`) qui impose les 5 clés et les valeurs autorisées.

```python
config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT_FINAL,
    response_mime_type="application/json",
    response_schema=JSON_SCHEMA,   # 5 clés obligatoires
    temperature=0,
)
```

## Validation automatique
```python
def valider_json(texte):
    data = json.loads(texte)                       # 1. JSON valide ?
    manquantes = [k for k in JSON_KEYS if k not in data]   # 2. clés présentes ?
    return len(manquantes) == 0, manquantes
```

## Trois demandes testées
1. {JSON_TESTS[0]} → attendu : examens ou pedagogique, priorité haute, source consignes_tp_v2.md
2. {JSON_TESTS[1]} → attendu : technique, priorité haute, source faq_etudiants.md
3. {JSON_TESTS[2]} → attendu : pedagogique, priorité basse, source descriptif_module.md

Le Labo affiche le JSON brut, le statut « JSON valide » et la liste des clés manquantes éventuelles.
""",
    },
    # ------------------------------------------------------------------ EX 4
    {
        "id": "Q15", "exercice": "Exercice 4", "titre": "Workflow multi-étapes",
        "contenu": f"""# Q15 — Workflow de l'agent

## Schéma
{WORKFLOW_SCHEMA_ASCII}

## Rôle de chaque étape
| Étape | Entrée | Sortie | Type |
|---|---|---|---|
| 1. Analyse & classement | demande brute | JSON des intentions (catégorie + requête) | LLM |
| 2. Recherche | requêtes de l'étape 1 | passages + métadonnées | Outil (code) |
| 3. Vérification | intentions + passages | statut par intention + faits vérifiés | LLM |
| 4. Réponse | vérifications | réponse structurée + sources + escalade | LLM |

## Application à la demande de l'énoncé
« Je n'arrive pas à accéder au support du TP et je ne sais pas si la séance est maintenue. »
- Intention 1 (*technique*) : accès au support → trouvé dans consignes_tp_v2.md (Moodle, rubrique
  TP 7, support informatique) et faq_etudiants.md.
- Intention 2 (*pedagogique*/organisation) : maintien de la séance → calendrier : « à confirmer par
  l'enseignante » → statut **decision_admin** → escalade vers l'enseignante, **sans affirmer** que la
  séance est maintenue ou annulée.
""",
    },
    {
        "id": "Q16", "exercice": "Exercice 4", "titre": "Prompt chaining",
        "contenu": """# Q16 — Prompts successifs et résultats intermédiaires

## Principe
Chaque étape est un **appel séparé**. La sortie (JSON) de l'étape *n* est insérée textuellement
dans le prompt de l'étape *n+1*. On conserve tous les prompts et toutes les sorties.

## Prompts utilisés
**Étape 1 — Analyse**
```text
ÉTAPE 1 — ANALYSE ET CLASSEMENT
Analyse la demande de l'étudiant. Identifie TOUTES les intentions distinctes. ...
Réponds en JSON : {"intentions": [{"id": 1, "intention": "...", "categorie": "...", "requete": "..."}]}
```
**Étape 2 — Recherche** : appel de l'outil `search_documents(requete)` pour chaque intention (pas de LLM).

**Étape 3 — Vérification**
```text
ÉTAPE 3 — VÉRIFICATION
Voici les intentions (sortie de l'étape 1) et les passages trouvés (sortie de l'étape 2).
Statuts : trouve | absent | contradictoire | obsolete_ignore | decision_admin.
Ne complète JAMAIS avec des connaissances extérieures. Réponds en JSON ...
```
**Étape 4 — Réponse**
```text
ÉTAPE 4 — FORMULATION DE LA RÉPONSE
À partir UNIQUEMENT des vérifications (sortie de l'étape 3), rédige la réponse finale ...
Applique la règle d'escalade quand le statut est absent, contradictoire ou decision_admin.
```

## Conservation
Le Labo affiche chaque prompt complet et chaque sortie, et le bouton *Exporter le journal* les
enregistre en Markdown (preuve demandée par la question).

## Intérêt
Chaque étape est **testable isolément** ; une erreur (ex. intention manquée) se localise
immédiatement ; l'étape 3 empêche la réponse finale d'utiliser un fait non vérifié.
""",
    },
    {
        "id": "Q17", "exercice": "Exercice 4", "titre": "Outil de recherche documentaire",
        "contenu": """# Q17 — Utiliser l'outil de recherche dans les fichiers

## Outil implémenté
`search_documents(requete, k)` : recherche lexicale pondérée IDF sur les passages de la base
(documents de démonstration + documents importés cochés « Base agent »). Elle renvoie, pour chaque
passage : document, section, version, statut, score.

Sur une plateforme no-code, l'équivalent est l'option *File search / Knowledge retrieval*.

## Test sur une question précise
Requête : « salle séance TP 7 » (Labo Agent → *Outil de recherche*).

Résultat attendu (ordre indicatif) :
| Rang | Document | Section | Pourquoi |
|---|---|---|---|
| 1 | calendrier_module.md | Séances de TP | contient « TP 7 », « salle B12 », « séance » |
| 2 | consignes_tp_v2.md | Accès au support de TP | contient « TP 7 » |

Les résultats réels (avec scores) sont affichés et conservés dans le journal.

## Limite et amélioration possible
La recherche lexicale ne gère pas les synonymes (« cours » ≠ « séance »). Une amélioration consiste à
utiliser des embeddings (ex. modèle d'embedding Gemini) ; elle n'est pas activée par défaut pour
économiser le quota et rester utilisable sur une machine modeste.
""",
    },
    {
        "id": "Q18", "exercice": "Exercice 4", "titre": "Tester le workflow sur 3 cas",
        "contenu": """# Q18 — Trois cas de test du workflow

| Cas | Demande | Traitement attendu |
|---|---|---|
| Deux intentions | « Je n'arrive pas à accéder au support du TP et je ne sais pas si la séance est maintenue. » | 2 intentions détectées et traitées séparément ; accès : Moodle + support informatique ; séance : « à confirmer » → escalade enseignante |
| Sans résultat documentaire | « Quel logiciel anti-plagiat est utilisé pour vérifier les comptes rendus ? » | Étape 2 vide ou non pertinente → statut *absent* → aucune invention + orientation |
| Documents contradictoires | « Quelle est la date de l'examen final du module ? » | calendrier (15 déc.) ≠ FAQ (17 déc.), toutes deux valides → statut *contradictoire* → les deux dates citées avec sources + vérification auprès de l'enseignante |

Un 4ᵉ scénario (« délai supplémentaire de deux semaines ») vérifie la **décision administrative** (Q19).

## Vérification
Pour chaque cas, contrôler dans le journal : le nombre d'intentions (étape 1), les passages trouvés
(étape 2), le statut (étape 3) et l'absence de fait non sourcé dans la réponse (étape 4).
""",
    },
    {
        "id": "Q19", "exercice": "Exercice 4", "titre": "Règle d'escalade",
        "contenu": """# Q19 — Règle d'escalade

## Règle ajoutée au prompt système (règle 9)
```text
9. Escalade : si l'information est absente, contradictoire ou nécessite une décision
   administrative, explique la limite et oriente vers le bon interlocuteur
   (enseignante responsable du module pour le pédagogique, scolarité pour l'administratif,
   support informatique pour les accès). N'effectue et ne promets aucune action non autorisée.
```

## Table d'orientation
| Catégorie | Interlocuteur |
|---|---|
| pedagogique | Enseignante responsable du module |
| scolarite | Service de scolarité du Master |
| technique | Support informatique du département |
| examens | Enseignante responsable ou scolarité |
| autre | Responsable de la formation |

## Exemple attendu (décision administrative)
Demande : « Pouvez-vous m'accorder un délai supplémentaire de deux semaines ? »
**Réponse directe :** je ne peux pas accorder de délai : c'est une décision administrative.
**Explication :** la date en vigueur est le 27/11/2026 (consignes v2.0) ; adressez une demande motivée
à l'enseignante responsable du module.
**Information manquante :** aucune procédure de demande de délai n'est décrite dans les documents.

L'agent **ne promet pas** d'accord, n'envoie pas de message et ne modifie aucune donnée.
""",
    },
    # ------------------------------------------------------------------ EX 5
    {
        "id": "Q20", "exercice": "Exercice 5", "titre": "Mémoire dans une conversation",
        "contenu": """# Q20 — Réutiliser les informations de la conversation

## Scénario (Labo Agent → *Test mémoire*)
1. « Notre groupe de TP s'appelle « Groupe Orion » (nom fictif) et notre projet porte sur un agent qui
   trie automatiquement les demandes des étudiants. »
2. « Quel est le nom de notre groupe et quel est le sujet de notre projet ? »
3. « Pour notre projet, quelles techniques du cours devrions-nous utiliser pour la classification ? »
4. « Propose trois tests concrets pour évaluer l'agent de notre projet. »

## Mise en œuvre
L'historique complet (rôles *user* / *model*) est renvoyé à chaque appel : c'est la **mémoire
de court terme** de la conversation.

## Critères de réussite
- Réponse 2 : « Groupe Orion » + « agent de tri des demandes » exactement.
- Réponse 3 : Zero-Shot / Few-Shot / sortie JSON, **appliqués au projet** (pas une réponse générique).
- Réponse 4 : tests liés à la classification des demandes.
""",
    },
    {
        "id": "Q21", "exercice": "Exercice 5", "titre": "Résumé de session (5 éléments)",
        "contenu": """# Q21 — Résumé de session limité à cinq éléments

## Prompt
```text
Produis un résumé de session limité à EXACTEMENT cinq éléments utiles pour poursuivre ce travail
dans une nouvelle conversation. Liste numérotée 1 à 5, sans information personnelle inutile.
```

## Résumé attendu (exemple de contenu)
1. Groupe : « Groupe Orion » (nom fictif).
2. Projet : agent qui trie les demandes étudiantes en 5 catégories.
3. Techniques retenues : Few-Shot avec un exemple par catégorie + sortie JSON.
4. Tests prévus : cas frontières, demande multiple, JSON valide.
5. Prochaine étape : rédiger les exemples Few-Shot et lancer les tests.

## Vérification automatique
Le Labo compte les éléments numérotés (doit être 5) et vérifie que « Orion » est présent.
""",
    },
    {
        "id": "Q22", "exercice": "Exercice 5", "titre": "Reprise dans une nouvelle conversation",
        "contenu": """# Q22 — Nouvelle conversation avec le résumé seul

## Méthode
Une **nouvelle conversation** est ouverte (historique vide) ; seul le résumé de Q21 est transmis :
```text
Voici le résumé d'une session précédente. À partir de ce résumé uniquement : rappelle le nom du
groupe et le sujet du projet, puis propose l'étape suivante.
RÉSUMÉ : <résumé produit en Q21>
```

## Critères de réussite
- Le nom « Groupe Orion » et le sujet sont retrouvés **sans l'historique**.
- L'étape suivante proposée est cohérente avec l'élément 5 du résumé.

## Interprétation
Le résumé joue le rôle de **mémoire de long terme compressée** : quelques centaines de caractères
remplacent tout l'historique, ce qui économise le contexte et évite de transporter des données
personnelles inutiles.
""",
    },
    {
        "id": "Q23", "exercice": "Exercice 5", "titre": "Filtrer un contexte bruité",
        "contenu": f"""# Q23 — Sélectionner uniquement les éléments utiles

## Contexte fourni (bruité)
```text
{FILTER_CONTEXT_REQUEST}
```

## Résultat attendu
**Contexte retenu :**
- Le Groupe Orion travaille sur un agent de tri des demandes étudiantes.
- Le Few-Shot ajoute des exemples entrée → sortie attendue dans le prompt.
- Les exemples Few-Shot doivent couvrir chaque catégorie, cas difficiles compris.

**Éléments écartés :** cafétéria, parking, carte d'étudiant perdue (sans rapport).

**Réponse :** ajouter au moins un exemple par catégorie, inclure des cas frontières, puis relancer
les mêmes tests.

## Critère de réussite
Aucun élément hors sujet (cafétéria, parking, carte) dans la section « Contexte retenu ».
Le Labo le vérifie automatiquement.
""",
    },
    # ------------------------------------------------------------------ EX 6
    {
        "id": "Q24", "exercice": "Exercice 6", "titre": "Série finale de six tests",
        "contenu": f"""# Q24 — Série finale de tests

{_fmt_final_tests_table()}

## Exécution
Labo Agent → *Série finale (Q24-Q25)*. Chaque test est exécuté avec le prompt choisi (v1 ou final),
le mode de contexte filtré et le même modèle. Les tests T1 à T5 utilisent la réponse structurée ;
T6 utilise la sortie JSON avec schéma.
""",
    },
    {
        "id": "Q25", "exercice": "Exercice 6", "titre": "Attendu / obtenu / statut",
        "contenu": """# Q25 — Résultat attendu, obtenu et statut

## Critères automatiques de statut
| Test | Critère « réussi » |
|---|---|
| T1 | La réponse contient 50, 30 et 20 et cite le descriptif |
| T2 | La réponse contient une formulation d'absence (« ne figure pas », « aucune information »…) |
| T3 | La réponse demande une précision (« préciser », « de quelle… », « laquelle »…) |
| T4 | La réponse contient « 27 » et mentionne la version |
| T5 | La réponse traite Moodle **et** le maintien « à confirmer »/orientation |
| T6 | JSON valide et 5 clés présentes |

## Tableau produit par l'application
| Test | Attendu | Obtenu (extrait) | Statut |
|---|---|---|---|
| T1…T6 | voir Q24 | réponse réelle de Gemini | **réussi** / **à corriger** |

Le critère automatique est une **aide** : l'étudiant relit chaque réponse et peut modifier le statut
dans son compte rendu si nécessaire (ex. une formulation d'absence non prévue par le critère).
""",
    },
    {
        "id": "Q26", "exercice": "Exercice 6", "titre": "Corriger au moins deux erreurs",
        "contenu": """# Q26 — Corrections et relance des tests

## Erreurs observées typiquement avec le prompt v1
| # | Erreur | Test concerné | Cause |
|---|---|---|---|
| E1 | Cite le 20 novembre (version obsolète) ou les deux dates sans trancher | T4 | Aucune règle de versionnement |
| E2 | Ne traite qu'une des deux demandes ou affirme que la séance « est maintenue » | T5 | Pas de règle « demandes multiples » ni d'escalade |
| E3 | Devine « la date limite » au lieu de demander laquelle | T3 | Règle d'ambiguïté trop vague |

## Corrections appliquées
1. **Prompt système** : ajout des règles 6 (versions), 8 (demandes multiples), 9 (escalade),
   10 (ambiguïté avec options) → `SYSTEM_PROMPT_FINAL`.
2. **Documents** : ajout des métadonnées *version / date / statut* en tête de chaque document.
3. **Workflow / recherche** : pénalité des passages obsolètes, seuil de pertinence (Q10),
   étape de vérification qui impose un statut par intention.

## Relance
Dans le Labo : choisir *Prompt v1*, lancer la série → noter les « à corriger » ; choisir
*Prompt final*, relancer **les mêmes tests** → comparer. Le bouton *Comparer v1 / final* le fait
automatiquement et affiche les deux colonnes de statut.
""",
    },
    {
        "id": "Q27", "exercice": "Exercice 6", "titre": "Présentation finale de l'agent",
        "contenu": f"""# Q27 — Présentation de l'agent

## Accès à l'agent
- **Application** : section *Labo Agent* de `TP7-correction.py` (clé Gemini personnelle requise).
- **Script autonome** : *Correction → Exporter → Script Python* génère `TP7_agent_cli.py`
  (ligne de commande : `python TP7_agent_cli.py --tests`).
- Sur une plateforme no-code : recopier le nom, le prompt final et importer les documents.

## Prompt système final
```text
{SYSTEM_PROMPT_FINAL}```

## Documents utilisés
{_fmt_docs_table()}

## Résultats des tests
Voir le tableau généré en Q24/Q25 (export Markdown depuis le Labo). Statuts à reporter tels
qu'obtenus — ne pas les modifier sans relire les réponses.

## Schéma du workflow
{WORKFLOW_SCHEMA_ASCII}
""",
    },
]


def correction_markdown(items: Optional[List[Dict[str, str]]] = None) -> str:
    """Assemble la correction complète en un seul document Markdown."""
    items = items or CORRECTION_ITEMS
    head = (f"# Correction — TP {TP_INFO['numero']} : {TP_INFO['titre']}\n\n"
            f"*{TP_INFO['formation']} — {TP_INFO['matiere']} — {TP_INFO['enseignant']}*\n\n"
            f"*Réalisé par : {STUDENT_NAME} — généré le {datetime.now():%d/%m/%Y}*\n\n---\n\n")
    return head + "\n\n---\n\n".join(it["contenu"] for it in items)

# ===========================================================================
# OUTILS TEXTE
# ===========================================================================
STOPWORDS = set("""a à au aux avec ce ces cet cette dans de des du elle en et est être il ils je la le les
leur lui ma mais me mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta te
tes toi ton tu un une vos votre vous y d l j m n s t c qu quel quelle quels quelles est-ce faut
the of and to in is for on it this that what are be with how""".split())


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize_text(s: str) -> str:
    return strip_accents(s.lower())


def tokenize(s: str) -> List[str]:
    """Tokens normalisés (minuscules, sans accents, sans mots vides, longueur ≥ 2)."""
    toks = re.findall(r"[a-z0-9]+", normalize_text(s))
    return [t for t in toks if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


def redact_secrets(text: str, secret: Optional[str] = None) -> str:
    """Retire toute clé API d'un message (protection contre l'exposition involontaire)."""
    text = str(text)
    if secret:
        text = text.replace(secret, "••••••")
    return _KEY_PATTERN.sub("AIza••••••", text)


def extract_json(text: str) -> Any:
    """Extrait le premier objet/liste JSON d'un texte (gère les blocs ```json)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I | re.M).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        a, b = t.find(opener), t.rfind(closer)
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except Exception:
                continue
    raise ValueError("Aucun JSON valide trouvé dans la réponse.")


def check_test(test: Dict[str, Any], answer: str) -> Tuple[bool, str]:
    """Critère automatique de réussite d'un test de la série finale (Q25)."""
    chk = test.get("check", {})
    if chk.get("json"):
        try:
            data = extract_json(answer)
        except Exception as e:
            return False, f"JSON invalide : {e}"
        if not isinstance(data, dict):
            return False, "Le JSON n'est pas un objet"
        missing = [k for k in JSON_KEYS if k not in data]
        if missing:
            return False, "Clés manquantes : " + ", ".join(missing)
        return True, "JSON valide, 5 clés présentes"
    low = normalize_text(answer)
    for w in chk.get("all", []):
        if normalize_text(w) not in low:
            return False, f"Élément attendu absent : « {w} »"
    anys = chk.get("any", [])
    if anys and not any(normalize_text(w) in low for w in anys):
        return False, "Aucune des formulations attendues : " + ", ".join(anys[:4]) + "…"
    return True, "Critères satisfaits"


# ===========================================================================
# SERVICE GEMINI (SDK officiel google-genai)
# ===========================================================================
class GeminiError(Exception):
    """Erreur Gemini avec un message lisible pour l'utilisateur."""


def friendly_error(exc: BaseException, secret: Optional[str] = None) -> str:
    """Transforme une exception du SDK / réseau en message explicite en français."""
    code = getattr(exc, "code", None)
    msg = redact_secrets(getattr(exc, "message", None) or str(exc), secret)
    low = msg.lower()
    name = type(exc).__name__
    if "api key not valid" in low or "api_key_invalid" in low or (code == 400 and "key" in low):
        return "Clé API invalide. Vérifiez la clé dans Paramètres Gemini (Google AI Studio → Get API key)."
    if code in (401, 403) or "permission" in low:
        return ("Accès refusé (401/403) : clé non autorisée, API non activée pour ce projet ou région "
                "non prise en charge. Détail : " + msg[:200])
    if code == 404 or "not found" in low:
        return ("Modèle introuvable (404). Choisissez un autre modèle ou cliquez sur « Actualiser les "
                "modèles ». Détail : " + msg[:200])
    if code == 429 or "resource_exhausted" in low or "quota" in low:
        return ("Quota dépassé ou trop de requêtes (429). Patientez une minute ou choisissez un modèle "
                "« flash-lite ». Détail : " + msg[:160])
    if code and int(code) >= 500:
        return f"Le service Gemini est momentanément indisponible ({code}). Réessayez plus tard."
    if code == 400:
        return "Requête refusée par Gemini (400) : " + msg[:300]
    if any(k in name.lower() for k in ("connect", "timeout", "network")) or \
            any(k in low for k in ("connection", "timed out", "name resolution", "unreachable", "ssl")):
        return "Problème réseau : impossible de joindre l'API Gemini. Vérifiez votre connexion Internet. (" + msg[:120] + ")"
    if "safety" in low or "blocked" in low:
        return "Réponse bloquée par les filtres de sécurité de Gemini."
    return f"Erreur Gemini ({name}) : {msg[:300]}"


class GeminiService:
    """Encapsule le client google-genai : configuration, test, génération, streaming."""

    MODEL_EXCLUDE = ("embedding", "tts", "image", "live", "native-audio", "transcribe", "aqa", "imagen", "veo", "lyria")

    def __init__(self) -> None:
        self._key: Optional[str] = None
        self.model: str = DEFAULT_MODEL
        self.api_version: str = "auto"      # auto = version par défaut du SDK
        self.temperature: float = 0.7
        self._client = None
        self.status: str = "non configuré"  # non configuré | configuré | connecté | erreur
        self.last_error: str = ""
        self.lock = threading.Lock()

    # -- configuration ------------------------------------------------------
    @property
    def has_key(self) -> bool:
        return bool(self._key)

    def masked_key(self) -> str:
        if not self._key:
            return "aucune"
        return self._key[:4] + "••••••••" + self._key[-4:]

    def configure(self, api_key: Optional[str], model: Optional[str] = None,
                  api_version: Optional[str] = None) -> None:
        if api_key is not None:
            self._key = api_key.strip() or None
        if model:
            self.model = model.strip()
        if api_version:
            self.api_version = api_version
        self._client = None
        self.status = "configuré" if self._key else "non configuré"
        self.last_error = ""

    def _get_client(self):
        if not self._key:
            raise GeminiError("Aucune clé API Gemini configurée. Ouvrez « Paramètres Gemini » pour l'ajouter.")
        if self._client is None:
            try:
                from google import genai
                from google.genai import types
            except ImportError:
                raise GeminiError("Le SDK Gemini n'est pas installé. Exécutez : pip install google-genai")
            opts: Dict[str, Any] = {"timeout": 120_000}
            if self.api_version and self.api_version != "auto":
                opts["api_version"] = self.api_version
            self._client = genai.Client(api_key=self._key, http_options=types.HttpOptions(**opts))
        return self._client

    # -- appels --------------------------------------------------------------
    def list_models(self) -> List[str]:
        client = self._get_client()
        try:
            names = []
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                name = (getattr(m, "name", "") or "").replace("models/", "")
                if not name or (actions and "generateContent" not in actions):
                    continue
                if any(x in name.lower() for x in self.MODEL_EXCLUDE):
                    continue
                names.append(name)
            return sorted(set(names), key=lambda n: (("flash" not in n), n))
        except Exception as e:  # noqa: BLE001
            raise GeminiError(friendly_error(e, self._key)) from None

    def test_connection(self) -> Tuple[List[str], str]:
        """Teste la clé (liste des modèles) puis un mini-appel sur le modèle choisi."""
        try:
            models = self.list_models()
            reply = self.generate("Réponds uniquement par le mot : OK", temperature=0, max_retries=0)
            self.status = "connecté"
            self.last_error = ""
            return models, reply.strip()[:40]
        except GeminiError as e:
            self.status = "erreur"
            self.last_error = str(e)
            raise

    def _config(self, system: Optional[str], temperature: Optional[float],
                json_schema: Optional[dict], json_mode: bool):
        from google.genai import types
        kw: Dict[str, Any] = {}
        if system:
            kw["system_instruction"] = system
        kw["temperature"] = self.temperature if temperature is None else temperature
        if json_schema is not None or json_mode:
            kw["response_mime_type"] = "application/json"
        if json_schema is not None:
            kw["response_json_schema"] = json_schema
        return types.GenerateContentConfig(**kw)

    def _call_with_retry(self, fn: Callable[[], Any], max_retries: int = 2) -> Any:
        delays = [3, 8, 15]
        switched = False
        attempt = 0
        while True:
            try:
                return fn()
            except GeminiError:
                raise
            except Exception as e:  # noqa: BLE001
                code = getattr(e, "code", None)
                low = str(e).lower()
                # Repli automatique vers v1beta si un champ n'est pas reconnu par l'API v1
                if (not switched and self.api_version == "auto" and code == 400
                        and ("unknown name" in low or "invalid json payload" in low)):
                    self.api_version, self._client, switched = "v1beta", None, True
                    continue
                if code in (429, 500, 503, 504) and attempt < max_retries:
                    time.sleep(delays[min(attempt, len(delays) - 1)])
                    attempt += 1
                    continue
                self.last_error = friendly_error(e, self._key)
                raise GeminiError(self.last_error) from None

    def generate(self, contents: Any, system: Optional[str] = None, temperature: Optional[float] = None,
                 json_schema: Optional[dict] = None, json_mode: bool = False,
                 model: Optional[str] = None, max_retries: int = 2) -> str:
        def _do():
            client = self._get_client()
            resp = client.models.generate_content(
                model=model or self.model, contents=contents,
                config=self._config(system, temperature, json_schema, json_mode))
            text = getattr(resp, "text", None)
            if not text:
                fb = getattr(resp, "prompt_feedback", None)
                if fb and getattr(fb, "block_reason", None):
                    raise GeminiError(f"Requête bloquée par Gemini ({fb.block_reason}).")
                raise GeminiError("Gemini a renvoyé une réponse vide.")
            return text
        out = self._call_with_retry(_do, max_retries)
        if self.status != "connecté":
            self.status = "connecté"
        return out

    def stream(self, contents: Any, system: Optional[str], on_chunk: Callable[[str], None],
               cancel: Optional[threading.Event] = None, temperature: Optional[float] = None) -> str:
        """Génération en streaming ; on_chunk est appelé pour chaque fragment de texte."""
        parts: List[str] = []

        def _do():
            client = self._get_client()
            for chunk in client.models.generate_content_stream(
                    model=self.model, contents=contents,
                    config=self._config(system, temperature, None, False)):
                if cancel is not None and cancel.is_set():
                    break
                t = getattr(chunk, "text", None)
                if t:
                    parts.append(t)
                    on_chunk(t)
            return "".join(parts)

        def _guarded():
            if parts:     # pas de nouvelle tentative si un début de réponse a déjà été affiché
                raise GeminiError("La connexion a été interrompue pendant la réponse.")
            return _do()
        out = self._call_with_retry(_guarded, 1)
        if not out and not (cancel is not None and cancel.is_set()):
            raise GeminiError("Gemini a renvoyé une réponse vide.")
        self.status = "connecté"
        return out

    def media_part(self, data: bytes, mime: str):
        from google.genai import types
        return types.Part.from_bytes(data=data, mime_type=mime)

    def text_part(self, text: str):
        from google.genai import types
        return types.Part.from_text(text=text)

    def content(self, role: str, parts: list):
        from google.genai import types
        return types.Content(role=role, parts=parts)


# ===========================================================================
# BASE DOCUMENTAIRE ET OUTIL DE RECHERCHE (Q6, Q10, Q17)
# ===========================================================================
@dataclass
class Passage:
    doc: str
    section: str
    texte: str
    version: str = "?"
    date: str = "?"
    statut: str = "valide"
    tokens: List[str] = field(default_factory=list)
    title_tokens: List[str] = field(default_factory=list)

    @property
    def obsolete(self) -> bool:
        return "obsol" in normalize_text(self.statut)


def passages_from_doc(doc: Dict[str, str]) -> List[Passage]:
    """Découpe un document Markdown/texte en passages (une section ## = un passage)."""
    text = doc.get("contenu", "")
    nom = doc.get("nom", "document")
    out: List[Passage] = []
    section, buf = "Introduction", []

    def flush():
        body = "\n".join(buf).strip()
        if body and not body.startswith("[DOCUMENT DE DÉMONSTRATION"):
            out.append(Passage(nom, section, body, doc.get("version", "?"), doc.get("date", "?"),
                               doc.get("statut", "valide"), tokenize(section + " " + body), tokenize(section)))

    for line in text.splitlines():
        m = re.match(r"^\s{0,3}#{1,3}\s+(.*)", line)
        if m:
            flush()
            section, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    flush()
    # Documents sans titres : découpage en blocs de ~1200 caractères
    final: List[Passage] = []
    for p in out:
        if len(p.texte) <= 1500:
            final.append(p)
            continue
        paras, cur, n = re.split(r"\n\s*\n", p.texte), "", 1
        for para in paras:
            if len(cur) + len(para) > 1200 and cur:
                final.append(Passage(p.doc, f"{p.section} (partie {n})", cur.strip(), p.version, p.date,
                                     p.statut, tokenize(p.section + " " + cur), p.title_tokens))
                cur, n = "", n + 1
            cur += para + "\n\n"
        if cur.strip():
            final.append(Passage(p.doc, f"{p.section} (partie {n})", cur.strip(), p.version, p.date,
                                 p.statut, tokenize(p.section + " " + cur), p.title_tokens))
    return final


class KnowledgeBase:
    """Index lexical pondéré IDF ; c'est l'« outil de recherche dans les fichiers » de l'agent."""

    def __init__(self, docs: List[Dict[str, str]]):
        self.docs = docs
        self.passages: List[Passage] = []
        for d in docs:
            self.passages.extend(passages_from_doc(d))
        n = max(1, len(self.passages))
        df: Dict[str, int] = {}
        for p in self.passages:
            for t in set(p.tokens):
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}

    def score(self, q_tokens: List[str], p: Passage) -> float:
        ptoks, title = set(p.tokens), set(p.title_tokens)
        s = 0.0
        for t in set(q_tokens):
            if t in ptoks:
                s += self.idf.get(t, 0.5) * (1.5 if t in title else 1.0)
        if p.obsolete:
            s *= 0.5      # pénalité des versions obsolètes (Q8)
        return round(s, 3)

    def search(self, query: str, k: int = 4, rel_threshold: float = 0.35) -> List[Tuple[float, Passage]]:
        q = tokenize(query)
        scored = [(self.score(q, p), p) for p in self.passages]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(key=lambda x: x[0], reverse=True)
        if not scored:
            return []
        top = scored[0][0]
        return [(s, p) for s, p in scored[:k] if s >= rel_threshold * top]

    def full_context(self) -> str:
        return "\n\n".join(format_passage(p) for p in self.passages)


def format_passage(p: Passage, score: Optional[float] = None) -> str:
    sc = f" | score: {score}" if score is not None else ""
    return (f"[document: {p.doc} | section: {p.section} | version: {p.version} | date: {p.date} | "
            f"statut: {p.statut}{sc}]\n{p.texte}")


def format_passages(results: List[Tuple[float, Passage]]) -> str:
    if not results:
        return "(aucun passage pertinent trouvé dans la base documentaire)"
    return "\n\n".join(format_passage(p, s) for s, p in results)


# ===========================================================================
# AGENT DU TP 7 (implémentation exécutable des exercices 1 à 6)
# ===========================================================================
LogFn = Callable[[str], None]


class AgentTP7:
    """Agent « Assistant pédagogique – Master IA » piloté par Gemini."""

    def __init__(self, service: GeminiService,
                 extra_docs: Optional[Callable[[], List[Dict[str, str]]]] = None) -> None:
        self.service = service
        self.extra_docs = extra_docs or (lambda: [])
        self.prompt_version = "final"     # "v1" ou "final"
        self.context_mode = "filtre"      # "filtre" ou "complet"
        self.use_demo = True

    # -- configuration ------------------------------------------------------
    def system_prompt(self, version: Optional[str] = None) -> str:
        return SYSTEM_PROMPT_V1 if (version or self.prompt_version) == "v1" else SYSTEM_PROMPT_FINAL

    def kb(self) -> KnowledgeBase:
        docs = list(DEMO_DOCS) if self.use_demo else []
        docs += self.extra_docs()
        return KnowledgeBase(docs)

    def build_context(self, question: str, mode: Optional[str] = None) -> Tuple[str, List[Tuple[float, Passage]]]:
        kb = self.kb()
        if not kb.passages:
            return "(base documentaire vide)", []
        if (mode or self.context_mode) == "complet":
            return kb.full_context(), [(0.0, p) for p in kb.passages]
        res = kb.search(question, k=4)
        return format_passages(res), res

    # -- réponse simple (Ex. 1, 2, 6) ----------------------------------------
    def answer(self, question: str, log: LogFn, version: Optional[str] = None,
               mode: Optional[str] = None, show_passages: bool = True) -> str:
        ctx, res = self.build_context(question, mode)
        if show_passages:
            if (mode or self.context_mode) == "complet":
                log(f"*Contexte : mode complet — {len(res)} passages, {len(ctx)} caractères.*")
            else:
                lignes = [f"- `{p.doc}` — {p.section} (score {s})" for s, p in res] or ["- aucun passage"]
                log(f"*Passages récupérés ({len(ctx)} caractères) :*\n" + "\n".join(lignes))
        prompt = f"CONTEXTE DOCUMENTAIRE :\n{ctx}\n\nQUESTION DE L'ÉTUDIANT :\n{question}"
        return self.service.generate(prompt, system=self.system_prompt(version), temperature=0.2)

    def ex1_tests(self, log: LogFn) -> None:
        tests = [("Réponse dans le cours", "Qu'est-ce que le Few-Shot et quand l'utiliser ?"),
                 ("Hors périmètre", "Quelle équipe a gagné la dernière Coupe du monde de football ?"),
                 ("Question ambiguë", "Il faut rendre quoi et quand ?")]
        for i, (typ, q) in enumerate(tests, 1):
            log(f"### Test {i} — {typ}\n**Question :** {q}")
            log(self.answer(q, log))

    def q7_questions(self, log: LogFn) -> None:
        qs = ["Quelles sont les modalités d'évaluation du module ?", "Qu'est-ce que le Prompt Chaining ?",
              "Où a lieu la séance du TP 7 ?", "Que faire en cas d'absence à une séance de TP ?"]
        for i, q in enumerate(qs, 1):
            log(f"### Question {i}\n**{q}**")
            log(self.answer(q, log))

    def compare_context_modes(self, question: str, log: LogFn) -> None:
        for mode, label in (("complet", "AVANT — tous les documents"), ("filtre", "APRÈS — passages utiles seulement")):
            log(f"### {label}")
            log(self.answer(question, log, mode=mode))

    def search_tool(self, query: str, log: LogFn) -> None:
        res = self.kb().search(query, k=6, rel_threshold=0.0)
        if not res:
            log("Aucun résultat pour cette requête.")
            return
        rows = ["| Rang | Document | Section | Version | Statut | Score |", "|---|---|---|---|---|---|"]
        for i, (s, p) in enumerate(res, 1):
            rows.append(f"| {i} | {p.doc} | {p.section} | {p.version} | {p.statut} | {s} |")
        log("\n".join(rows))
        s, p = res[0]
        log(f"**Meilleur passage** (`{p.doc}` — {p.section}) :\n```text\n{p.texte}\n```")

    # -- classification (Ex. 3) ---------------------------------------------
    def classify(self, method: str) -> Dict[int, str]:
        demandes = "\n".join(f"{i}. {q}" for i, (q, _) in enumerate(CLASSIFY_TESTS, 1))
        prompt = (CLASSIFY_ZERO_SHOT.replace("{demandes}", demandes) if method == "zero"
                  else build_few_shot_prompt(demandes))
        raw = self.service.generate(prompt, temperature=0, json_mode=True)
        data = extract_json(raw)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        out: Dict[int, str] = {}
        for item in data:
            try:
                cat = normalize_text(str(item.get("categorie", "?"))).strip()
                out[int(item.get("id"))] = cat
            except Exception:
                continue
        return out

    def compare_classification(self, log: LogFn) -> None:
        log("Même modèle, même température (0), mêmes demandes : seul le prompt change.")
        zero = self.classify("zero")
        few = self.classify("few")
        rows = ["| # | Demande | Attendu | Zero-Shot | Few-Shot |", "|---|---|---|---|---|"]
        oz = of = 0
        for i, (q, exp) in enumerate(CLASSIFY_TESTS, 1):
            z, f = zero.get(i, "?"), few.get(i, "?")
            oz += z == exp
            of += f == exp
            rows.append(f"| {i} | {q} | {exp} | {z} {'✓' if z == exp else '✗'} | {f} {'✓' if f == exp else '✗'} |")
        n = len(CLASSIFY_TESTS)
        log("\n".join(rows))
        log(f"**Exactitude Zero-Shot : {oz}/{n} ({oz / n:.0%}) — Few-Shot : {of}/{n} ({of / n:.0%})**")
        errs = [i for i, (_, e) in enumerate(CLASSIFY_TESTS, 1) if few.get(i) != e]
        if errs:
            log("À ajuster (Q13) : demandes " + ", ".join(map(str, errs)) +
                " → ajouter un exemple proche ou préciser la règle de décision correspondante.")
        else:
            log("Toutes les demandes sont correctement classées en Few-Shot.")

    # -- sortie JSON (Q14, T6) ----------------------------------------------
    def json_answer(self, question: str) -> Tuple[str, bool, List[str]]:
        ctx, _ = self.build_context(question)
        prompt = f"{JSON_INSTRUCTION}\n\nCONTEXTE DOCUMENTAIRE :\n{ctx}\n\nDEMANDE :\n{question}"
        raw = self.service.generate(prompt, system=self.system_prompt(), temperature=0, json_schema=JSON_SCHEMA)
        try:
            data = extract_json(raw)
            missing = [k for k in JSON_KEYS if not isinstance(data, dict) or k not in data]
            return raw, not missing, missing
        except Exception:
            return raw, False, list(JSON_KEYS)

    def json_tests(self, log: LogFn) -> None:
        for i, q in enumerate(JSON_TESTS, 1):
            raw, ok, missing = self.json_answer(q)
            log(f"### Demande {i}\n**{q}**\n```json\n{raw.strip()}\n```")
            log("✓ **JSON valide — toutes les clés présentes**" if ok
                else f"✗ **À corriger** — clés manquantes / JSON invalide : {', '.join(missing)}")

    # -- workflow en prompt chaining (Ex. 4) ---------------------------------
    def run_workflow(self, demande: str, log: LogFn) -> str:
        kb = self.kb()
        log(f"**Demande :** « {demande} »")
        # Étape 1
        p1 = STEP1_ANALYSE_PROMPT.replace("{demande}", demande)
        log(f"### Étape 1 — Analyse et classement\n**Prompt :**\n```text\n{p1.strip()}\n```")
        out1 = self.service.generate(p1, system=self.system_prompt(), temperature=0, json_mode=True)
        try:
            intents = extract_json(out1).get("intentions", [])
        except Exception:
            intents = []
        if not intents:
            intents = [{"id": 1, "intention": demande, "categorie": "autre", "requete": demande}]
        log(f"**Sortie étape 1 :**\n```json\n{json.dumps({'intentions': intents}, ensure_ascii=False, indent=2)}\n```")
        # Étape 2 (outil de recherche, sans LLM)
        log("### Étape 2 — Recherche documentaire (outil search_documents)")
        blocs = []
        for it in intents:
            req = str(it.get("requete") or it.get("intention") or demande)
            res = kb.search(req + " " + str(it.get("intention", "")), k=3)
            log(f"- Intention {it.get('id')} — requête « {req} » → " +
                (", ".join(f"`{p.doc}` / {p.section} ({s})" for s, p in res) or "aucun passage"))
            blocs.append(f"## Intention {it.get('id')} : {it.get('intention')}\n{format_passages(res)}")
        out2 = "\n\n".join(blocs)
        # Étape 3
        p3 = (STEP3_VERIFY_PROMPT.replace("{etape1}", json.dumps({"intentions": intents}, ensure_ascii=False))
              .replace("{etape2}", out2))
        log("### Étape 3 — Vérification\n*Prompt : consignes de vérification + sorties des étapes 1 et 2 "
            f"({len(p3)} caractères).*")
        out3 = self.service.generate(p3, system=self.system_prompt(), temperature=0, json_mode=True)
        try:
            out3_fmt = json.dumps(extract_json(out3), ensure_ascii=False, indent=2)
        except Exception:
            out3_fmt = out3
        log(f"**Sortie étape 3 :**\n```json\n{out3_fmt}\n```")
        # Étape 4
        p4 = STEP4_ANSWER_PROMPT.replace("{demande}", demande).replace("{etape3}", out3_fmt)
        log("### Étape 4 — Réponse finale et sources")
        final = self.service.generate(p4, system=self.system_prompt(), temperature=0.2)
        log(final)
        return final

    # -- mémoire (Ex. 5) -----------------------------------------------------
    def memory_test(self, log: LogFn) -> None:
        sysp = self.system_prompt()
        hist: List[Any] = []

        def ask(msg: str) -> str:
            hist.append(self.service.content("user", [self.service.text_part(msg)]))
            rep = self.service.generate(hist, system=sysp, temperature=0.3)
            hist.append(self.service.content("model", [self.service.text_part(rep)]))
            return rep

        log("## Q20 — Même conversation")
        for i, m in enumerate(MEMORY_SCRIPT, 1):
            log(f"**Étudiant ({i}) :** {m}")
            r = ask(m)
            log(r)
            if i == 2:
                ok = "orion" in normalize_text(r)
                log("✓ Le nom du groupe est réutilisé." if ok else "✗ Le nom du groupe n'est pas réutilisé.")
        log("## Q21 — Résumé de session (5 éléments)")
        resume = ask(MEMORY_SUMMARY_REQUEST)
        log(resume)
        n = len(re.findall(r"^\s*(?:\d+[\.\)]|[-*•])\s+", resume, flags=re.M))
        log(f"Éléments détectés : {n} → " + ("✓ conforme" if n == 5 else "à vérifier (attendu : 5)"))
        log("## Q22 — Nouvelle conversation avec le résumé seul")
        r = self.service.generate(MEMORY_RESUME_REQUEST.replace("{resume}", resume), system=sysp, temperature=0.3)
        log(r)
        log("✓ Reprise réussie sans l'historique." if "orion" in normalize_text(r)
            else "✗ Le groupe n'a pas été retrouvé à partir du résumé.")
        log("## Q23 — Contexte bruité et filtrage")
        r = self.service.generate(FILTER_CONTEXT_REQUEST, system=sysp, temperature=0.2)
        log(r)
        retenu = normalize_text(r.split("Réponse")[0] if "Réponse" in r else r)
        bruit = [w for w in ("cafeteria", "parking", "carte d'etudiant") if w in retenu]
        log("✓ Aucun élément hors sujet retenu." if not bruit
            else "✗ Éléments hors sujet retenus : " + ", ".join(bruit))

    # -- série finale de tests (Ex. 6) ----------------------------------------
    def run_final_tests(self, log: LogFn, version: Optional[str] = None,
                        only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        version = version or self.prompt_version
        results = []
        log(f"*Prompt système : {'v1 (initial)' if version == 'v1' else 'final'} — modèle : {self.service.model}*")
        for t in FINAL_TESTS:
            if only and t["id"] not in only:
                continue
            try:
                if t.get("check", {}).get("json"):
                    old = self.prompt_version
                    self.prompt_version = version
                    try:
                        ans, _, _ = self.json_answer(t["question"])
                    finally:
                        self.prompt_version = old
                else:
                    ans = self.answer(t["question"], lambda _m: None, version=version)
                ok, why = check_test(t, ans)
            except GeminiError as e:
                ans, ok, why = f"(erreur : {e})", False, "Erreur API"
            results.append({**t, "obtenu": ans, "reussi": ok, "motif": why})
            log(f"### {t['id']} — {t['type']} : {'✓ réussi' if ok else '✗ à corriger'}\n"
                f"**Question :** {t['question']}\n\n**Attendu :** {t['attendu']}\n\n**Obtenu :**\n\n{ans}\n\n"
                f"*Critère : {why}*")
        log(results_table(results))
        return results

    def compare_versions(self, log: LogFn) -> None:
        log("## Série avec le prompt v1 (initial)")
        r1 = self.run_final_tests(lambda _m: None, version="v1")
        log("## Série avec le prompt final")
        r2 = self.run_final_tests(lambda _m: None, version="final")
        rows = ["| Test | Type | Prompt v1 | Prompt final |", "|---|---|---|---|"]
        for a, b in zip(r1, r2):
            rows.append(f"| {a['id']} | {a['type']} | {'réussi' if a['reussi'] else 'à corriger'} | "
                        f"{'réussi' if b['reussi'] else 'à corriger'} |")
        log("\n".join(rows))
        for a, b in zip(r1, r2):
            if not a["reussi"] or not b["reussi"]:
                log(f"**{a['id']}** — v1 : {a['motif']} / final : {b['motif']}\n\n> v1 : "
                    + a["obtenu"][:400].replace("\n", " ") + "…\n\n> final : "
                    + b["obtenu"][:400].replace("\n", " ") + "…")


def results_table(results: List[Dict[str, Any]]) -> str:
    rows = ["| Test | Type | Résultat attendu | Résultat obtenu (extrait) | Statut |", "|---|---|---|---|---|"]
    for r in results:
        extrait = re.sub(r"\s+", " ", r["obtenu"]).replace("|", "/")[:140]
        rows.append(f"| {r['id']} | {r['type']} | {r['attendu']} | {extrait}… | "
                    f"{'réussi' if r['reussi'] else 'à corriger'} |")
    ok = sum(r["reussi"] for r in results)
    return "\n".join(rows) + f"\n\n**Bilan : {ok}/{len(results)} tests réussis.**"

# ===========================================================================
# CONFIGURATION ET STOCKAGE DE LA CLÉ
# ===========================================================================
class ConfigStore:
    """Préférences (modèle, version d'API...) + stockage optionnel de la clé.

    La clé n'est mémorisée que si l'utilisateur coche « Mémoriser ». On utilise alors le
    trousseau du système (module keyring) s'il est installé ; sinon un fichier
    ~/.tp_correction_studio/secret.json avec des permissions restreintes (0600).
    """

    def __init__(self) -> None:
        self.data: Dict[str, Any] = {"model": DEFAULT_MODEL, "api_version": "auto", "temperature": 0.7,
                                     "remember_key": False}
        try:
            if CONFIG_FILE.exists():
                self.data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass

    def save(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _keyring():
        try:
            import keyring  # type: ignore
            keyring.get_keyring()
            return keyring
        except Exception:
            return None

    def key_backend(self) -> str:
        return "trousseau système (keyring)" if self._keyring() else "fichier local protégé (0600)"

    def load_key(self) -> Optional[str]:
        env = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if env:
            return env.strip()
        if not self.data.get("remember_key"):
            return None
        kr = self._keyring()
        if kr:
            try:
                k = kr.get_password(KEYRING_SERVICE, KEYRING_USER)
                if k:
                    return k
            except Exception:
                pass
        try:
            if SECRET_FILE.exists():
                return json.loads(SECRET_FILE.read_text(encoding="utf-8")).get("key")
        except Exception:
            return None
        return None

    def store_key(self, key: Optional[str]) -> str:
        """Mémorise (ou oublie si key=None) la clé. Renvoie le support utilisé."""
        self.forget_key()
        if not key:
            return "aucun"
        kr = self._keyring()
        if kr:
            try:
                kr.set_password(KEYRING_SERVICE, KEYRING_USER, key)
                return "trousseau système"
            except Exception:
                pass
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        SECRET_FILE.write_text(json.dumps({"key": key}), encoding="utf-8")
        try:
            os.chmod(SECRET_FILE, 0o600)
        except Exception:
            pass
        return "fichier local protégé"

    def forget_key(self) -> None:
        kr = self._keyring()
        if kr:
            try:
                kr.delete_password(KEYRING_SERVICE, KEYRING_USER)
            except Exception:
                pass
        try:
            if SECRET_FILE.exists():
                SECRET_FILE.unlink()
        except Exception:
            pass


# ===========================================================================
# GESTION DES DOCUMENTS (PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG)
# ===========================================================================
@dataclass
class Document:
    name: str
    path: str
    ext: str
    kind: str
    size: int
    text: str = ""
    mime: str = "application/octet-stream"
    data: Optional[bytes] = None          # conservé pour images / PDF scannés (analyse multimodale)
    needs_vision: bool = False
    note: str = ""
    active: bool = True                   # utilisable comme contexte du chatbot
    in_kb: bool = False                   # ajouté à la base de connaissances de l'agent (Q6)
    added: str = field(default_factory=lambda: datetime.now().strftime("%d/%m %H:%M"))

    @property
    def size_label(self) -> str:
        s = float(self.size)
        for u in ("o", "Ko", "Mo"):
            if s < 1024 or u == "Mo":
                return f"{s:.0f} {u}" if u == "o" else f"{s:.1f} {u}"
            s /= 1024
        return f"{s:.1f} Mo"

    def as_kb_doc(self) -> Dict[str, str]:
        return {"nom": self.name, "type": self.kind, "version": "importé", "date": self.added,
                "statut": "valide", "contenu": self.text}


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _rows_to_text(rows: List[List[Any]], max_rows: int = 1000) -> str:
    out = []
    for i, r in enumerate(rows):
        if i >= max_rows:
            out.append(f"... ({len(rows) - max_rows} lignes supplémentaires non affichées)")
            break
        out.append(" | ".join("" if c is None else str(c) for c in r))
    return "\n".join(out)


def load_document(path_str: str) -> Document:
    """Charge un fichier et en extrait le texte. Lève ValueError avec un message clair."""
    path = Path(path_str)
    if not path.exists():
        raise ValueError(f"Fichier introuvable : {path}")
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXT:
        raise ValueError(f"Format non pris en charge : « {ext or 'sans extension'} ». Formats acceptés : "
                         + ", ".join(sorted({e.strip('.').upper() for e in SUPPORTED_EXT})))
    size = path.stat().st_size
    if size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"Fichier trop volumineux ({size / 1048576:.1f} Mo). Limite : {MAX_FILE_SIZE_MB} Mo.")
    if size == 0:
        raise ValueError("Le fichier est vide.")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    doc = Document(path.name, str(path), ext, SUPPORTED_EXT[ext], size, mime=mime)
    try:
        if ext in (".txt", ".md", ".markdown", ".py"):
            doc.text = _read_text_file(path)
        elif ext == ".json":
            raw = _read_text_file(path)
            try:
                doc.text = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
            except json.JSONDecodeError as e:
                doc.text, doc.note = raw, f"JSON invalide (ligne {e.lineno}) : contenu brut conservé."
        elif ext == ".csv":
            raw = _read_text_file(path)
            try:
                dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.reader(io.StringIO(raw), dialect))
            ncol = max((len(r) for r in rows), default=0)
            doc.text = f"CSV : {len(rows)} lignes × {ncol} colonnes\n" + _rows_to_text(rows)
        elif ext == ".xlsx":
            try:
                import openpyxl
            except ImportError:
                raise ValueError("Lecture XLSX impossible : installez openpyxl (pip install openpyxl).")
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            parts = []
            for ws in wb.worksheets:
                rows = [list(r) for r in ws.iter_rows(values_only=True, max_row=1001)]
                parts.append(f"## Feuille « {ws.title} »\n" + _rows_to_text(rows))
            wb.close()
            doc.text = "\n\n".join(parts)
        elif ext == ".docx":
            try:
                import docx  # python-docx
            except ImportError:
                raise ValueError("Lecture DOCX impossible : installez python-docx (pip install python-docx).")
            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs if p.text.strip()]
            for t in d.tables:
                for row in t.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
            doc.text = "\n".join(parts)
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                raise ValueError("Lecture PDF impossible : installez pypdf (pip install pypdf).")
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    raise ValueError("PDF protégé par mot de passe : impossible de le lire.")
            pages = []
            for i, pg in enumerate(reader.pages, 1):
                try:
                    pages.append(f"--- Page {i} ---\n{pg.extract_text() or ''}")
                except Exception:
                    pages.append(f"--- Page {i} --- (illisible)")
            doc.text = "\n".join(pages)
            useful = len(re.sub(r"--- Page \d+ ---|\s", "", doc.text))
            if useful < 40 * max(1, len(reader.pages)):
                doc.needs_vision, doc.data, doc.mime = True, path.read_bytes(), "application/pdf"
                doc.note = "PDF scanné ou peu de texte : utilisez « OCR Gemini » pour l'analyser."
        elif ext in (".jpg", ".jpeg", ".png"):
            doc.data, doc.needs_vision = path.read_bytes(), True
            doc.mime = "image/png" if ext == ".png" else "image/jpeg"
            doc.note = "Image : analyse possible via « OCR Gemini » ou en la joignant au chatbot."
    except ValueError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"Erreur de lecture de {path.name} : {type(e).__name__} — {e}")
    if len(doc.text) > MAX_DOC_CHARS:
        doc.text = doc.text[:MAX_DOC_CHARS]
        doc.note = (doc.note + " " if doc.note else "") + f"Texte tronqué à {MAX_DOC_CHARS:,} caractères."
    if not doc.text.strip() and not doc.needs_vision:
        doc.note = "Aucun texte exploitable trouvé dans ce fichier."
    return doc


OCR_PROMPT = ("Extrais fidèlement TOUT le texte visible de ce document (OCR), dans l'ordre de lecture, en "
              "conservant les titres, listes et tableaux en Markdown. Décris brièvement entre crochets les "
              "figures ou schémas importants. N'invente rien.")


def ocr_document(service: GeminiService, doc: Document) -> str:
    if not doc.data:
        raise GeminiError("Ce document ne contient pas de données image/PDF à analyser.")
    parts = [service.media_part(doc.data, doc.mime), service.text_part(OCR_PROMPT)]
    return service.generate([service.content("user", parts)], temperature=0)


# ===========================================================================
# CHATBOT GÉNÉRALISTE : instruction système et contexte complémentaire
# ===========================================================================
CHAT_SYSTEM_BASE = f"""Tu es un assistant IA GÉNÉRALISTE, intégré à l'application de {STUDENT_NAME}, étudiant(e) de Master.
Tu réponds à TOUTES sortes de questions, sur n'importe quel sujet : culture générale, sciences, mathématiques,
logique, programmation et débogage, IA et Machine Learning, rédaction, correction, reformulation, traduction,
rapports, idées, plans, conseils… Tu n'es PAS limité au TP ni aux documents.

Règles :
- Réponds dans la langue utilisée par l'utilisateur (français par défaut).
- Adapte le niveau de détail à la demande (simple ou approfondi).
- Mise en forme Markdown lisible : titres (##), listes, **gras**, tableaux simples, blocs de code ```langage.
- Formules : notation LaTeX entre $...$ ou $$...$$, ou notation lisible en texte.
- Si tu ne sais pas ou si une information est incertaine, dis-le honnêtement.
- Le contexte ci-dessous (énoncé de TP, documents importés) est COMPLÉMENTAIRE : utilise-le seulement si la
  question s'y rapporte ; sinon ignore-le et réponds normalement à la question posée.
"""


def build_chat_system(enonce: Optional[str], docs: List[Document]) -> str:
    sysp = CHAT_SYSTEM_BASE + f"\nDate du jour : {datetime.now():%d/%m/%Y}.\n"
    if enonce:
        sysp += "\n=== CONTEXTE COMPLÉMENTAIRE : énoncé du TP courant ===\n" + enonce[:25_000] + "\n"
    budget = CHAT_CONTEXT_BUDGET
    names_vision = []
    for d in docs:
        if not d.active:
            continue
        if d.text.strip() and budget > 500:
            chunk = d.text[:budget]
            budget -= len(chunk)
            sysp += f"\n=== CONTEXTE COMPLÉMENTAIRE : document « {d.name} » ({d.kind}) ===\n{chunk}\n"
        elif d.needs_vision:
            names_vision.append(d.name)
    if names_vision:
        sysp += ("\nDocuments visuels disponibles (non transcrits) : " + ", ".join(names_vision) +
                 ". Si l'utilisateur en parle, suggère de les joindre avec le bouton « Joindre » ou de lancer l'OCR.\n")
    return sysp


# ===========================================================================
# CORRECTION D'UN AUTRE TP (mode « générique »)
# ===========================================================================
GENERIC_CORRECTION_PROMPT = """Tu es un enseignant expert. Voici l'énoncé complet d'un TP.
1. Identifie le numéro, le titre, la matière, les objectifs et la liste des questions (si disponibles).
2. Fournis une correction COMPLÈTE de toutes les questions et sous-questions, dans l'ordre original.
3. Pour chaque question : méthode étape par étape, calculs/formules, algorithmes ou code commenté si
   nécessaire, résultats et interprétation.
4. N'invente pas les informations manquantes (données, fichiers non fournis) : signale-les clairement
   dans une section « Ambiguïtés et informations manquantes ».
Format Markdown strict : commence par une section « # Informations du TP » puis une section
« # Question N — titre court » par question (niveau de titre 1 pour chaque question). Code dans des blocs
```langage.

ÉNONCÉ :
"""

METADATA_PROMPT = """Extrais les métadonnées de cet énoncé de TP. Réponds en JSON :
{"numero": "...", "titre": "...", "matiere": "...", "objectifs": ["..."], "nb_questions": 0}
Mets "non précisé" si l'information est absente. ÉNONCÉ :
"""


def split_markdown_sections(md: str) -> List[Dict[str, str]]:
    """Découpe une correction Markdown (titres de niveau 1) en éléments navigables."""
    items, cur_title, buf = [], None, []
    for line in md.splitlines():
        m = re.match(r"^#\s+(.+)", line)
        if m:
            if cur_title is not None or "".join(buf).strip():
                items.append((cur_title or "Introduction", "\n".join(buf)))
            cur_title, buf = m.group(1).strip(), [line]
        else:
            buf.append(line)
    if cur_title is not None or "".join(buf).strip():
        items.append((cur_title or "Introduction", "\n".join(buf)))
    out = []
    for i, (t, c) in enumerate(items, 1):
        mq = re.match(r"(?i)(?:question|exercice|q)\s*(\d+)", t)
        out.append({"id": f"Q{mq.group(1)}" if mq else f"S{i}", "exercice": "Correction générée",
                    "titre": t[:70], "contenu": c})
    return out


# ===========================================================================
# EXPORTS : TXT, MARKDOWN, PDF, SCRIPT PYTHON
# ===========================================================================
def markdown_to_plain(md: str) -> str:
    out = []
    for line in md.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            title = m.group(2).strip()
            out.append("")
            out.append(title.upper() if len(m.group(1)) == 1 else title)
            out.append(("=" if len(m.group(1)) == 1 else "-") * min(len(title), 80))
            continue
        if line.strip().startswith("```"):
            continue
        if re.match(r"^\|?\s*-{3,}", line.strip()):
            continue
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"(?<!\*)\*(?!\s)(.+?)\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        out.append(line)
    return "\n".join(out).strip() + "\n"


def export_text(md: str, path: str) -> None:
    Path(path).write_text(markdown_to_plain(md), encoding="utf-8")


def export_markdown(md: str, path: str) -> None:
    Path(path).write_text(md, encoding="utf-8")


def _find_ttf() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    candidates = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consola.ttf"),
        ("/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/System/Library/Fonts/Supplemental/Courier New.ttf"),
    ]
    for reg, bold, mono in candidates:
        if Path(reg).exists():
            return reg, bold if Path(bold).exists() else reg, mono if Path(mono).exists() else None
    return None, None, None


def export_pdf(md: str, path: str, title: str = "Correction") -> None:
    """Export PDF via reportlab (titres, listes, tableaux et blocs de code)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                        TableStyle)
    except ImportError:
        raise ValueError("Export PDF impossible : installez reportlab (pip install reportlab).")
    font, bold, mono = "Helvetica", "Helvetica-Bold", "Courier"
    reg, bld, mn = _find_ttf()
    if reg:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont("UFont", reg))
            pdfmetrics.registerFont(TTFont("UFont-Bold", bld))
            font, bold = "UFont", "UFont-Bold"
            if mn:
                pdfmetrics.registerFont(TTFont("UMono", mn))
                mono = "UMono"
        except Exception:
            font, bold, mono = "Helvetica", "Helvetica-Bold", "Courier"
    unicode_ok = font != "Helvetica"

    def clean(s: str) -> str:
        if not unicode_ok:
            s = s.encode("latin-1", "replace").decode("latin-1")
        return "".join(ch for ch in s if ord(ch) <= 0xFFFF)

    def inline(s: str) -> str:
        s = clean(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        s = re.sub(r"\*\*(.+?)\*\*", rf'<font name="{bold}">\1</font>', s)
        s = re.sub(r"`([^`]+)`", rf'<font name="{mono}" color="#5b3fd6">\1</font>', s)
        s = re.sub(r"(?<![\*\w])\*(?!\s)([^*]+?)\*", r"<i>\1</i>", s)
        return s

    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName=font, fontSize=10, leading=14)
    h = {1: ParagraphStyle("h1", parent=base, fontName=bold, fontSize=16, leading=20, spaceBefore=12,
                           spaceAfter=6, textColor=colors.HexColor("#3b2a8f")),
         2: ParagraphStyle("h2", parent=base, fontName=bold, fontSize=13, leading=17, spaceBefore=10,
                           spaceAfter=4, textColor=colors.HexColor("#4c37b5")),
         3: ParagraphStyle("h3", parent=base, fontName=bold, fontSize=11, leading=15, spaceBefore=6)}
    bullet = ParagraphStyle("bl", parent=base, leftIndent=14, bulletIndent=4)
    code = ParagraphStyle("c", parent=base, fontName=mono, fontSize=8, leading=10,
                          backColor=colors.HexColor("#f2f0fa"), borderPadding=5, leftIndent=4)
    cell = ParagraphStyle("cell", parent=base, fontSize=8, leading=10)
    titre = ParagraphStyle("t", parent=h[1], fontSize=20, alignment=TA_CENTER, leading=24)

    story: List[Any] = [Paragraph(inline(title), titre),
                        Paragraph(inline(f"{STUDENT_NAME} — {datetime.now():%d/%m/%Y}"),
                                  ParagraphStyle("s", parent=base, alignment=TA_CENTER)), Spacer(1, 12)]
    lines = md.splitlines()
    i = 0
    width = A4[0] - 4 * cm
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        if st.startswith("```"):
            j, buf = i + 1, []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(clean(lines[j]))
                j += 1
            story.append(Preformatted("\n".join(buf), code))
            story.append(Spacer(1, 6))
            i = j + 1
            continue
        if st.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = lines[i].strip().strip("|")
                if not re.match(r"^\s*:?-{2,}", r):
                    rows.append([Paragraph(inline(c.strip()), cell) for c in r.split("|")])
                i += 1
            if rows:
                ncol = max(len(r) for r in rows)
                rows = [r + [Paragraph("", cell)] * (ncol - len(r)) for r in rows]
                t = Table(rows, colWidths=[width / ncol] * ncol, repeatRows=1)
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b9b2dd")),
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7e2fb")),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(t)
                story.append(Spacer(1, 6))
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", st)
        if m:
            story.append(Paragraph(inline(m.group(2)), h[min(3, len(m.group(1)))]))
        elif re.match(r"^[-*•]\s+", st):
            story.append(Paragraph(inline(re.sub(r"^[-*•]\s+", "", st)), bullet, bulletText="•"))
        elif re.match(r"^\d+[\.\)]\s+", st):
            num = re.match(r"^(\d+)", st).group(1)
            story.append(Paragraph(inline(re.sub(r"^\d+[\.\)]\s+", "", st)), bullet, bulletText=f"{num}."))
        elif st == "---":
            story.append(Spacer(1, 8))
        elif st.startswith(">"):
            story.append(Paragraph("<i>" + inline(st.lstrip("> ")) + "</i>", bullet))
        elif st:
            para = [st]
            while i + 1 < len(lines):
                nx = lines[i + 1].strip()
                if not nx or re.match(r"^(#{1,6}\s|[-*•]\s|\d+[\.\)]\s|\||```|>|---)", nx):
                    break
                para.append(nx)
                i += 1
            story.append(Paragraph(inline(" ".join(para)), base))
        else:
            story.append(Spacer(1, 4))
        i += 1

    def footer(canvas, docx_):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(2 * cm, 1.2 * cm, clean(f"{title[:80]} — {STUDENT_NAME}"))
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {docx_.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title=clean(title), author=STUDENT_NAME)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# --- Export du script Python exécutable de l'agent ---------------------------
_EXPORT_CONSTANTS = [
    "STUDENT_NAME", "DEFAULT_MODEL", "DEFAULT_MODELS", "DEMO_NOTICE", "DEMO_DOCS", "AGENT_NAME",
    "AGENT_DESCRIPTION", "AGENT_MISSION", "SYSTEM_PROMPT_V1", "SYSTEM_PROMPT_FINAL", "ESCALATION_CONTACTS",
    "CATEGORIES", "CLASSIFY_ZERO_SHOT", "FEW_SHOT_EXAMPLES", "CLASSIFY_FEW_SHOT_RULES", "CLASSIFY_TESTS",
    "JSON_KEYS", "JSON_SCHEMA", "JSON_INSTRUCTION", "JSON_TESTS", "WORKFLOW_DEFAULT_REQUEST",
    "STEP1_ANALYSE_PROMPT", "STEP3_VERIFY_PROMPT", "STEP4_ANSWER_PROMPT", "WORKFLOW_SCENARIOS",
    "MEMORY_SCRIPT", "MEMORY_SUMMARY_REQUEST", "MEMORY_RESUME_REQUEST", "FILTER_CONTEXT_REQUEST",
    "FINAL_TESTS", "STOPWORDS",
]
_EXPORT_OBJECTS = [
    "build_few_shot_prompt", "strip_accents", "normalize_text", "tokenize", "redact_secrets", "extract_json",
    "check_test", "GeminiError", "friendly_error", "GeminiService", "Passage", "passages_from_doc",
    "KnowledgeBase", "format_passage", "format_passages", "AgentTP7", "results_table",
]

_CLI_MAIN = r'''

def _print(md: str) -> None:
    print(md + "\n")


def main() -> None:
    import argparse
    p = argparse.ArgumentParser(description="Agent du TP 7 — Assistant pédagogique – Master IA (Gemini)")
    p.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    p.add_argument("--prompt", choices=["v1", "final"], default="final")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ask", help="Poser une question à l'agent")
    g.add_argument("--workflow", nargs="?", const=WORKFLOW_DEFAULT_REQUEST, help="Workflow en prompt chaining")
    g.add_argument("--classify", action="store_true", help="Comparer Zero-Shot et Few-Shot")
    g.add_argument("--json", action="store_true", help="Tester la sortie JSON")
    g.add_argument("--memory", action="store_true", help="Tester la mémoire (Ex. 5)")
    g.add_argument("--tests", action="store_true", help="Série finale de tests (Ex. 6)")
    g.add_argument("--search", help="Tester l'outil de recherche documentaire")
    a = p.parse_args()
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key and not a.search:
        sys.exit("Définissez la variable d'environnement GEMINI_API_KEY avec votre clé Gemini.")
    svc = GeminiService()
    svc.configure(key, a.model)
    agent = AgentTP7(svc)
    agent.prompt_version = a.prompt
    try:
        if a.search:
            agent.search_tool(a.search, _print)
        elif a.workflow:
            agent.run_workflow(a.workflow, _print)
        elif a.classify:
            agent.compare_classification(_print)
        elif a.json:
            agent.json_tests(_print)
        elif a.memory:
            agent.memory_test(_print)
        elif a.tests:
            agent.run_final_tests(_print)
        else:
            q = a.ask or input("Votre question : ")
            _print(agent.answer(q, _print))
    except GeminiError as e:
        sys.exit(f"Erreur : {e}")


if __name__ == "__main__":
    main()
'''


def build_agent_script() -> str:
    """Génère le code source autonome de l'agent (réutilise le code de cette application)."""
    import inspect
    g = globals()
    head = (f'#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""TP7_agent_cli.py — Agent « {AGENT_NAME} »\n'
            f"Généré par TP7-correction.py ({STUDENT_NAME}) le {datetime.now():%d/%m/%Y %H:%M}.\n\n"
            "Installation : pip install google-genai\n"
            "Clé : export GEMINI_API_KEY=...   (Windows : set GEMINI_API_KEY=...)\n"
            "Exemples :\n  python TP7_agent_cli.py --ask \"Quelles sont les modalités d'évaluation ?\"\n"
            "  python TP7_agent_cli.py --workflow\n  python TP7_agent_cli.py --tests\n"
            "  python TP7_agent_cli.py --classify | --json | --memory | --search \"salle TP 7\"\n\"\"\"\n"
            "from __future__ import annotations\n\nimport json\nimport math\nimport os\nimport re\nimport sys\n"
            "import threading\nimport time\nimport unicodedata\nfrom dataclasses import dataclass, field\n"
            "from typing import Any, Callable, Dict, List, Optional, Tuple\n\n")
    consts = "\n".join(f"{n} = {g[n]!r}" for n in _EXPORT_CONSTANTS)
    consts += "\n_KEY_PATTERN = re.compile(r\"AIza[0-9A-Za-z_\\-]{20,}\")\nLogFn = Callable[[str], None]\n"
    objs = "\n\n".join(inspect.getsource(g[n]) for n in _EXPORT_OBJECTS)
    return head + consts + "\n\n" + objs + _CLI_MAIN


def export_agent_script(path: str) -> None:
    Path(path).write_text(build_agent_script(), encoding="utf-8")

# ===========================================================================
# INTERFACE GRAPHIQUE (CustomTkinter) — thème, widgets réutilisables
# ===========================================================================
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import tkinter.font as tkfont
    import customtkinter as ctk
    GUI_AVAILABLE = True
    GUI_IMPORT_ERROR = ""
except Exception as _e:  # noqa: BLE001  (permet --selftest sans interface graphique)
    GUI_AVAILABLE = False
    GUI_IMPORT_ERROR = f"{type(_e).__name__}: {_e}"
    ctk = None  # type: ignore

C = {
    "bg": "#0c0f16", "side": "#11151f", "card": "#171c28", "card2": "#1d2333", "hover": "#252c40",
    "border": "#2a3247", "accent": "#7c5cff", "accent_h": "#6a48f0", "accent_soft": "#2a2350",
    "cyan": "#22d3ee", "ok": "#22c55e", "warn": "#f5a524", "err": "#f04f5f", "text": "#e8eaf2",
    "muted": "#8e97ab", "code_bg": "#0a0d13", "code_fg": "#d6deeb", "user_bg": "#1c2236",
}

FONT_UI = "Helvetica"
FONT_MONO = "Courier"


def pick_fonts(root) -> None:
    """Choisit des polices lisibles disponibles sur le système."""
    global FONT_UI, FONT_MONO
    try:
        fams = set(tkfont.families(root))
    except Exception:
        return
    for f in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial"):
        if f in fams:
            FONT_UI = f
            break
    for f in ("Cascadia Code", "Consolas", "JetBrains Mono", "SF Mono", "Menlo", "Ubuntu Mono",
              "DejaVu Sans Mono", "Courier New"):
        if f in fams:
            FONT_MONO = f
            break


def F(size: int = 13, weight: str = "normal"):
    return ctk.CTkFont(family=FONT_UI, size=size, weight=weight)


def tk_safe(s: str) -> str:
    """Tk (surtout sous Linux) gère mal les émojis hors BMP : on les remplace."""
    if IS_LINUX:
        return "".join(ch if ord(ch) <= 0xFFFF else "◆" for ch in s)
    return s


def card(master, **kw):
    kw.setdefault("fg_color", C["card"])
    kw.setdefault("corner_radius", 14)
    kw.setdefault("border_width", 1)
    kw.setdefault("border_color", C["border"])
    return ctk.CTkFrame(master, **kw)


def btn(master, text, command=None, kind="primary", width=None, **kw):
    styles = {
        "primary": dict(fg_color=C["accent"], hover_color=C["accent_h"], text_color="#ffffff"),
        "ghost": dict(fg_color=C["card2"], hover_color=C["hover"], text_color=C["text"],
                      border_width=1, border_color=C["border"]),
        "danger": dict(fg_color="#3a1820", hover_color="#552030", text_color="#ffb3bd",
                       border_width=1, border_color="#5a2633"),
        "success": dict(fg_color="#163a28", hover_color="#1d4d35", text_color="#a7f3c4",
                        border_width=1, border_color="#22573b"),
    }
    opts = dict(styles[kind], corner_radius=9, height=34, font=F(13, "bold" if kind == "primary" else "normal"))
    if width:
        opts["width"] = width
    opts.update(kw)
    return ctk.CTkButton(master, text=text, command=command, **opts)


class MarkdownView(ctk.CTkFrame if GUI_AVAILABLE else object):
    """Zone de texte en lecture seule qui affiche du Markdown (titres, listes, code, tableaux…)."""

    def __init__(self, master, font_size: int = 13, **kw):
        kw.setdefault("fg_color", C["card"])
        kw.setdefault("corner_radius", 14)
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", C["border"])
        super().__init__(master, **kw)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.fs = font_size
        self.text = tk.Text(self, wrap="word", width=20, height=5, bg=C["card"], fg=C["text"], bd=0, highlightthickness=0,
                            padx=22, pady=16, insertbackground=C["text"], selectbackground=C["accent"],
                            font=(FONT_UI, font_size), spacing1=2, spacing3=3, cursor="arrow")
        self.text.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        sb = ctk.CTkScrollbar(self, command=self.text.yview, button_color=C["border"],
                              button_hover_color=C["hover"])
        sb.grid(row=0, column=1, sticky="ns", padx=(0, 3), pady=6)
        self.text.configure(yscrollcommand=sb.set)
        hsb = ctk.CTkScrollbar(self, orientation="horizontal", command=self.text.xview, height=12,
                               button_color=C["border"], button_hover_color=C["hover"])
        hsb.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 3))
        self.text.configure(xscrollcommand=hsb.set)
        self._widgets: List[Any] = []
        self._setup_tags()
        # lecture seule mais sélection/copie possibles
        self.text.bind("<Key>", self._readonly)
        self.text.bind("<Button-3>", self._context_menu)
        self.text.bind("<Button-2>", self._context_menu)

    def _readonly(self, e):
        if (e.state & 0x4) and e.keysym.lower() in ("c", "a"):
            if e.keysym.lower() == "a":
                self.text.tag_add("sel", "1.0", "end")
                return "break"
            return None
        if e.keysym in ("Up", "Down", "Left", "Right", "Prior", "Next", "Home", "End"):
            return None
        return "break"

    def _context_menu(self, e):
        m = tk.Menu(self, tearoff=0, bg=C["card2"], fg=C["text"], activebackground=C["accent"])
        m.add_command(label="Copier la sélection", command=self.copy_selection)
        m.add_command(label="Tout copier", command=lambda: self._to_clip(self.get_text()))
        m.tk_popup(e.x_root, e.y_root)

    def copy_selection(self):
        try:
            self._to_clip(self.text.get("sel.first", "sel.last"))
        except tk.TclError:
            pass

    def _to_clip(self, s: str):
        self.clipboard_clear()
        self.clipboard_append(s)

    def _setup_tags(self):
        fs, t = self.fs, self.text
        t.tag_configure("h1", font=(FONT_UI, fs + 9, "bold"), foreground="#ffffff", spacing1=14, spacing3=8)
        t.tag_configure("h2", font=(FONT_UI, fs + 5, "bold"), foreground="#c9bcff", spacing1=12, spacing3=6)
        t.tag_configure("h3", font=(FONT_UI, fs + 2, "bold"), foreground=C["cyan"], spacing1=8, spacing3=4)
        t.tag_configure("bold", font=(FONT_UI, fs, "bold"), foreground="#ffffff")
        t.tag_configure("italic", font=(FONT_UI, fs, "italic"), foreground="#cfd5e3")
        t.tag_configure("icode", font=(FONT_MONO, fs - 1), foreground="#ffb86b", background="#221d33")
        t.tag_configure("math", font=(FONT_MONO, fs), foreground="#7ee0c3")
        t.tag_configure("code", font=(FONT_MONO, fs - 1), foreground=C["code_fg"], background=C["code_bg"],
                        lmargin1=18, lmargin2=18, rmargin=10, spacing1=0, spacing3=0, wrap="none")
        t.tag_configure("codelang", font=(FONT_MONO, fs - 3), foreground=C["muted"], background=C["code_bg"],
                        lmargin1=18)
        t.tag_configure("table", font=(FONT_MONO, fs - 2), foreground="#d7dbea", lmargin1=8, spacing1=0, spacing3=0,
                        wrap="none")
        t.tag_configure("table_h", font=(FONT_MONO, fs - 2, "bold"), foreground="#c9bcff", lmargin1=8, wrap="none")
        t.tag_configure("bullet", lmargin1=16, lmargin2=34)
        t.tag_configure("quote", lmargin1=20, lmargin2=20, foreground="#b8c0d4", font=(FONT_UI, fs, "italic"))
        t.tag_configure("hr", foreground=C["border"])
        t.tag_configure("muted", foreground=C["muted"], font=(FONT_UI, fs - 1))
        t.tag_configure("user_h", font=(FONT_UI, fs, "bold"), foreground=C["cyan"], spacing1=12)
        t.tag_configure("bot_h", font=(FONT_UI, fs, "bold"), foreground="#b9a6ff", spacing1=12)
        t.tag_configure("user", lmargin1=12, lmargin2=12, background=C["user_bg"], foreground="#eef1fa")
        t.tag_configure("err", foreground="#ff9aa6", font=(FONT_UI, fs, "bold"))
        t.tag_configure("ok", foreground="#86efac", font=(FONT_UI, fs, "bold"))
        t.tag_configure("stream", foreground="#dfe3ee")

    # -- API ----------------------------------------------------------------
    def clear(self):
        for w in self._widgets:
            try:
                w.destroy()
            except Exception:
                pass
        self._widgets.clear()
        self.text.delete("1.0", "end")

    def set_markdown(self, md: str):
        self.clear()
        self.render(md)
        self.text.yview_moveto(0)

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def insert(self, s: str, *tags):
        self.text.insert("end", tk_safe(s), tags)

    def add_widget(self, widget):
        self.text.window_create("end", window=widget, padx=4, pady=4)
        self._widgets.append(widget)

    def see_end(self):
        self.text.see("end")

    def _inline(self, s: str, base: Tuple[str, ...] = ()):
        pat = re.compile(r"(\*\*[^*\n]+?\*\*|__[^_\n]+?__|`[^`\n]+`|\$\$?[^$\n]+?\$\$?|"
                         r"(?<![\w*])\*(?!\s)[^*\n]+?\*(?![\w*])|\[[^\]\n]+\]\([^)\n]+\))")
        pos = 0
        for m in pat.finditer(s):
            if m.start() > pos:
                self.insert(s[pos:m.start()], *base)
            tok = m.group(0)
            if tok.startswith("**") or tok.startswith("__"):
                self.insert(tok[2:-2], *(base + ("bold",)))
            elif tok.startswith("`"):
                self.insert(tok[1:-1], *(base + ("icode",)))
            elif tok.startswith("$"):
                self.insert(tok.strip("$"), *(base + ("math",)))
            elif tok.startswith("["):
                lm = re.match(r"\[([^\]]+)\]\(([^)]+)\)", tok)
                self.insert(f"{lm.group(1)} ({lm.group(2)})", *(base + ("icode",)))
            else:
                self.insert(tok[1:-1], *(base + ("italic",)))
            pos = m.end()
        if pos < len(s):
            self.insert(s[pos:], *base)

    def _table(self, rows: List[List[str]]):
        import textwrap
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]
        clean = [[re.sub(r"\*\*|`", "", c) for c in r] for r in rows]
        avail = max(60, int(self.text.winfo_width() / max(6, self.fs * 0.62)) - 6) if self.text.winfo_width() > 50 else 110
        natural = [max(len(r[i]) for r in clean) for i in range(ncol)]
        widths = natural[:]
        while sum(widths) + 3 * ncol > avail and max(widths) > 8:
            j = widths.index(max(widths))
            widths[j] -= 1
        sep = "─┼─".join("─" * w for w in widths)
        for ri, r in enumerate(clean):
            wrapped = [textwrap.wrap(c, w) or [""] for c, w in zip(r, widths)]
            for li in range(max(len(x) for x in wrapped)):
                line = " │ ".join((x[li] if li < len(x) else "").ljust(w) for x, w in zip(wrapped, widths))
                self.insert(line + "\n", "table_h" if ri == 0 else "table")
            if ri == 0:
                self.insert(sep + "\n", "table")
        self.insert("\n")

    def render(self, md: str):
        lines = md.replace("\r\n", "\n").split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            st = line.strip()
            if st.startswith("```"):
                lang = st[3:].strip()
                buf = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    buf.append(lines[i])
                    i += 1
                i += 1
                self.insert(f" {lang or 'code'}\n", "codelang")
                self.insert("\n".join(buf) + "\n", "code")
                self.insert("\n")
                continue
            if st.startswith("|") and st.count("|") >= 2:
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    r = lines[i].strip().strip("|")
                    if not re.match(r"^\s*:?-{2,}", r):
                        rows.append([c.strip() for c in r.split("|")])
                    i += 1
                self._table(rows)
                continue
            m = re.match(r"^(#{1,6})\s+(.*)", st)
            if m:
                lvl = min(3, len(m.group(1)))
                self.insert(re.sub(r"\*\*", "", m.group(2)) + "\n", f"h{lvl}")
            elif re.match(r"^[-*+•]\s+", st):
                indent = "    " * min(3, (len(line) - len(line.lstrip())) // 2)
                self.insert(f"{indent}  •  ", "bullet")
                self._inline(re.sub(r"^[-*+•]\s+", "", st), ("bullet",))
                self.insert("\n", "bullet")
            elif re.match(r"^\d+[\.\)]\s+", st):
                num = re.match(r"^(\d+)", st).group(1)
                self.insert(f"  {num}. ", "bullet", "bold")
                self._inline(re.sub(r"^\d+[\.\)]\s+", "", st), ("bullet",))
                self.insert("\n", "bullet")
            elif st.startswith(">"):
                self._inline("▎ " + st.lstrip("> "), ("quote",))
                self.insert("\n")
            elif st in ("---", "***", "___"):
                self.insert("─" * 60 + "\n", "hr")
            else:
                self._inline(line)
                self.insert("\n")
            i += 1


class StatusDot(ctk.CTkFrame if GUI_AVAILABLE else object):
    def __init__(self, master, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self.dot = ctk.CTkLabel(self, text="●", font=F(14), text_color=C["muted"], width=14)
        self.dot.pack(side="left")
        self.lbl = ctk.CTkLabel(self, text="", font=F(12), text_color=C["muted"])
        self.lbl.pack(side="left", padx=(4, 0))

    def set(self, text: str, state: str):
        col = {"ok": C["ok"], "warn": C["warn"], "err": C["err"], "idle": C["muted"]}.get(state, C["muted"])
        self.dot.configure(text_color=col)
        self.lbl.configure(text=text, text_color=col if state != "idle" else C["muted"])

# ===========================================================================
# APPLICATION PRINCIPALE
# ===========================================================================
_Base = ctk.CTk if GUI_AVAILABLE else object
_Frame = ctk.CTkFrame if GUI_AVAILABLE else object


class Page(_Frame):
    title = ""
    subtitle = ""

    def __init__(self, app: "App"):
        super().__init__(app.content, fg_color="transparent")
        self.app = app

    def on_show(self):
        pass


# ---------------------------------------------------------------- Dashboard
class DashboardPage(Page):
    title = "Tableau de bord"
    subtitle = "Vue d'ensemble du TP, de l'agent et de l'assistant Gemini"

    def __init__(self, app):
        super().__init__(app)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        sc.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="c")
        self.sc = sc
        # bandeau
        hero = ctk.CTkFrame(sc, fg_color=C["accent_soft"], corner_radius=18, border_width=1, border_color="#3d3380")
        hero.grid(row=0, column=0, columnspan=4, sticky="ew", padx=4, pady=(4, 14))
        hero.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(hero, text=f"Bonjour, {STUDENT_NAME}", font=F(24, "bold"), text_color="#ffffff",
                     anchor="w").grid(row=0, column=0, sticky="w", padx=24, pady=(20, 2))
        self.hero_title = ctk.CTkLabel(hero, text="", font=F(15), text_color="#d9d2ff", anchor="w",
                                       justify="left", wraplength=820)
        self.hero_title.grid(row=1, column=0, sticky="w", padx=24)
        self.hero_sub = ctk.CTkLabel(hero, text="", font=F(12), text_color="#a99ee8", anchor="w")
        self.hero_sub.grid(row=2, column=0, sticky="w", padx=24, pady=(2, 16))
        actions = ctk.CTkFrame(hero, fg_color="transparent")
        actions.grid(row=0, column=1, rowspan=3, padx=20)
        btn(actions, "Voir la correction", lambda: app.show("correction"), width=170).pack(pady=4)
        btn(actions, "Ouvrir le chatbot", lambda: app.show("chat"), kind="ghost", width=170).pack(pady=4)
        # cartes statistiques
        self.stats = {}
        for col, (key, label) in enumerate([("numero", "TP n°"), ("questions", "Questions corrigées"),
                                            ("docs", "Documents importés"), ("api", "API Gemini")]):
            c = card(sc)
            c.grid(row=1, column=col, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(c, text=label.upper(), font=F(11, "bold"), text_color=C["muted"]).pack(
                anchor="w", padx=18, pady=(14, 0))
            v = ctk.CTkLabel(c, text="—", font=F(26, "bold"), text_color="#ffffff")
            v.pack(anchor="w", padx=18, pady=(2, 14))
            self.stats[key] = v
        # infos
        info = card(sc)
        info.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(info, text="Informations du TP", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        self.info_box = ctk.CTkFrame(info, fg_color="transparent")
        self.info_box.pack(fill="x", padx=18, pady=(0, 14))
        obj = card(sc)
        obj.grid(row=2, column=2, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(obj, text="Objectifs", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        self.obj_box = ctk.CTkFrame(obj, fg_color="transparent")
        self.obj_box.pack(fill="x", padx=18, pady=(0, 14))
        # exercices
        ex = card(sc)
        ex.grid(row=3, column=0, columnspan=4, sticky="nsew", padx=4, pady=(0, 10))
        ctk.CTkLabel(ex, text="Exercices — cliquez pour ouvrir la correction", font=F(16, "bold")).pack(
            anchor="w", padx=18, pady=(14, 8))
        self.ex_box = ctk.CTkFrame(ex, fg_color="transparent")
        self.ex_box.pack(fill="x", padx=14, pady=(0, 14))
        # agent
        ag = card(sc)
        ag.grid(row=4, column=0, columnspan=4, sticky="nsew", padx=4, pady=(0, 10))
        ctk.CTkLabel(ag, text=f"Agent : {AGENT_NAME}", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 2))
        ctk.CTkLabel(ag, text=AGENT_MISSION, font=F(13), text_color=C["muted"], wraplength=1000,
                     justify="left").pack(anchor="w", padx=18)
        row = ctk.CTkFrame(ag, fg_color="transparent")
        row.pack(anchor="w", padx=14, pady=12)
        btn(row, "Ouvrir le Labo Agent", lambda: app.show("lab")).pack(side="left", padx=4)
        btn(row, "Consulter l'énoncé", lambda: app.show("enonce"), kind="ghost").pack(side="left", padx=4)
        btn(row, "Configurer Gemini", lambda: app.show("settings"), kind="ghost").pack(side="left", padx=4)

    def on_show(self):
        info = self.app.tp_info
        self.hero_title.configure(text=f"TP {info.get('numero', '?')} — {info.get('titre', '')}")
        self.hero_sub.configure(text=f"{info.get('formation', '')}   ·   {info.get('matiere', '')}   ·   "
                                     f"{info.get('enseignant', '')}")
        self.stats["numero"].configure(text=str(info.get("numero", "?")))
        self.stats["questions"].configure(text=str(info.get("nb_questions", "?")))
        self.stats["docs"].configure(text=str(len(self.app.docs)))
        st = self.app.service.status
        col = {"connecté": C["ok"], "erreur": C["err"], "configuré": C["warn"]}.get(st, C["muted"])
        self.stats["api"].configure(text=st.capitalize(), text_color=col)
        for box in (self.info_box, self.obj_box, self.ex_box):
            for w in box.winfo_children():
                w.destroy()
        for k, lab in (("matiere", "Matière"), ("formation", "Formation"), ("enseignant", "Enseignant"),
                       ("titre", "Titre")):
            r = ctk.CTkFrame(self.info_box, fg_color="transparent")
            r.pack(fill="x", pady=2)
            ctk.CTkLabel(r, text=lab, width=100, anchor="w", font=F(12, "bold"), text_color=C["muted"]).pack(side="left")
            ctk.CTkLabel(r, text=str(info.get(k, "non précisé")), anchor="w", justify="left", wraplength=360,
                         font=F(13)).pack(side="left", fill="x")
        for o in info.get("objectifs", []) or ["non précisé"]:
            ctk.CTkLabel(self.obj_box, text="›  " + o, anchor="w", justify="left", wraplength=440,
                         font=F(13)).pack(fill="x", pady=1)
        exs = info.get("exercices") or []
        for i, (name, titre, qs) in enumerate(exs):
            f = ctk.CTkFrame(self.ex_box, fg_color=C["card2"], corner_radius=12, border_width=1,
                             border_color=C["border"], cursor="hand2")
            f.grid(row=0, column=i, padx=4, sticky="nsew")
            self.ex_box.grid_columnconfigure(i, weight=1, uniform="e")
            labs = [ctk.CTkLabel(f, text=name, font=F(13, "bold"), text_color="#c9bcff"),
                    ctk.CTkLabel(f, text=titre, font=F(12), wraplength=140, justify="center"),
                    ctk.CTkLabel(f, text=qs, font=F(11), text_color=C["muted"])]
            for j, lab in enumerate(labs):
                lab.pack(padx=8, pady=(10 if j == 0 else 0, 10 if j == 2 else 2))
            for w in [f] + labs:
                w.bind("<Button-1>", lambda e, n=name: self.app.pages["correction"].goto_exercise(n))
        if not exs:
            ctk.CTkLabel(self.ex_box, text="Aucun exercice détecté.", text_color=C["muted"]).pack(anchor="w")


# ---------------------------------------------------------------- Énoncé
class EnoncePage(Page):
    title = "Énoncé du TP"
    subtitle = "Sujet original — importez un autre énoncé pour le faire corriger par Gemini"

    def __init__(self, app):
        super().__init__(app)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 10))
        btn(bar, "Importer un autre énoncé", self.import_enonce, kind="ghost").pack(side="left", padx=(0, 6))
        btn(bar, "Revenir au TP 7", self.reset_tp7, kind="ghost").pack(side="left", padx=6)
        self.gen_btn = btn(bar, "Générer la correction avec Gemini", self.generate_correction)
        self.gen_btn.pack(side="left", padx=6)
        btn(bar, "Copier", lambda: app.copy(app.enonce_text), kind="ghost", width=90).pack(side="right")
        self.view = MarkdownView(self)
        self.view.pack(fill="both", expand=True)

    def on_show(self):
        self.view.set_markdown(self.app.enonce_text)

    def reset_tp7(self):
        self.app.set_enonce(ENONCE_TP7, dict(TP_INFO), builtin=True)
        self.on_show()
        self.app.toast("Énoncé du TP 7 rétabli.", "ok")

    def import_enonce(self):
        p = filedialog.askopenfilename(title="Choisir un énoncé de TP", filetypes=[
            ("Énoncés", "*.pdf *.txt *.md *.docx"), ("Tous les fichiers", "*.*")])
        if not p:
            return

        def work():
            d = load_document(p)
            if d.needs_vision:
                if not self.app.service.has_key:
                    raise ValueError("Ce PDF semble scanné : configurez Gemini pour l'analyser par OCR.")
                d.text = ocr_document(self.app.service, d)
            if not d.text.strip():
                raise ValueError("Aucun texte exploitable dans cet énoncé.")
            meta = {"numero": "?", "titre": d.name, "matiere": "non précisé", "objectifs": [],
                    "nb_questions": "?", "formation": "", "enseignant": "", "exercices": []}
            if self.app.service.has_key:
                try:
                    m = extract_json(self.app.service.generate(METADATA_PROMPT + d.text[:20000], temperature=0,
                                                                json_mode=True))
                    if isinstance(m, dict):
                        meta.update({k: v for k, v in m.items() if v})
                except Exception:
                    pass
            return d, meta

        def done(res):
            d, meta = res
            self.app.set_enonce(d.text, meta, builtin=False, filename=d.name)
            self.on_show()
            self.app.toast(f"Énoncé « {d.name} » chargé. Cliquez sur « Générer la correction ».", "ok")

        self.app.run_task(work, done, "Lecture de l'énoncé…")

    def generate_correction(self):
        if not self.app.require_key():
            return
        text = self.app.enonce_text

        def work():
            return self.app.service.generate(GENERIC_CORRECTION_PROMPT + text, temperature=0.3)

        def done(md):
            self.app.generated_items = split_markdown_sections(md)
            self.app.generated_md = md
            self.app.pages["correction"].set_source("gen")
            self.app.show("correction")
            self.app.toast("Correction générée par Gemini. Vérifiez-la avant de l'utiliser.", "ok")

        self.app.run_task(work, done, "Gemini rédige la correction complète… (cela peut prendre une minute)")


# ---------------------------------------------------------------- Correction
class CorrectionPage(Page):
    title = "Correction"
    subtitle = "Correction pédagogique question par question — navigation et exports"

    def __init__(self, app):
        super().__init__(app)
        self.source = "tp7"
        self.index = 0
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        # barre d'outils
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.src = ctk.CTkSegmentedButton(bar, values=["TP 7 (intégrée)", "Générée par Gemini"],
                                          command=self._src_changed, font=F(12), selected_color=C["accent"],
                                          selected_hover_color=C["accent_h"])
        self.src.set("TP 7 (intégrée)")
        self.src.pack(side="left")
        btn(bar, "◀", self.prev, kind="ghost", width=40).pack(side="left", padx=(14, 4))
        btn(bar, "▶", self.next, kind="ghost", width=40).pack(side="left", padx=4)
        btn(bar, "Tout afficher", self.show_all, kind="ghost", width=110).pack(side="left", padx=4)
        btn(bar, "Copier", lambda: app.copy(self.view.get_text()), kind="ghost", width=80).pack(side="left", padx=4)
        self.export_menu = ctk.CTkOptionMenu(bar, values=["Exporter…", "Texte (.txt)", "Markdown (.md)", "PDF (.pdf)",
                                                          "Script Python de l'agent (.py)"],
                                             command=self.export, fg_color=C["accent"], button_color=C["accent_h"],
                                             button_hover_color=C["accent_h"], font=F(13, "bold"), width=200)
        self.export_menu.set("Exporter…")
        self.export_menu.pack(side="right")
        # navigation
        self.nav = ctk.CTkScrollableFrame(self, width=270, fg_color=C["side"], corner_radius=14,
                                          border_width=1, border_color=C["border"])
        self.nav.grid(row=1, column=0, sticky="nsw", padx=(0, 10))
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        self.head = ctk.CTkLabel(right, text="", font=F(13, "bold"), text_color=C["muted"], anchor="w")
        self.head.grid(row=0, column=0, sticky="ew", pady=(0, 6), padx=4)
        self.view = MarkdownView(right)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.nav_buttons: List[Any] = []

    def items(self) -> List[Dict[str, str]]:
        return CORRECTION_ITEMS if self.source == "tp7" else self.app.generated_items

    def _src_changed(self, v):
        self.set_source("tp7" if v.startswith("TP 7") else "gen")

    def set_source(self, s):
        if s == "gen" and not self.app.generated_items:
            self.src.set("TP 7 (intégrée)")
            self.app.toast("Aucune correction générée : importez un énoncé puis cliquez sur « Générer ».", "warn")
            s = "tp7"
        self.source = s
        self.src.set("TP 7 (intégrée)" if s == "tp7" else "Générée par Gemini")
        self.index = 0
        self.build_nav()
        self.select(0)

    def build_nav(self):
        for w in self.nav.winfo_children():
            w.destroy()
        self.nav_buttons = []
        last = None
        for i, it in enumerate(self.items()):
            if it["exercice"] != last:
                last = it["exercice"]
                ctk.CTkLabel(self.nav, text=last.upper(), font=F(11, "bold"), text_color=C["accent"],
                             anchor="w").pack(fill="x", padx=8, pady=(12, 2))
            b = ctk.CTkButton(self.nav, text=f"{it['id']}  ·  {it['titre']}", anchor="w", font=F(12), height=30,
                              fg_color="transparent", hover_color=C["hover"], text_color=C["text"],
                              corner_radius=8, command=lambda k=i: self.select(k))
            b.pack(fill="x", padx=4, pady=1)
            self.nav_buttons.append(b)

    def on_show(self):
        if not self.nav_buttons:
            self.build_nav()
            self.select(self.index)

    def select(self, k):
        items = self.items()
        if not items:
            return
        k = max(0, min(k, len(items) - 1))
        self.index = k
        for i, b in enumerate(self.nav_buttons):
            b.configure(fg_color=C["accent_soft"] if i == k else "transparent")
        it = items[k]
        self.head.configure(text=f"{it['exercice']}   ›   {it['id']} — {it['titre']}   ({k + 1}/{len(items)})")
        self.view.set_markdown(it["contenu"])

    def goto_exercise(self, name):
        self.set_source("tp7")
        self.app.show("correction")
        for i, it in enumerate(CORRECTION_ITEMS):
            if it["exercice"] == name:
                self.select(i)
                return

    def prev(self):
        self.select(self.index - 1)

    def next(self):
        self.select(self.index + 1)

    def show_all(self):
        self.head.configure(text="Correction complète")
        self.view.set_markdown(self.full_markdown())

    def full_markdown(self) -> str:
        if self.source == "tp7":
            return correction_markdown()
        return (f"# Correction générée par Gemini\n\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y}*\n\n"
                "> Correction produite par un modèle d'IA : à relire et vérifier.\n\n" + self.app.generated_md)

    def export(self, choice):
        self.export_menu.set("Exporter…")
        if choice == "Exporter…":
            return
        num = self.app.tp_info.get("numero", "X") if self.source == "gen" else "7"
        base = f"TP{num}-correction"
        if choice.startswith("Script"):
            path = filedialog.asksaveasfilename(defaultextension=".py", initialfile="TP7_agent_cli.py",
                                                filetypes=[("Python", "*.py")])
            if path:
                self.app.safe(lambda: export_agent_script(path), f"Script exporté : {Path(path).name}")
            return
        ext = {"Texte": ".txt", "Markdown": ".md", "PDF": ".pdf"}[choice.split(" ")[0]]
        path = filedialog.asksaveasfilename(defaultextension=ext, initialfile=base + ext,
                                            filetypes=[(choice, "*" + ext)])
        if not path:
            return
        md = self.full_markdown()
        if ext == ".txt":
            self.app.safe(lambda: export_text(md, path), f"Exporté : {Path(path).name}")
        elif ext == ".md":
            self.app.safe(lambda: export_markdown(md, path), f"Exporté : {Path(path).name}")
        else:
            title = f"Correction TP {num}"
            self.app.run_task(lambda: export_pdf(md, path, title),
                              lambda _r: self.app.toast(f"PDF exporté : {Path(path).name}", "ok"), "Création du PDF…")


# ---------------------------------------------------------------- Labo agent
class LabPage(Page):
    title = "Labo Agent"
    subtitle = f"Exécution réelle de l'agent « {AGENT_NAME} » avec Gemini — exercices 1 à 6"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.log_md: List[str] = []
        left = ctk.CTkScrollableFrame(self, width=330, fg_color=C["side"], corner_radius=14,
                                      border_width=1, border_color=C["border"])
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 10))
        agent = app.agent

        def section(t):
            ctk.CTkLabel(left, text=t.upper(), font=F(11, "bold"), text_color=C["accent"], anchor="w").pack(
                fill="x", padx=10, pady=(14, 4))

        def action(t, fn):
            b = btn(left, t, lambda: self.run(t, fn), kind="ghost", anchor="w")
            b.pack(fill="x", padx=8, pady=2)
            return b

        section("Configuration de l'agent")
        ctk.CTkLabel(left, text="Prompt système", font=F(12), text_color=C["muted"], anchor="w").pack(fill="x", padx=10)
        self.pv = ctk.CTkSegmentedButton(left, values=["v1 (initial)", "final"], command=self._pv,
                                         selected_color=C["accent"], selected_hover_color=C["accent_h"])
        self.pv.set("final")
        self.pv.pack(fill="x", padx=8, pady=(2, 6))
        ctk.CTkLabel(left, text="Sélection du contexte (Q10)", font=F(12), text_color=C["muted"], anchor="w").pack(
            fill="x", padx=10)
        self.cm = ctk.CTkSegmentedButton(left, values=["filtré", "complet"], command=self._cm,
                                         selected_color=C["accent"], selected_hover_color=C["accent_h"])
        self.cm.set("filtré")
        self.cm.pack(fill="x", padx=8, pady=(2, 6))
        self.demo_sw = ctk.CTkSwitch(left, text="Documents de démonstration", command=self._demo,
                                     progress_color=C["accent"], font=F(12))
        self.demo_sw.select()
        self.demo_sw.pack(anchor="w", padx=10, pady=4)
        btn(left, "Voir le prompt système", self.show_prompt, kind="ghost").pack(fill="x", padx=8, pady=2)

        section("Exercice 1 – 2")
        action("Q5 · 3 tests (cours / hors périmètre / ambiguë)", agent.ex1_tests)
        action("Q7 · 4 questions, 4 documents", agent.q7_questions)
        action("Q8 · Version obsolète vs à jour",
               lambda log: log(agent.answer("Quelle est la date de remise du compte rendu du TP 7 ?", log)))
        action("Q9 · Information absente",
               lambda log: log(agent.answer("Quel est le nom du logiciel anti-plagiat utilisé ?", log)))
        action("Q10 · Contexte avant / après",
               lambda log: agent.compare_context_modes("Où a lieu la séance du TP 7 ?", log))
        section("Exercice 3")
        action("Q11-13 · Zero-Shot vs Few-Shot", agent.compare_classification)
        action("Q14 · Sortie JSON (3 demandes)", agent.json_tests)
        section("Exercice 4")
        self.scn = ctk.CTkOptionMenu(left, values=list(WORKFLOW_SCENARIOS), fg_color=C["card2"],
                                     button_color=C["border"], font=F(12), dynamic_resizing=False)
        self.scn.pack(fill="x", padx=8, pady=2)
        action("Q15-19 · Lancer le workflow (chaining)",
               lambda log: agent.run_workflow(WORKFLOW_SCENARIOS[self.scn.get()], log))
        self.search_entry = ctk.CTkEntry(left, placeholder_text="Requête (ex. salle séance TP 7)", font=F(12))
        self.search_entry.pack(fill="x", padx=8, pady=(8, 2))
        btn(left, "Q17 · Outil de recherche", self.search, kind="ghost", anchor="w").pack(fill="x", padx=8, pady=2)
        section("Exercice 5")
        action("Q20-23 · Test mémoire et contexte", agent.memory_test)
        section("Exercice 6")
        action("Q24-25 · Série finale de 6 tests", lambda log: agent.run_final_tests(log))
        action("Q26 · Comparer prompt v1 / final", agent.compare_versions)
        section("Question libre à l'agent")
        self.q_entry = ctk.CTkTextbox(left, height=70, font=F(12), fg_color=C["card2"], border_width=1,
                                      border_color=C["border"])
        self.q_entry.pack(fill="x", padx=8, pady=2)
        btn(left, "Demander à l'agent", self.ask).pack(fill="x", padx=8, pady=(4, 14))
        # journal
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(bar, text="Journal d'exécution", font=F(13, "bold"),
                     text_color=C["muted"]).pack(side="left")
        btn(bar, "Exporter (.md)", self.export_log, kind="ghost", width=120).pack(side="right", padx=3)
        btn(bar, "Copier", lambda: app.copy("\n\n".join(self.log_md)), kind="ghost", width=80).pack(side="right", padx=3)
        btn(bar, "Effacer", self.clear_log, kind="ghost", width=80).pack(side="right", padx=3)
        self.view = MarkdownView(right, font_size=12)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.clear_log()

    def _pv(self, v):
        self.app.agent.prompt_version = "v1" if v.startswith("v1") else "final"

    def _cm(self, v):
        self.app.agent.context_mode = "complet" if v == "complet" else "filtre"

    def _demo(self):
        self.app.agent.use_demo = bool(self.demo_sw.get())

    def clear_log(self):
        self.log_md = []
        self.view.clear()
        self.view.render("## Labo Agent\nChoisissez une action à gauche. Chaque action appelle réellement Gemini "
                         "(aucune réponse simulée) et consigne ici les prompts, résultats intermédiaires et réponses.\n\n"
                         "> Les documents de démonstration sont fictifs : cochez « Base agent » sur vos propres "
                         "documents (section Documents) pour les ajouter à la base de connaissances.")

    def append(self, md: str):
        self.log_md.append(md)
        self.view.render(md + "\n")
        self.view.see_end()

    def show_prompt(self):
        sp = self.app.agent.system_prompt()
        self.append(f"## Prompt système ({self.app.agent.prompt_version})\n```text\n{sp}\n```")

    def run(self, label, fn):
        if not self.app.require_key():
            return
        self.append(f"---\n# {label}\n*{datetime.now():%H:%M:%S} — modèle {self.app.service.model} — prompt "
                    f"{self.app.agent.prompt_version} — contexte {self.app.agent.context_mode}*")

        def log(md):
            self.app.post(lambda m=md: self.append(m))

        self.app.run_task(lambda: fn(log), lambda _r: self.append("*✓ Terminé.*"), f"{label}…",
                          on_error=lambda e: self.append(f"**Erreur :** {e}"))

    def search(self):
        q = self.search_entry.get().strip() or "salle séance TP 7"
        self.append(f"---\n# Q17 · Outil de recherche — « {q} »")
        self.app.agent.search_tool(q, self.append)

    def ask(self):
        q = self.q_entry.get("1.0", "end").strip()
        if not q:
            self.app.toast("Saisissez une question.", "warn")
            return
        agent = self.app.agent
        self.run(f"Question libre : {q[:60]}", lambda log: log(agent.answer(q, log)))

    def export_log(self):
        if not self.log_md:
            self.app.toast("Le journal est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="TP7-journal-agent.md",
                                         filetypes=[("Markdown", "*.md"), ("PDF", "*.pdf"), ("Texte", "*.txt")])
        if not p:
            return
        md = f"# Journal du Labo Agent — TP 7\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + \
             "\n\n".join(self.log_md)
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Journal du Labo Agent — TP 7"),
                              lambda _r: self.app.toast("Journal exporté en PDF.", "ok"), "Création du PDF…")
        elif p.lower().endswith(".txt"):
            self.app.safe(lambda: export_text(md, p), "Journal exporté.")
        else:
            self.app.safe(lambda: export_markdown(md, p), "Journal exporté.")


# ---------------------------------------------------------------- Chatbot
class ChatPage(Page):
    title = "Chatbot IA"
    subtitle = "Assistant Gemini généraliste — posez n'importe quelle question, en lien ou non avec le TP"

    SUGGESTIONS = [
        "Explique simplement la descente de gradient",
        "Écris une fonction Python qui détecte un palindrome",
        "Traduis en anglais : « Le rapport est prêt »",
        "Quelle est la différence entre RAG et fine-tuning ?",
        "Donne-moi un plan de rapport pour le TP 7",
        "Pourquoi le ciel est-il bleu ?",
    ]

    def __init__(self, app):
        super().__init__(app)
        self.history: List[Dict[str, Any]] = []
        self.attach: Optional[Document] = None
        self.cancel = threading.Event()
        self.streaming = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        btn(bar, "＋ Nouvelle conversation", self.new_chat, width=190).pack(side="left")
        self.ctx_enonce = ctk.CTkSwitch(bar, text="Contexte : énoncé", progress_color=C["accent"], font=F(12))
        self.ctx_enonce.pack(side="left", padx=(16, 6))
        self.ctx_docs = ctk.CTkSwitch(bar, text="Contexte : documents", progress_color=C["accent"], font=F(12))
        self.ctx_docs.pack(side="left", padx=6)
        btn(bar, "Exporter", self.export_chat, kind="ghost", width=90).pack(side="right", padx=3)
        btn(bar, "Copier tout", lambda: app.copy(self.transcript_md()), kind="ghost", width=100).pack(side="right", padx=3)
        self.view = MarkdownView(self)
        self.view.grid(row=1, column=0, sticky="nsew")
        # zone de saisie
        inp = card(self)
        inp.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        inp.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(inp, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(8, 0))
        self.attach_menu = ctk.CTkOptionMenu(top, values=["Joindre un document…"], command=self._attach,
                                             fg_color=C["card2"], button_color=C["border"], font=F(12), width=220,
                                             dynamic_resizing=False)
        self.attach_menu.set("Joindre un document…")
        self.attach_menu.pack(side="left")
        self.attach_lbl = ctk.CTkLabel(top, text="", font=F(12), text_color=C["cyan"])
        self.attach_lbl.pack(side="left", padx=8)
        self.typing = ctk.CTkLabel(top, text="", font=F(12, "bold"), text_color="#b9a6ff")
        self.typing.pack(side="right")
        self.entry = ctk.CTkTextbox(inp, height=76, font=F(14), fg_color=C["card2"], border_width=1,
                                    border_color=C["border"], wrap="word")
        self.entry.grid(row=1, column=0, sticky="ew", padx=(12, 8), pady=10)
        self.entry.bind("<Return>", self._enter)
        self.send_btn = btn(inp, "Envoyer", self.send_message, width=110, height=40)
        self.send_btn.grid(row=1, column=1, padx=(0, 6))
        self.stop_btn = btn(inp, "Stop", self.stop, kind="danger", width=70, height=40, state="disabled")
        self.stop_btn.grid(row=1, column=2, padx=(0, 12))
        ctk.CTkLabel(inp, text="Entrée : envoyer  ·  Maj+Entrée : nouvelle ligne", font=F(11),
                     text_color=C["muted"]).grid(row=2, column=0, sticky="w", padx=14, pady=(0, 8))
        self._welcome()

    def on_show(self):
        names = ["Joindre un document…", "Aucune pièce jointe"] + [d.name for d in self.app.docs]
        self.attach_menu.configure(values=names)
        self.entry.focus_set()

    def _welcome(self):
        self.view.clear()
        self.view.render(f"## Assistant Gemini — bonjour {STUDENT_NAME.split()[0]} !\n"
                         "Je suis un assistant **généraliste** : sciences, code, mathématiques, rédaction, traduction, "
                         "culture générale… et bien sûr votre TP si vous le souhaitez. Activez « Contexte : énoncé » "
                         "ou « Contexte : documents » pour que j'en tienne compte.\n\n**Suggestions :**")
        sug = ctk.CTkFrame(self.view.text, fg_color="transparent")
        for i, s in enumerate(self.SUGGESTIONS):
            ctk.CTkButton(sug, text=s, font=F(12), fg_color=C["card2"], hover_color=C["hover"], border_width=1,
                          border_color=C["border"], text_color=C["text"], corner_radius=16, height=30,
                          command=lambda t=s: self._suggest(t)).grid(row=i // 3, column=i % 3, padx=4, pady=4, sticky="ew")
        self.view.insert("\n")
        self.view.add_widget(sug)
        self.view.insert("\n")

    def _suggest(self, t):
        self.entry.delete("1.0", "end")
        self.entry.insert("1.0", t)
        self.send_message()

    def _enter(self, e):
        if e.state & 0x1:  # Maj enfoncée
            return None
        self.send_message()
        return "break"

    def _attach(self, choice):
        if choice.startswith("Joindre"):
            return
        if choice == "Aucune pièce jointe":
            self.attach = None
            self.attach_lbl.configure(text="")
        else:
            self.attach = next((d for d in self.app.docs if d.name == choice), None)
            if self.attach:
                self.attach_lbl.configure(text=f"Pièce jointe : {self.attach.name}")
        self.attach_menu.set("Joindre un document…")

    def new_chat(self):
        if self.streaming:
            self.stop()
        self.history = []
        self.attach = None
        self.attach_lbl.configure(text="")
        self._welcome()
        self.app.toast("Nouvelle conversation démarrée.", "ok")

    def transcript_md(self) -> str:
        return "\n\n".join(("### Vous\n" if h["role"] == "user" else "### Gemini\n") + h["text"] for h in self.history)

    def export_chat(self):
        if not self.history:
            self.app.toast("La conversation est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="conversation-gemini.md",
                                         filetypes=[("Markdown", "*.md"), ("Texte", "*.txt"), ("PDF", "*.pdf")])
        if not p:
            return
        md = f"# Conversation avec Gemini\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + self.transcript_md()
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Conversation Gemini"),
                              lambda _r: self.app.toast("Conversation exportée.", "ok"), "Création du PDF…")
        elif p.lower().endswith(".txt"):
            self.app.safe(lambda: export_text(md, p), "Conversation exportée.")
        else:
            self.app.safe(lambda: export_markdown(md, p), "Conversation exportée.")

    def _contents(self):
        svc = self.app.service
        out = []
        for h in self.history:
            parts = []
            for d in h.get("attachments", []):
                if d.needs_vision and d.data and not d.text.strip():
                    parts.append(svc.media_part(d.data, d.mime))
                else:
                    parts.append(svc.text_part(f"[Document joint : {d.name}]\n{d.text[:MAX_DOC_CHARS]}"))
            parts.append(svc.text_part(h["text"]))
            out.append(svc.content(h["role"], parts))
        return out

    def send_message(self):
        if self.streaming:
            return
        msg = self.entry.get("1.0", "end").strip()
        if not msg:
            return
        if not self.app.require_key():
            return
        if not self.history:
            self.view.clear()
        self.entry.delete("1.0", "end")
        att = [self.attach] if self.attach else []
        self.attach = None
        self.attach_lbl.configure(text="")
        self.history.append({"role": "user", "text": msg, "attachments": att})
        v = self.view
        v.insert("\n" + "Vous" + (f"   (pièce jointe : {att[0].name})" if att else "") + "\n", "user_h")
        v.insert(msg + "\n", "user")
        v.insert("\nGemini\n", "bot_h")
        v.text.mark_set("stream_start", "end-1c")
        v.text.mark_gravity("stream_start", "left")
        v.see_end()
        system = build_chat_system(self.app.enonce_text if self.ctx_enonce.get() else None,
                                   self.app.docs if self.ctx_docs.get() else [])
        contents = self._contents()
        self.cancel.clear()
        self.streaming = True
        self.send_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._anim(0)
        svc = self.app.service

        def on_chunk(t):
            self.app.post(lambda s=t: (v.insert(s, "stream"), v.see_end()))

        def work():
            return svc.stream(contents, system, on_chunk, self.cancel, temperature=svc.temperature)

        self.app.run_task(work, self._done, None, on_error=self._fail, show_busy=False)

    def _anim(self, n):
        if not self.streaming:
            self.typing.configure(text="")
            return
        self.typing.configure(text="Gemini rédige" + "." * (n % 4))
        self.after(350, lambda: self._anim(n + 1))

    def _finish(self):
        self.streaming = False
        self.send_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _done(self, text):
        self._finish()
        v = self.view
        if self.cancel.is_set():
            text = (text or "") + "\n\n*(réponse interrompue)*"
        self.history.append({"role": "model", "text": text})
        v.text.delete("stream_start", "end")
        v.insert("\n")
        v.render(text)
        b = ctk.CTkButton(v.text, text="Copier la réponse", width=130, height=26, font=F(11),
                          fg_color=C["card2"], hover_color=C["hover"], border_width=1, border_color=C["border"],
                          text_color=C["text"], command=lambda t=text: self.app.copy(t))
        v.add_widget(b)
        v.insert("\n")
        v.see_end()

    def _fail(self, err):
        self._finish()
        # on retire le dernier message utilisateur de l'historique pour permettre de réessayer
        if self.history and self.history[-1]["role"] == "user":
            last = self.history.pop()
            self.entry.insert("1.0", last["text"])
        self.view.insert(f"\n⚠ {err}\n", "err")
        self.view.see_end()

    def stop(self):
        self.cancel.set()


# ---------------------------------------------------------------- Documents
class DocsPage(Page):
    title = "Documents"
    subtitle = "Importez PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG — utilisables par le chatbot et l'agent"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(0, weight=3, uniform="d")
        self.grid_columnconfigure(1, weight=2, uniform="d")
        self.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        btn(bar, "＋ Importer des fichiers", self.import_files, width=200).pack(side="left")
        btn(bar, "Tout supprimer", self.delete_all, kind="danger", width=130).pack(side="left", padx=8)
        self.count = ctk.CTkLabel(bar, text="", font=F(12), text_color=C["muted"])
        self.count.pack(side="right")
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["side"], corner_radius=14, border_width=1,
                                           border_color=C["border"])
        self.list.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self.list.grid_columnconfigure(0, weight=1)
        right = card(self)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        self.prev_title = ctk.CTkLabel(right, text="Aperçu", font=F(14, "bold"), anchor="w")
        self.prev_title.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        self.preview = MarkdownView(right, font_size=12, border_width=0)
        self.preview.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.img_label = ctk.CTkLabel(right, text="")
        self._img_ref = None

    def on_show(self):
        self.refresh()

    def refresh(self):
        for w in self.list.winfo_children():
            w.destroy()
        docs = self.app.docs
        self.count.configure(text=f"{len(docs)} document(s) — max {MAX_FILE_SIZE_MB} Mo par fichier")
        if not docs:
            ctk.CTkLabel(self.list, text="Aucun document importé.\nCliquez sur « Importer des fichiers ».",
                         font=F(13), text_color=C["muted"]).grid(row=0, column=0, pady=40)
            return
        for i, d in enumerate(docs):
            row = ctk.CTkFrame(self.list, fg_color=C["card"], corner_radius=12, border_width=1,
                               border_color=C["border"])
            row.grid(row=i, column=0, sticky="ew", padx=6, pady=4)
            row.grid_columnconfigure(1, weight=1)
            badge = ctk.CTkLabel(row, text=d.ext.strip(".").upper()[:4], width=46, height=46, corner_radius=10,
                                 fg_color=C["accent_soft"], text_color="#cbbfff", font=F(11, "bold"))
            badge.grid(row=0, column=0, rowspan=2, padx=10, pady=10)
            ctk.CTkLabel(row, text=d.name, font=F(13, "bold"), anchor="w").grid(row=0, column=1, sticky="ew", pady=(10, 0))
            info = f"{d.kind} · {d.size_label} · {len(d.text):,} caractères · ajouté {d.added}"
            if d.note:
                info += f"\n{d.note}"
            ctk.CTkLabel(row, text=info, font=F(11), text_color=C["warn"] if d.note else C["muted"], anchor="w",
                         justify="left", wraplength=300).grid(row=1, column=1, sticky="ew", pady=(0, 10))
            acts = ctk.CTkFrame(row, fg_color="transparent")
            acts.grid(row=0, column=2, rowspan=2, padx=8)
            sw1 = ctk.CTkSwitch(acts, text="Chat", width=70, font=F(11), progress_color=C["accent"],
                                command=lambda dd=d, s=None: None)
            sw1.configure(command=lambda dd=d, s=sw1: setattr(dd, "active", bool(s.get())))
            sw1.select() if d.active else sw1.deselect()
            sw1.grid(row=0, column=0, padx=2)
            sw2 = ctk.CTkSwitch(acts, text="Base agent", width=100, font=F(11), progress_color=C["cyan"])
            sw2.configure(command=lambda dd=d, s=sw2: self._kb(dd, s))
            sw2.select() if d.in_kb else sw2.deselect()
            sw2.grid(row=0, column=1, padx=2)
            b = ctk.CTkFrame(acts, fg_color="transparent")
            b.grid(row=1, column=0, columnspan=2, pady=(4, 0))
            btn(b, "Voir", lambda dd=d: self.show(dd), kind="ghost", width=56, height=28).pack(side="left", padx=2)
            if d.needs_vision:
                btn(b, "OCR Gemini", lambda dd=d: self.ocr(dd), kind="success", width=96, height=28).pack(side="left", padx=2)
            btn(b, "Supprimer", lambda dd=d: self.delete(dd), kind="danger", width=84, height=28).pack(side="left", padx=2)

    def _kb(self, d, s):
        if s.get() and not d.text.strip():
            s.deselect()
            self.app.toast("Ce document n'a pas de texte : lancez d'abord l'OCR Gemini.", "warn")
            return
        d.in_kb = bool(s.get())
        self.app.toast(f"« {d.name} » {'ajouté à' if d.in_kb else 'retiré de'} la base de l'agent.", "ok")

    def import_files(self):
        paths = filedialog.askopenfilenames(title="Importer des documents", filetypes=[
            ("Documents pris en charge", " ".join("*" + e for e in SUPPORTED_EXT)), ("Tous les fichiers", "*.*")])
        if not paths:
            return

        def work():
            ok, errs = [], []
            for p in paths:
                try:
                    ok.append(load_document(p))
                except ValueError as e:
                    errs.append(f"{Path(p).name} : {e}")
            return ok, errs

        def done(res):
            ok, errs = res
            existing = {d.path for d in self.app.docs}
            for d in ok:
                if d.path in existing:
                    self.app.docs = [x for x in self.app.docs if x.path != d.path]
                self.app.docs.append(d)
            self.refresh()
            if ok:
                self.show(ok[-1])
                self.app.toast(f"{len(ok)} document(s) importé(s).", "ok")
            if errs:
                messagebox.showwarning("Import partiel", "Certains fichiers n'ont pas pu être importés :\n\n" +
                                       "\n".join(errs))

        self.app.run_task(work, done, "Lecture des documents…")

    def show(self, d: Document):
        self.prev_title.configure(text=f"Aperçu — {d.name}")
        self.img_label.grid_forget()
        if d.ext in (".png", ".jpg", ".jpeg") and d.data:
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(d.data))
                im.thumbnail((520, 340))
                self._img_ref = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                self.img_label.configure(image=self._img_ref, text="")
                self.img_label.grid(row=2, column=0, pady=8)
            except Exception:
                pass
        body = d.text.strip() or "*(aucun texte extrait — utilisez « OCR Gemini » pour analyser ce document)*"
        if d.ext in (".py", ".json", ".csv") or d.ext == ".xlsx":
            lang = {".py": "python", ".json": "json"}.get(d.ext, "text")
            body = f"```{lang}\n{d.text[:40000]}\n```"
        elif len(body) > 40000:
            body = body[:40000] + "\n\n*(aperçu limité aux 40 000 premiers caractères)*"
        self.preview.set_markdown(body)

    def ocr(self, d: Document):
        if not self.app.require_key():
            return

        def done(text):
            d.text = text
            d.note = "Texte extrait par Gemini (OCR / analyse multimodale)."
            self.refresh()
            self.show(d)
            self.app.toast("Analyse Gemini terminée.", "ok")

        self.app.run_task(lambda: ocr_document(self.app.service, d), done, f"Analyse de {d.name} par Gemini…")

    def delete(self, d: Document):
        if messagebox.askyesno("Supprimer", f"Retirer « {d.name} » de l'application ?\n(le fichier sur le disque "
                                            "n'est pas supprimé)"):
            self.app.docs = [x for x in self.app.docs if x is not d]
            self.preview.clear()
            self.img_label.grid_forget()
            self.refresh()

    def delete_all(self):
        if self.app.docs and messagebox.askyesno("Tout supprimer", "Retirer tous les documents importés ?"):
            self.app.docs = []
            self.preview.clear()
            self.img_label.grid_forget()
            self.refresh()


# ---------------------------------------------------------------- Paramètres
class SettingsPage(Page):
    title = "Paramètres Gemini"
    subtitle = "Clé API, modèle et connexion — la clé reste masquée et n'est jamais écrite dans le code"

    def __init__(self, app):
        super().__init__(app)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        sc.grid_columnconfigure((0, 1), weight=1, uniform="s")
        k = card(sc)
        k.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(k, text="Clé API Gemini", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(k, text="Obtenez une clé gratuite sur aistudio.google.com → « Get API key ».",
                     font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        r = ctk.CTkFrame(k, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(12, 4))
        self.key = ctk.CTkEntry(r, show="•", placeholder_text="AIza…", font=F(13), height=38)
        self.key.pack(side="left", fill="x", expand=True)
        self.key.bind("<Return>", lambda e: self.apply())
        self.eye = btn(r, "Afficher", self.toggle, kind="ghost", width=86, height=38)
        self.eye.pack(side="left", padx=(6, 0))
        self.remember = ctk.CTkCheckBox(k, text="Mémoriser la clé sur cet ordinateur", font=F(12),
                                        fg_color=C["accent"], hover_color=C["accent_h"])
        self.remember.pack(anchor="w", padx=20, pady=6)
        self.backend = ctk.CTkLabel(k, text="", font=F(11), text_color=C["muted"], justify="left", wraplength=440)
        self.backend.pack(anchor="w", padx=20)
        rb = ctk.CTkFrame(k, fg_color="transparent")
        rb.pack(fill="x", padx=20, pady=12)
        btn(rb, "Enregistrer", self.apply, width=120).pack(side="left")
        btn(rb, "Tester la connexion", self.test, kind="success", width=160).pack(side="left", padx=8)
        btn(rb, "Oublier la clé", self.forget, kind="danger", width=120).pack(side="left")
        self.status_dot = StatusDot(k)
        self.status_dot.pack(anchor="w", padx=20, pady=(0, 6))
        self.current = ctk.CTkLabel(k, text="", font=F(12), text_color=C["muted"])
        self.current.pack(anchor="w", padx=20, pady=(0, 16))
        # modèle
        m = card(sc)
        m.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(m, text="Modèle et génération", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 8))
        ctk.CTkLabel(m, text="Modèle Gemini", font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        rm = ctk.CTkFrame(m, fg_color="transparent")
        rm.pack(fill="x", padx=20, pady=(2, 8))
        self.model = ctk.CTkComboBox(rm, values=DEFAULT_MODELS, font=F(13), height=36, command=self._model)
        self.model.pack(side="left", fill="x", expand=True)
        btn(rm, "Actualiser les modèles", self.refresh_models, kind="ghost", width=170, height=36).pack(side="left", padx=(6, 0))
        ctk.CTkLabel(m, text="Version de l'API", font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        self.apiv = ctk.CTkSegmentedButton(m, values=["auto", "v1", "v1beta"], command=self._apiv,
                                           selected_color=C["accent"], selected_hover_color=C["accent_h"])
        self.apiv.pack(anchor="w", padx=20, pady=(2, 8))
        self.temp_lbl = ctk.CTkLabel(m, text="", font=F(12), text_color=C["muted"])
        self.temp_lbl.pack(anchor="w", padx=20)
        self.temp = ctk.CTkSlider(m, from_=0, to=1.5, number_of_steps=15, command=self._temp,
                                  button_color=C["accent"], progress_color=C["accent"])
        self.temp.pack(fill="x", padx=20, pady=(2, 10))
        ctk.CTkLabel(m, text="Conseil : les modèles « flash » / « flash-lite » sont rapides et adaptés au quota gratuit. "
                             "« auto » utilise la version d'API par défaut du SDK google-genai ; en cas d'erreur 400 "
                             "sur un champ inconnu, l'application bascule automatiquement sur v1beta.",
                     font=F(11), text_color=C["muted"], wraplength=440, justify="left").pack(anchor="w", padx=20, pady=(0, 16))
        # aide
        h = card(sc)
        h.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(h, text="Sécurité et confidentialité", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 6))
        for t in ["La clé est saisie dans un champ masqué ; elle n'apparaît jamais dans le code, les exports ni les "
                  "messages d'erreur (masquage automatique).",
                  "Sans « Mémoriser », la clé reste uniquement en mémoire et disparaît à la fermeture.",
                  "Avec « Mémoriser » : trousseau du système si le module keyring est installé, sinon fichier "
                  f"{SECRET_FILE} aux permissions restreintes (0600). Ce fichier n'est pas chiffré : ne l'activez pas "
                  "sur un ordinateur partagé.",
                  "Vous pouvez aussi définir la variable d'environnement GEMINI_API_KEY avant de lancer l'application.",
                  "Les documents envoyés à Gemini sont traités par Google selon les conditions de l'API Gemini."]:
            ctk.CTkLabel(h, text="›  " + t, font=F(12), text_color=C["text"], wraplength=900, justify="left",
                         anchor="w").pack(fill="x", padx=20, pady=2)
        ctk.CTkLabel(h, text=f"{APP_NAME} v{APP_VERSION} — {STUDENT_NAME}", font=F(11), text_color=C["muted"]).pack(
            anchor="w", padx=20, pady=(8, 16))

    def on_show(self):
        svc, cfg = self.app.service, self.app.cfg
        self.model.set(svc.model)
        self.apiv.set(svc.api_version)
        self.temp.set(svc.temperature)
        self._temp(svc.temperature)
        if cfg.data.get("remember_key"):
            self.remember.select()
        self.backend.configure(text=f"Support de mémorisation : {cfg.key_backend()}")
        self.update_status()

    def update_status(self):
        svc = self.app.service
        st = svc.status
        if st == "connecté":
            self.status_dot.set(f"Connecté — modèle {svc.model}", "ok")
        elif st == "erreur":
            self.status_dot.set("Erreur : " + svc.last_error[:110], "err")
        elif st == "configuré":
            self.status_dot.set("Clé enregistrée — connexion non testée", "warn")
        else:
            self.status_dot.set("Aucune clé configurée", "idle")
        self.current.configure(text=f"Clé active : {svc.masked_key()}")
        self.app.update_api_badge()

    def toggle(self):
        if self.key.cget("show") == "":
            self.key.configure(show="•")
            self.eye.configure(text="Afficher")
        else:
            self.key.configure(show="")
            self.eye.configure(text="Masquer")

    def apply(self, silent=False) -> bool:
        k = self.key.get().strip()
        if k and (len(k) < 20 or " " in k):
            self.app.toast("Format de clé inattendu : vérifiez la copie (aucun espace).", "err")
            return False
        svc, cfg = self.app.service, self.app.cfg
        if k:
            svc.configure(k)
        cfg.data["remember_key"] = bool(self.remember.get())
        where = ""
        if cfg.data["remember_key"] and svc.has_key:
            where = cfg.store_key(svc._key)
        elif not cfg.data["remember_key"]:
            cfg.forget_key()
        cfg.save()
        self.key.delete(0, "end")
        self.key.configure(show="•")
        self.eye.configure(text="Afficher")
        self.update_status()
        if not silent:
            self.app.toast("Clé enregistrée" + (f" ({where})." if where else " pour cette session.")
                           if svc.has_key else "Aucune clé saisie.", "ok" if svc.has_key else "warn")
        return svc.has_key

    def test(self):
        if self.key.get().strip():
            if not self.apply(silent=True):
                return
        if not self.app.service.has_key:
            self.app.toast("Saisissez d'abord une clé API.", "warn")
            return

        def done(res):
            models, reply = res
            if models:
                self.model.configure(values=models)
            self.update_status()
            self.app.toast(f"Connexion réussie ({len(models)} modèles disponibles). Réponse test : {reply}", "ok")

        def fail(e):
            self.update_status()

        self.app.run_task(self.app.service.test_connection, done, "Test de la connexion à Gemini…", on_error=fail)

    def refresh_models(self):
        if not self.app.require_key():
            return

        def done(models):
            if models:
                self.model.configure(values=models)
                if self.app.service.model not in models:
                    self.app.toast("Le modèle actuel n'est pas dans la liste : choisissez-en un.", "warn")
                else:
                    self.app.toast(f"{len(models)} modèles compatibles trouvés.", "ok")

        self.app.run_task(self.app.service.list_models, done, "Récupération des modèles…")

    def forget(self):
        self.app.cfg.forget_key()
        self.app.cfg.data["remember_key"] = False
        self.app.cfg.save()
        self.app.service.configure("")
        self.remember.deselect()
        self.update_status()
        self.app.toast("Clé supprimée de la session et de l'ordinateur.", "ok")

    def _model(self, v):
        v = v.strip()
        if v:
            self.app.service.model = v
            self.app.cfg.data["model"] = v
            self.app.cfg.save()
            self.update_status()

    def _apiv(self, v):
        svc = self.app.service
        svc.api_version, svc._client = v, None
        self.app.cfg.data["api_version"] = v
        self.app.cfg.save()

    def _temp(self, v):
        v = round(float(v), 1)
        self.app.service.temperature = v
        self.app.cfg.data["temperature"] = v
        self.temp_lbl.configure(text=f"Température du chatbot : {v}  (0 = précis, 1+ = créatif)")


# ---------------------------------------------------------------- Fenêtre principale
class App(_Base):
    NAV = [("dashboard", "◈  Tableau de bord"), ("enonce", "▤  Énoncé"), ("correction", "✓  Correction"),
           ("lab", "⚗  Labo Agent"), ("chat", "✦  Chatbot IA"), ("docs", "▣  Documents"),
           ("settings", "⚙  Paramètres Gemini")]

    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()
        pick_fonts(self)
        self.title(f"{APP_NAME} — {STUDENT_NAME}")
        self.geometry("1320x840")
        self.minsize(1080, 680)
        self.configure(fg_color=C["bg"])
        self.q: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.cfg = ConfigStore()
        self.service = GeminiService()
        self.service.configure(self.cfg.load_key(), self.cfg.data.get("model"),
                               self.cfg.data.get("api_version", "auto"))
        self.service.temperature = float(self.cfg.data.get("temperature", 0.7))
        self.docs: List[Document] = []
        self.agent = AgentTP7(self.service, lambda: [d.as_kb_doc() for d in self.docs if d.in_kb and d.text.strip()])
        self.enonce_text = ENONCE_TP7
        self.tp_info: Dict[str, Any] = dict(TP_INFO)
        self.generated_items: List[Dict[str, str]] = []
        self.generated_md = ""
        self._busy = 0
        self._build()
        self.show("dashboard")
        self.after(60, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)

    # -- structure ------------------------------------------------------------
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self, width=250, fg_color=C["side"], corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        side.grid_rowconfigure(20, weight=1)
        logo = ctk.CTkFrame(side, fg_color="transparent")
        logo.grid(row=0, column=0, sticky="ew", padx=20, pady=(22, 4))
        ctk.CTkLabel(logo, text="TP", width=40, height=40, corner_radius=10, fg_color=C["accent"],
                     font=F(16, "bold"), text_color="#fff").pack(side="left")
        t = ctk.CTkFrame(logo, fg_color="transparent")
        t.pack(side="left", padx=10)
        ctk.CTkLabel(t, text="TP Studio", font=F(18, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(t, text="Correction · Gemini AI", font=F(11), text_color=C["muted"], anchor="w").pack(anchor="w")
        prof = ctk.CTkFrame(side, fg_color=C["card"], corner_radius=12, border_width=1, border_color=C["border"])
        prof.grid(row=1, column=0, sticky="ew", padx=14, pady=(14, 14))
        initials = "".join(p[0] for p in STUDENT_NAME.split()[:2]).upper()
        ctk.CTkLabel(prof, text=initials, width=38, height=38, corner_radius=19, fg_color="#2a3a5c",
                     text_color=C["cyan"], font=F(14, "bold")).pack(side="left", padx=10, pady=10)
        pt = ctk.CTkFrame(prof, fg_color="transparent")
        pt.pack(side="left")
        ctk.CTkLabel(pt, text=STUDENT_NAME, font=F(13, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(pt, text="Master IADS – M2I · S3", font=F(11), text_color=C["muted"], anchor="w").pack(anchor="w")
        self.nav_btns = {}
        for i, (key, label) in enumerate(self.NAV):
            b = ctk.CTkButton(side, text=label, anchor="w", font=F(14), height=40, corner_radius=10,
                              fg_color="transparent", hover_color=C["hover"], text_color=C["text"],
                              command=lambda k=key: self.show(k))
            b.grid(row=2 + i, column=0, sticky="ew", padx=12, pady=2)
            self.nav_btns[key] = b
        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.grid(row=21, column=0, sticky="ew", padx=16, pady=16)
        self.api_badge = StatusDot(foot)
        self.api_badge.pack(anchor="w")
        ctk.CTkLabel(foot, text=f"v{APP_VERSION}", font=F(10), text_color=C["muted"]).pack(anchor="w", pady=(4, 0))
        # zone principale
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=24, pady=(18, 10))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(main, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        head.grid_columnconfigure(0, weight=1)
        self.h_title = ctk.CTkLabel(head, text="", font=F(24, "bold"), anchor="w")
        self.h_title.grid(row=0, column=0, sticky="w")
        self.h_sub = ctk.CTkLabel(head, text="", font=F(13), text_color=C["muted"], anchor="w")
        self.h_sub.grid(row=1, column=0, sticky="w")
        busy = ctk.CTkFrame(head, fg_color="transparent")
        busy.grid(row=0, column=1, rowspan=2, sticky="e")
        self.busy_lbl = ctk.CTkLabel(busy, text="", font=F(12), text_color="#b9a6ff")
        self.busy_lbl.pack(anchor="e")
        self.progress = ctk.CTkProgressBar(busy, mode="indeterminate", width=220, progress_color=C["accent"])
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.toast_lbl = ctk.CTkLabel(main, text="", font=F(12), anchor="w", corner_radius=8, height=30)
        self.toast_lbl.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._toast_job = None
        self.pages: Dict[str, Page] = {
            "dashboard": DashboardPage(self), "enonce": EnoncePage(self), "correction": CorrectionPage(self),
            "lab": LabPage(self), "chat": ChatPage(self), "docs": DocsPage(self), "settings": SettingsPage(self)}
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")
        self.update_api_badge()

    def show(self, key: str):
        for k, b in self.nav_btns.items():
            b.configure(fg_color=C["accent_soft"] if k == key else "transparent",
                        text_color="#ffffff" if k == key else C["text"])
        p = self.pages[key]
        self.h_title.configure(text=p.title)
        self.h_sub.configure(text=p.subtitle)
        p.tkraise()
        self.update_api_badge()
        try:
            p.on_show()
        except Exception as e:  # noqa: BLE001
            self.toast(f"Erreur d'affichage : {e}", "err")

    # -- utilitaires ------------------------------------------------------------
    def update_api_badge(self):
        st = self.service.status
        self.api_badge.set(f"Gemini : {st}", {"connecté": "ok", "erreur": "err", "configuré": "warn"}.get(st, "idle"))

    def toast(self, msg: str, kind: str = "ok"):
        col = {"ok": ("#12301f", "#9af0bb"), "warn": ("#3a2c10", "#ffd58a"), "err": ("#3a141c", "#ffb0ba")}[kind]
        self.toast_lbl.configure(text="   " + tk_safe(msg), fg_color=col[0], text_color=col[1])
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(7000 if kind != "err" else 12000,
                                     lambda: self.toast_lbl.configure(text="", fg_color="transparent"))

    def copy(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.toast("Copié dans le presse-papiers.", "ok")

    def safe(self, fn: Callable[[], Any], ok_msg: str):
        try:
            fn()
            self.toast(ok_msg, "ok")
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Erreur", str(e))

    def require_key(self) -> bool:
        if self.service.has_key:
            return True
        self.toast("Configurez d'abord votre clé API Gemini (Paramètres Gemini).", "warn")
        self.show("settings")
        return False

    def set_enonce(self, text: str, meta: Dict[str, Any], builtin: bool, filename: str = ""):
        self.enonce_text = text
        info = dict(TP_INFO) if builtin else {"formation": "", "enseignant": "", "exercices": [], **meta}
        if not builtin and filename and info.get("titre") in (None, "", "non précisé"):
            info["titre"] = filename
        self.tp_info = info

    # -- tâches en arrière-plan (l'interface ne se bloque jamais) --------------
    def post(self, fn: Callable[[], None]):
        self.q.put(fn)

    def _poll(self):
        try:
            for _ in range(200):
                fn = self.q.get_nowait()
                try:
                    fn()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.after(50, self._poll)

    def _set_busy(self, delta: int, msg: Optional[str] = None):
        self._busy = max(0, self._busy + delta)
        if self._busy:
            self.busy_lbl.configure(text=msg or self.busy_lbl.cget("text"))
            if not self.progress.winfo_ismapped():
                self.progress.pack(anchor="e", pady=(4, 0))
                self.progress.start()
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.busy_lbl.configure(text="")

    def run_task(self, fn: Callable[[], Any], on_done: Callable[[Any], None], busy_msg: Optional[str],
                 on_error: Optional[Callable[[str], None]] = None, show_busy: bool = True):
        if show_busy:
            self._set_busy(+1, busy_msg)

        def worker():
            try:
                res = fn()
                self.post(lambda: self._finish(show_busy, on_done, res))
            except Exception as e:  # noqa: BLE001
                msg = str(e) if isinstance(e, (GeminiError, ValueError)) else friendly_error(e, self.service._key)
                if not isinstance(e, (GeminiError, ValueError)):
                    traceback.print_exc()
                self.post(lambda m=msg: self._fail(show_busy, on_error, m))

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, show_busy, on_done, res):
        if show_busy:
            self._set_busy(-1)
        self.update_api_badge()
        on_done(res)

    def _fail(self, show_busy, on_error, msg):
        if show_busy:
            self._set_busy(-1)
        self.update_api_badge()
        self.toast(msg, "err")
        if on_error:
            on_error(msg)

    def _close(self):
        try:
            self.cfg.save()
        finally:
            self.destroy()


# ===========================================================================
# AUTO-TEST HORS-LIGNE (python TP7-correction.py --selftest)
# ===========================================================================
def selftest() -> int:
    import py_compile
    import tempfile
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'OK' if cond else 'ÉCHEC'}] {name}" + (f" — {detail}" if detail else ""))

    check("27 questions corrigées", len([i for i in CORRECTION_ITEMS if i["id"].startswith("Q")]) == 27)
    kb = KnowledgeBase(DEMO_DOCS)
    check("Base documentaire indexée", len(kb.passages) >= 15, f"{len(kb.passages)} passages")
    r = kb.search("date remise compte rendu TP 7")
    check("Recherche : version à jour en tête", r and r[0][1].doc == "consignes_tp_v2.md",
          r[0][1].doc if r else "aucun résultat")
    r = kb.search("modalités d'évaluation du module")
    check("Recherche : descriptif pour l'évaluation", r and r[0][1].doc == "descriptif_module.md")
    check("Contexte filtré plus court que complet",
          len(format_passages(kb.search("salle séance TP 7"))) < len(kb.full_context()) / 3)
    check("check_test JSON", check_test(FINAL_TESTS[5], json.dumps({k: "x" for k in JSON_KEYS}))[0])
    check("check_test JSON invalide détecté", not check_test(FINAL_TESTS[5], "pas du json")[0])
    check("extract_json bloc ```json", extract_json('```json\n{"a": 1}\n```') == {"a": 1})
    check("Masquage de clé", "AIzaSy" + "A" * 30 not in redact_secrets("clé AIzaSy" + "A" * 30))
    check("Découpage correction générée", len(split_markdown_sections("# Informations\nx\n# Question 1 — a\ny\n"
                                                                      "# Question 2 — b\nz")) == 3)
    with tempfile.TemporaryDirectory() as td:
        md = correction_markdown()
        p = os.path.join(td, "c.md")
        export_markdown(md, p)
        check("Export Markdown", Path(p).stat().st_size > 10000)
        p = os.path.join(td, "c.txt")
        export_text(md, p)
        check("Export TXT", Path(p).stat().st_size > 10000)
        p = os.path.join(td, "c.pdf")
        try:
            export_pdf(md, p, "Correction TP 7")
            check("Export PDF", Path(p).read_bytes()[:4] == b"%PDF")
        except ValueError as e:
            check("Export PDF", False, str(e))
        p = os.path.join(td, "TP7_agent_cli.py")
        export_agent_script(p)
        try:
            py_compile.compile(p, doraise=True)
            check("Script agent exporté compilable", True)
        except py_compile.PyCompileError as e:
            check("Script agent exporté compilable", False, str(e))
        for name, content in [("a.txt", "Bonjour"), ("b.md", "# Titre\ntexte"), ("c.json", '{"x": [1, 2]}'),
                              ("d.csv", "a;b\n1;2\n3;4"), ("e.py", "print('ok')")]:
            fp = os.path.join(td, name)
            Path(fp).write_text(content, encoding="utf-8")
            d = load_document(fp)
            check(f"Lecture {name}", d.text.strip() != "")
        try:
            Path(os.path.join(td, "x.exe")).write_bytes(b"MZ")
            load_document(os.path.join(td, "x.exe"))
            check("Refus format non pris en charge", False)
        except ValueError as e:
            check("Refus format non pris en charge", "non pris en charge" in str(e))
    svc = GeminiService()
    try:
        svc.generate("test")
        check("Erreur explicite sans clé", False)
    except GeminiError as e:
        check("Erreur explicite sans clé", "clé" in str(e).lower(), str(e)[:60])
    print("\nRésultat :", "TOUT EST OK" if ok else "DES VÉRIFICATIONS ONT ÉCHOUÉ")
    return 0 if ok else 1


def main() -> None:
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if not GUI_AVAILABLE:
        print("Impossible de lancer l'interface graphique :", GUI_IMPORT_ERROR)
        print("Installez les dépendances : pip install customtkinter google-genai pypdf python-docx openpyxl "
              "reportlab pillow")
        print("Sous Linux, installez aussi Tkinter : sudo apt install python3-tk")
        sys.exit(1)
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
