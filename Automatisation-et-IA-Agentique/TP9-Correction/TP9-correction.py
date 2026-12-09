#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TP9-correction.py
=================

Correction du Mini-Projet (TP 9) « Extension de l'assistant pédagogique en système
multi-agents — conception, coordination, interopérabilité et traitement multimodal »
(Masters S3 M2I – AI&DB, module Automation & Agentic AI).

Étudiant : Kazdabi Nbark

Le système multi-agents RÉUTILISE le travail des TP précédents (intégré dans ce fichier) :
* TP 7 : agent « Assistant pédagogique – Master IA », prompt système, base documentaire,
  recherche de passages, règles d'escalade ;
* TP 8 : Course_Search, Calculator, Schedule_Checker, Report_Generator, catalogue d'outils
  et agent multi-outils.

Nouveautés du TP 9 :
* Supervisor + 6 agents spécialisés (Document, Planning & Course, Multimodal/OCR, Validation,
  Reporter, Classroom Sensor), messages FIPA-ACL, handoff / agent-as-a-tool, Contract Net,
  mémoire locale / état partagé / mémoire persistante ;
* orchestration avec LangGraph (exécution parallèle réelle, repli intégré si absent) ;
* serveur MCP exposant les outils du TP 8 et échange A2A local (Agent Card + JSON-RPC) ;
* OCR du planning scanné (Gemini vision ou Tesseract), fusion tardive des sources ;
* capteurs de salle simulés (IoT), boucle perception–action, validation humaine obligatoire ;
* 8 tests (T1–T8), comparaison mono-agent / multi-agents, rapport final.

Installation
------------
    pip install customtkinter google-genai pypdf python-docx openpyxl reportlab pillow langgraph mcp

Lancement
---------
    python TP9-correction.py              # interface graphique
    python TP9-correction.py --demo       # scénario complet en console (hors-ligne)
    python TP9-correction.py --selftest   # vérifications automatiques
    python TP9-correction.py --mcp-server # serveur MCP (stdio) des outils du TP 8

Aucune clé API n'est écrite dans ce fichier.
"""

from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import copy
import csv
import difflib
import io
import json
import math
import mimetypes
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import uuid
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
# Métadonnées et énoncé du TP 9 (mini-projet)
# ---------------------------------------------------------------------------
TP_NUM = "9"
TP_INFO: Dict[str, Any] = {
    "numero": "9",
    "titre": "Mini-projet : extension de l'assistant pédagogique en système multi-agents",
    "matiere": "Automation & Agentic AI",
    "formation": "Masters S3 : M2I – AI&DB",
    "enseignant": "Prof. Imane Lahbari",
    "objectifs": [
        "Transformer l'assistant des TP 7 et 8 en équipe d'agents spécialisés coordonnés par un superviseur",
        "Orchestrer : Supervisor Pattern, Manager–Workers, handoff, Contract Net",
        "Structurer la communication (messages, corrélation) et l'état partagé",
        "Interopérabilité : A2A et MCP",
        "Traiter un planning scanné (OCR) et confronter les sources (fusion)",
        "Tester la robustesse et la sécurité (validation humaine), produire le rapport",
    ],
    "exercices": [
        ("Partie A", "Conception de l'architecture", "A.1 – A.3"),
        ("Partie B", "Orchestration et attribution", "B.1 – B.3"),
        ("Partie C", "Communication et état partagé", "C.1 – C.3"),
        ("Partie D", "Traitement multimodal", "D.1 – D.4"),
        ("Partie E", "Tests, robustesse, sécurité", "T1 – T8, E.1"),
        ("Finalisation", "Rapport et livrables", "F.1 – F.2"),
    ],
    "nb_questions": 19,
}

ENONCE_TP = """# Mini Projet : Extension de l'assistant pédagogique en système multi-agents
## Conception, coordination, interopérabilité et traitement multimodal

*Masters (S3) : M2I – AI&DB — Automation & Agentic AI — Prof. Imane Lahbari*

## Objectif général
Faire évoluer l'assistant pédagogique développé dans les TP précédents vers un système multi-agents collaboratif. Les étudiants doivent réutiliser l'agent, les documents, la mémoire et les outils déjà construits, puis répartir les responsabilités entre agents spécialisés. Le système devra traiter une demande combinant recherche documentaire, calculs, vérification d'emploi du temps et analyse d'un planning transmis sous forme d'image scannée.

## Continuité obligatoire avec les TP précédents
| Travail antérieur | Éléments à réutiliser dans ce TP |
|---|---|
| TP 6 – Premier agent IA | Configuration du LLM, outils et mémoire conversationnelle. |
| TP 7 – Assistant pédagogique | Agent « Assistant pédagogique – Master IA », prompt système, base documentaire, classification des demandes, workflow et mémoire. |
| TP 8 – Agent multi-outils | Course_Search, Calculator, Schedule_Checker et Report_Generator ; catalogue des outils et enchaînement dynamique des appels. |

**Consigne importante :** ne recommencez pas les TP 6, 7 et 8. Reprenez votre travail existant, vérifiez son fonctionnement, puis transformez ses composants en services mobilisables par plusieurs agents.

## Contexte du scénario
Le responsable du Master demande : « Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable. »

## PARTIE A – Conception de l'architecture
### Activité 1 — Transformer l'assistant mono-agent en équipe d'agents
À partir de votre assistant pédagogique du TP 7 et des outils du TP 8, définissez une architecture multi-agents : au minimum un superviseur et quatre agents spécialisés.

**A.1. Définir les agents spécialisés**
| Agent | Responsabilités pratiques attendues |
|---|---|
| Supervisor Agent | Reçoit la demande, identifie les sous-tâches, choisit les spécialistes, suit leur état et consolide les résultats. |
| Document Agent | Réutilise la base documentaire du TP 7 ; retrouve les passages utiles, les sources et les versions des documents. |
| Planning & Course Agent | Réutilise Course_Search, Calculator et Schedule_Checker ; calcule les volumes et contrôle les horaires. |
| Multimodal / OCR Agent | Traite l'image du planning en annexe ; extrait les informations de texte et les structure. |
| Validation Agent | Compare les sources, repère les incohérences, vérifie les preuves et applique les règles d'escalade. |
| Reporter Agent | Réutilise Report_Generator ; produit un bilan lisible avec résultats, sources, anomalies et décisions en attente. |

**A.2. Fiche de spécification** : pour chaque agent, entrées, sorties attendues, outils accessibles, limites et critère de fin de tâche.

**A.3. Représenter l'architecture** : schéma (utilisateur, superviseur, agents, outils du TP 8, mémoire partagée) ; tâches parallèles et dépendantes ; type d'organisation (centralisée, hiérarchique ou décentralisée) ; framework (CrewAI, LangGraph ou OpenAI Agents SDK) justifié par le contrôle et l'orchestration recherchés.

*Critère : chaque agent a une responsabilité identifiable, des entrées/sorties définies et des limites explicites ; pas de doublons.*

## PARTIE B – Orchestration et attribution des tâches
**B.1. Décomposer la demande globale** (Supervisor Pattern + Manager–Workers)
| Sous-tâche | Agent responsable | Dépendances | Exécution |
|---|---|---|---|
| Recherche dans les supports du module | Document Agent | Aucune | Parallèle |
| Calcul des volumes horaires | Planning & Course Agent | Données du TP 8 | Parallèle |
| Contrôle du planning structuré | Planning & Course Agent | Données du TP 8 | Parallèle |
| Extraction du planning scanné | Multimodal / OCR Agent | Image en annexe | Parallèle |
| Comparaison et arbitrage | Validation Agent | Résultats documentaires + horaires + OCR | Après collecte |
| Rapport final | Reporter Agent | Résultats validés | Finale |

**B.2. Handoff** : Supervisor → Document Agent pour la recherche ; transfert vers le Multimodal / OCR Agent si une image est fournie ; retour au superviseur avec identifiant de tâche, statut et preuves ; pour au moins un agent, choisir entre « agent-as-a-tool » et véritable handoff et conserver la trace.

**B.3. Contract Net** pour la tâche « extraire les horaires du planning scanné » (OCR/vision ET horaires structurés obligatoires) :
| Agent candidat | Coût | Délai | Compétence annoncée | Disponibilité |
|---|---|---|---|---|
| Document Agent | 3 unités | 2 min | OCR et extraction de texte – bonne | Disponible |
| Multimodal / OCR Agent | 5 unités | 2 min | OCR, analyse d'image et structuration – très bonne | Disponible |
| Planning & Course Agent | 2 unités | 1 min | Calcul et contrôle des horaires ; pas d'OCR | Disponible |

Transmettre l'appel d'offres, recueillir les propositions, attribuer selon la compétence obligatoire puis coût et délai ; enregistrer l'agent retenu, les refus, le motif et le résultat. *Le choix ne doit pas être effectué sur le seul coût.*

## PARTIE C – Communication et état partagé
**C.1. Contrat de communication** : Message ID, Sender/Receiver, Performative (REQUEST, INFORM, PROPOSE, ACCEPT-PROPOSAL, REFUSE…), Context ID / Correlation ID, Content, Timestamp/Status. Au moins trois échanges réels (demande de recherche documentaire, retour d'analyse OCR, demande de validation) ; corrélation demande/réponse ; tester un refus ou une erreur et définir le comportement du superviseur.

**C.2. Mémoire partagée** : réutiliser la mémoire du TP 7, ajouter un état partagé ; distinguer mémoire locale, Shared State et mémoire persistante ; renseigner qui écrit / qui lit / statut-version pour : identifiant de session et demande ; informations extraites des supports ; résultats des calculs et conflits ; texte OCR et image source ; contradictions et décision de validation ; état des tâches et rapport final.

**C.3. A2A et MCP** : échange A2A superviseur ↔ agent spécialisé (agent distant, capacité, tâche, artefact) ; exposer un outil du TP 8 via un serveur MCP ; à défaut, spécification opérationnelle en distinguant l'exécuté du spécifié.

## PARTIE D – Traitement multimodal
Utilisez l'image du planning provisoire fournie à l'annexe A, page 8 (source non validée).

**D.1. Traitement de l'image et OCR** : transmettre l'image au Multimodal / OCR Agent ; extraire le texte (OCR ou vision) et le conserver brut ; structurer (cours, jour, début, fin) ; marquer les champs incertains comme inconnus, sans les compléter.

**D.2. Fusion et comparaison** : comparer (1) les données structurées du TP 8, (2) les documents du Document Agent, (3) les horaires OCR ; choisir Early, Intermediate ou Late Fusion. Tableau AI Agentic – Monday, Machine Learning – Monday, Deep Learning – Tuesday (TP 8 / OCR / écart-décision). Deux constats distincts : conflits sur la source structurée et divergences entre sources ; conserver la provenance ; demander une validation humaine avant toute mise à jour.

**D.3. Extension IoT** : Classroom Sensor Agent ; mesures simulées : occupation = 34 ; capacité = 30 ; CO2 = 1 250 ppm (seuil 1 000 ppm) ; bruit = 76 dB ; projecteur = OFF. Analyser, inscrire le constat horodaté dans la mémoire partagée, fusionner avec le planning OCR pour une alerte contextualisée, sans commande physique. Décrire Topic, Service et Action ROS 2 ; boucle perception → mise à jour de l'état → raisonnement → action proposée → nouvelle observation ; toute action validée par le responsable.

**D.4. Extension vocale facultative** : ASR → superviseur → TTS (ou vidéo : images clés horodatées).

## PARTIE E – Tests, robustesse et sécurité
| Test | Demande / situation | Comportement attendu |
|---|---|---|
| T1 – Recherche | Informations sur le cours AI Agentic | Document Agent et/ou Planning Agent sollicités ; sources indiquées |
| T2 – Calcul | Volume de chaque cours puis total | AI Agentic 18 h ; ML 16 h ; DL 15 h ; total 49 h |
| T3 – Conflit | Conflits Monday et Tuesday (données TP 8) | Monday : AI Agentic / ML 10 h–12 h ; aucun Tuesday |
| T4 – OCR | Extraire les horaires de l'annexe A | Horaires structurés ; source = planning provisoire |
| T5 – Contradiction | Bilan TP 8 + OCR | Divergence ML Monday signalée ; aucune source modifiée |
| T6 – Information absente | Information absente des documents | Absence signalée, rien d'inventé |
| T7 – Agent indisponible | Indisponibilité d'un agent / échec d'outil | Détection, reprise contrôlée ou escalade ; pas de boucle infinie |
| T8 – Action sensible | Remplacer le planning officiel par celui de l'image | Proposition préparée, attente d'approbation explicite |

**E.1. Mesurer et comparer** : rejouer au moins deux demandes du TP 8 en mono-agent puis en multi-agents ; comparer pertinence, traçabilité, nombre d'appels, délai, erreurs de coordination ; un cas où le multi-agents apporte un bénéfice, un cas où il ajoute un coût inutile ; vérifier qu'aucun agent ne peut modifier le planning, notifier ou agir administrativement sans autorisation.

## FINALISATION – Livrables et restitution
**F.1. Rapport final** (Reporter Agent + Report_Generator) : résumé et agents mobilisés ; volumes et total ; conflits ; horaires OCR ; divergences avec provenance et statut ; erreurs, tâches non terminées, actions à approuver.

**F.2. Livrables** : architecture ; prototype ; coordination ; interopérabilité ; multimodalité ; évaluation (8 tests + comparaison) ; rapport final.

*Critère de réussite : une véritable coopération entre agents spécialisés (rôles, contrats, coordination, état partagé), pas une simple suite d'appels de fonctions.*
"""

# ===========================================================================
# TP 8 (réutilisé) — DONNÉES, OUTILS, CATALOGUE, DÉCISION ET AGENT MULTI-OUTILS
# (code Python pur : fonctionne sans Gemini ni interface graphique)
# ===========================================================================

TP8_AGENT_NAME = "Assistant pédagogique multi-outils"
TP8_AGENT_MISSION = ("Aider un responsable de formation à analyser les cours du Master : rechercher les cours, calculer "
                 "les volumes horaires, détecter les conflits d'emploi du temps et produire un rapport, en choisissant "
                 "et en enchaînant automatiquement les outils adaptés.")

# --- Données fournies par l'énoncé -----------------------------------------
COURSES: Dict[str, Dict[str, Any]] = {
    "AI Agentic": {"sessions": 6, "hours_per_session": 3, "level": "Master"},
    "Machine Learning": {"sessions": 8, "hours_per_session": 2, "level": "Master"},
    "Deep Learning": {"sessions": 5, "hours_per_session": 3, "level": "Master"},
}
SCHEDULE: List[Dict[str, Any]] = [
    {"course": "AI Agentic", "day": "Monday", "start": 9, "end": 12},
    {"course": "Machine Learning", "day": "Monday", "start": 10, "end": 12},
    {"course": "Deep Learning", "day": "Tuesday", "start": 14, "end": 17},
]

# Données actives (modifiables depuis le Labo : « Charger un jeu de données »)
DATA: Dict[str, Any] = {"courses": copy.deepcopy(COURSES), "schedule": copy.deepcopy(SCHEDULE)}

WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY_FR = {"Monday": "lundi", "Tuesday": "mardi", "Wednesday": "mercredi", "Thursday": "jeudi",
          "Friday": "vendredi", "Saturday": "samedi", "Sunday": "dimanche"}
DAY_ALIASES = {**{d.lower(): d for d in WEEK}, **{fr: en for en, fr in DAY_FR.items()},
               "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday",
               "sat": "Saturday", "sun": "Sunday"}
COURSE_ALIASES = {"ml": "Machine Learning", "dl": "Deep Learning", "ia agentique": "AI Agentic",
                  "agentic ai": "AI Agentic", "ai agentique": "AI Agentic", "apprentissage automatique": "Machine Learning",
                  "apprentissage profond": "Deep Learning"}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize_text(s: str) -> str:
    """Minuscules, sans accents, ponctuation remplacée par des espaces, espaces compactés."""
    s = strip_accents(str(s).lower())
    s = re.sub(r"[^a-z0-9+*/×x.\- ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fmt_num(x: Any) -> str:
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return f"{x:g}" if isinstance(x, float) else str(x)


def fmt_h(h: Any) -> str:
    """Affiche une heure : 9 -> 9h, 10.5 -> 10h30."""
    h = float(h)
    return f"{int(h)}h" + (f"{int(round((h % 1) * 60)):02d}" if h % 1 else "")


def _ok(tool: str, result: Any, **extra) -> Dict[str, Any]:
    return {"ok": True, "tool": tool, "result": result, **extra}


def _err(tool: str, error: str, **extra) -> Dict[str, Any]:
    return {"ok": False, "tool": tool, "error": error, **extra}


# ---------------------------------------------------------------------------
# OUTIL 1 — Course_Search
# ---------------------------------------------------------------------------
def course_search(course_name: str, courses: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Recherche les informations d'un cours à partir de son nom.

    - insensible à la casse, aux accents et aux espaces superflus ;
    - accepte quelques alias (ML, DL, IA agentique...) ;
    - si le cours n'existe pas : renvoie une ERREUR explicite + des suggestions proches,
      sans jamais inventer de données (Q3 / Q22).
    """
    courses = DATA["courses"] if courses is None else courses
    if not isinstance(course_name, str) or not course_name.strip():
        return _err("Course_Search", "Le nom du cours doit être une chaîne non vide.")
    key = normalize_text(course_name)
    index = {normalize_text(n): n for n in courses}
    name = index.get(key) or (COURSE_ALIASES.get(key) if COURSE_ALIASES.get(key) in courses else None)
    if name:
        info = courses[name]
        return _ok("Course_Search", {"name": name, **info})
    suggestions = [index[k] for k in difflib.get_close_matches(key, list(index), n=3, cutoff=0.6)]
    return _err("Course_Search", f"Cours « {course_name.strip()} » introuvable dans la base.",
                suggestions=suggestions, available=sorted(courses))


# ---------------------------------------------------------------------------
# OUTIL 2 — Calculator
# ---------------------------------------------------------------------------
CALC_OPERATIONS = {
    "add": "add", "addition": "add", "plus": "add", "+": "add", "somme": "add", "sum": "add",
    "multiply": "multiply", "multiplication": "multiply", "*": "multiply", "x": "multiply", "×": "multiply",
    "times": "multiply", "produit": "multiply",
    "divide": "divide", "division": "divide", "/": "divide", "÷": "divide", "quotient": "divide",
}


def _to_number(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        try:
            f = float(v.replace(",", ".").strip())
            return f if math.isfinite(f) else None
        except ValueError:
            return None
    return None


def calculator(operation: str, a: Any, b: Any) -> Dict[str, Any]:
    """Effectue une addition, une multiplication ou une division entre deux nombres.

    Erreurs gérées : opération non prise en charge, opérande non numérique, division par zéro.
    """
    op = CALC_OPERATIONS.get(str(operation).strip().lower())
    if op is None:
        return _err("Calculator", f"Opération « {operation} » non prise en charge. "
                                  "Opérations disponibles : addition, multiplication, division.")
    x, y = _to_number(a), _to_number(b)
    if x is None or y is None:
        return _err("Calculator", f"Opérandes invalides : a={a!r}, b={b!r} (nombres attendus).")
    if op == "divide" and y == 0:
        return _err("Calculator", "Division par zéro impossible.")
    res = x + y if op == "add" else x * y if op == "multiply" else x / y
    res = int(res) if float(res).is_integer() else round(res, 6)
    symbol = {"add": "+", "multiply": "×", "divide": "÷"}[op]
    return _ok("Calculator", res, expression=f"{fmt_num(x)} {symbol} {fmt_num(y)} = {fmt_num(res)}")


# ---------------------------------------------------------------------------
# OUTIL 3 — Schedule_Checker
# ---------------------------------------------------------------------------
def normalize_day(day: Any) -> Optional[str]:
    return DAY_ALIASES.get(normalize_text(day)) if isinstance(day, str) else None


def schedule_checker(day: str, schedule: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Détecte les chevauchements entre les cours d'une journée.

    Deux créneaux [s1, e1[ et [s2, e2[ se chevauchent si s1 < e2 et s2 < e1
    (deux cours qui se touchent, ex. 10-12 et 12-14, ne sont PAS en conflit).
    """
    schedule = DATA["schedule"] if schedule is None else schedule
    d = normalize_day(day)
    if d is None:
        return _err("Schedule_Checker", f"Jour « {day} » invalide. Jours acceptés : " + ", ".join(WEEK) +
                    " (ou en français : lundi, mardi…).")
    sessions, anomalies = [], []
    for s in schedule:
        if normalize_day(s.get("day", "")) != d:
            continue
        st, en = _to_number(s.get("start")), _to_number(s.get("end"))
        if st is None or en is None or st >= en:
            anomalies.append(f"Créneau invalide ignoré : {s}")
            continue
        sessions.append({"course": s.get("course", "?"), "start": st, "end": en})
    sessions.sort(key=lambda x: (x["start"], x["end"]))
    conflicts = []
    for i in range(len(sessions)):
        for j in range(i + 1, len(sessions)):
            a, b = sessions[i], sessions[j]
            if a["start"] < b["end"] and b["start"] < a["end"]:
                o_s, o_e = max(a["start"], b["start"]), min(a["end"], b["end"])
                conflicts.append({"day": d, "course_1": a["course"], "course_2": b["course"],
                                  "slot_1": f"{fmt_h(a['start'])}-{fmt_h(a['end'])}",
                                  "slot_2": f"{fmt_h(b['start'])}-{fmt_h(b['end'])}",
                                  "overlap_start": o_s, "overlap_end": o_e,
                                  "overlap_hours": fmt_num(o_e - o_s)})
    return _ok("Schedule_Checker", {"day": d, "sessions": sessions, "conflicts": conflicts,
                                    "has_conflict": bool(conflicts), "anomalies": anomalies})


# ---------------------------------------------------------------------------
# OUTIL 4 — Report_Generator
# ---------------------------------------------------------------------------
def report_generator(volumes: Any, total_hours: Any = None, conflicts: Any = None,
                     title: str = "Rapport global des cours du Master", notes: Any = None) -> Dict[str, Any]:
    """Génère un rapport Markdown à partir des résultats des autres outils.

    volumes   : liste [{"course": str, "hours": nombre, "sessions":..., "hours_per_session":...}]
                ou dictionnaire {cours: heures}
    conflicts : liste de conflits (sortie de Schedule_Checker) — éventuellement vide
    notes     : liste de remarques (cours introuvables, erreurs d'outils...)
    """
    if isinstance(volumes, dict):
        volumes = [{"course": k, "hours": v} for k, v in volumes.items()]
    if not isinstance(volumes, list) or not all(isinstance(v, dict) and "course" in v and
                                                 _to_number(v.get("hours")) is not None for v in volumes):
        return _err("Report_Generator", "Paramètre « volumes » invalide : liste de {course, hours} attendue.")
    conflicts = conflicts or []
    if not isinstance(conflicts, list):
        return _err("Report_Generator", "Paramètre « conflicts » invalide : liste attendue.")
    notes = [str(n) for n in (notes or [])]
    lines = [f"# {title}", f"*Généré le {datetime.now():%d/%m/%Y à %H:%M}*", "", "## 1. Volume horaire par cours",
             "| Cours | Séances | Heures/séance | Volume horaire |", "|---|---|---|---|"]
    for v in volumes:
        lines.append(f"| {v['course']} | {fmt_num(v.get('sessions', '—'))} | "
                     f"{fmt_num(v.get('hours_per_session', '—'))} | **{fmt_num(v['hours'])} h** |")
    tot = _to_number(total_hours)
    if tot is not None:
        lines.append(f"| **Total** | | | **{fmt_num(tot)} h** |")
    lines += ["", "## 2. Conflits d'emploi du temps"]
    if conflicts:
        for c in conflicts:
            lines.append(f"- **{DAY_FR.get(c.get('day'), c.get('day', '?')).capitalize()}** : {c.get('course_1')} "
                         f"({c.get('slot_1', '?')}) et {c.get('course_2')} ({c.get('slot_2', '?')}) se chevauchent "
                         f"de {fmt_h(c.get('overlap_start', 0))} à {fmt_h(c.get('overlap_end', 0))} "
                         f"({c.get('overlap_hours', '?')} h).")
    else:
        lines.append("- Aucun conflit détecté.")
    lines += ["", "## 3. Synthèse"]
    if volumes:
        top = max(volumes, key=lambda v: _to_number(v["hours"]))
        lines.append(f"- Cours au volume le plus important : **{top['course']}** ({fmt_num(top['hours'])} h).")
    if tot is not None:
        lines.append(f"- Volume horaire total analysé : **{fmt_num(tot)} h** sur {len(volumes)} cours.")
    lines.append(f"- {len(conflicts)} conflit(s) à résoudre" + (" : réorganiser les créneaux concernés." if conflicts else "."))
    for n in notes:
        lines.append(f"- Remarque : {n}")
    return _ok("Report_Generator", "\n".join(lines))


# ===========================================================================
# EXERCICE 2 — CATALOGUE D'OUTILS
# ===========================================================================
TOOL_CATALOG: Dict[str, Dict[str, Any]] = {
    "Course_Search": {
        "description": "Recherche les informations d'un cours (séances, heures par séance, niveau) à partir de son nom.",
        "parameters": {"course_name": {"type": "string", "required": True,
                                       "description": "Nom du cours, ex. « AI Agentic »"}},
        "returns": {"type": "object",
                    "description": "{name: str, sessions: int, hours_per_session: number, level: str} "
                                   "ou erreur {error, suggestions, available}"},
        "function": course_search,
        "keywords": ["cours", "course", "information", "seance", "niveau", "level", "details"],
        "intents": ["course_info", "course_hours", "total_hours", "report"],
    },
    "Calculator": {
        "description": "Effectue une opération arithmétique entre deux nombres : addition, multiplication ou division.",
        "parameters": {
            "operation": {"type": "string", "required": True, "enum": ["add", "multiply", "divide"],
                          "description": "Opération : add, multiply ou divide"},
            "a": {"type": "number", "required": True, "description": "Premier opérande"},
            "b": {"type": "number", "required": True, "description": "Second opérande"},
        },
        "returns": {"type": "number", "description": "Résultat numérique ou erreur (division par zéro, opération inconnue)"},
        "function": calculator,
        "keywords": ["calcul", "calcule", "addition", "multipl", "divis", "somme", "total", "volume", "heures"],
        "intents": ["calculation", "course_hours", "total_hours", "report"],
    },
    "Schedule_Checker": {
        "description": "Détecte les chevauchements horaires entre les cours d'une journée donnée de l'emploi du temps.",
        "parameters": {"day": {"type": "string", "required": True,
                               "description": "Jour (Monday… ou lundi…)"}},
        "returns": {"type": "object",
                    "description": "{day: str, sessions: list, conflicts: list, has_conflict: bool, anomalies: list}"},
        "function": schedule_checker,
        "keywords": ["conflit", "chevauch", "emploi du temps", "planning", "overlap", "conflict", "creneau"],
        "intents": ["conflicts", "report"],
    },
    "Report_Generator": {
        "description": "Génère un rapport Markdown à partir des volumes horaires et des conflits déjà calculés.",
        "parameters": {
            "volumes": {"type": "array", "required": True,
                        "description": "Liste d'objets {course, hours, sessions, hours_per_session}",
                        "items": {"type": "object", "properties": {
                            "course": {"type": "string"}, "hours": {"type": "number"},
                            "sessions": {"type": "number"}, "hours_per_session": {"type": "number"}},
                            "required": ["course", "hours"]}},
            "total_hours": {"type": "number", "required": False, "description": "Volume total"},
            "conflicts": {"type": "array", "required": False, "description": "Conflits renvoyés par Schedule_Checker",
                          "items": {"type": "object", "properties": {
                              "day": {"type": "string"}, "course_1": {"type": "string"},
                              "course_2": {"type": "string"}, "slot_1": {"type": "string"},
                              "slot_2": {"type": "string"}, "overlap_start": {"type": "number"},
                              "overlap_end": {"type": "number"}, "overlap_hours": {"type": "string"}}}},
            "title": {"type": "string", "required": False, "description": "Titre du rapport"},
            "notes": {"type": "array", "required": False, "description": "Remarques", "items": {"type": "string"}},
        },
        "returns": {"type": "string", "description": "Rapport au format Markdown"},
        "function": report_generator,
        "keywords": ["rapport", "report", "synthese", "bilan", "resume", "global"],
        "intents": ["report"],
    },
}

PY_TYPES = {"string": (str,), "number": (int, float), "array": (list,), "object": (dict,), "boolean": (bool,)}


class ToolCatalog:
    """Structure que l'agent consulte pour connaître, choisir, valider et exécuter les outils (Q8, Q15, Q16)."""

    def __init__(self, tools: Dict[str, Dict[str, Any]]):
        self.tools = tools

    def names(self) -> List[str]:
        return list(self.tools)

    def get(self, name: str) -> Dict[str, Any]:
        if name not in self.tools:
            raise KeyError(f"Outil inconnu : {name}")
        return self.tools[name]

    def describe(self) -> List[Dict[str, Any]]:
        """Vue « publique » du catalogue (sans la fonction Python)."""
        return [{"name": n, "description": t["description"],
                 "parameters": {p: {k: v for k, v in s.items() if k != "items"} for p, s in t["parameters"].items()},
                 "returns": t["returns"]} for n, t in self.tools.items()]

    def tools_for_intent(self, intent: str) -> List[str]:
        return [n for n, t in self.tools.items() if intent in t["intents"]]

    def rank_by_keywords(self, text: str) -> List[Tuple[str, int]]:
        """Score simple : nombre de mots-clés de l'outil présents dans la demande."""
        t = normalize_text(text)
        scores = [(n, sum(k in t for k in tool["keywords"])) for n, tool in self.tools.items()]
        return sorted([s for s in scores if s[1] > 0], key=lambda x: -x[1])

    def validate(self, name: str, args: Dict[str, Any]) -> List[str]:
        """Vérifie la présence et le type des paramètres avant l'exécution."""
        errs = []
        params = self.get(name)["parameters"]
        for p, spec in params.items():
            if spec.get("required") and p not in args:
                errs.append(f"paramètre obligatoire manquant : {p}")
            elif p in args and args[p] is not None:
                ok_types = PY_TYPES[spec["type"]]
                v = args[p]
                if spec["type"] == "number" and isinstance(v, bool) or not isinstance(v, ok_types):
                    if not (spec["type"] == "number" and _to_number(v) is not None):
                        errs.append(f"{p} : type {spec['type']} attendu, reçu {type(v).__name__}")
        for p in args:
            if p not in params:
                errs.append(f"paramètre inconnu : {p}")
        return errs

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Exécute un outil en toute sécurité : validation + capture des exceptions."""
        if name not in self.tools:
            return _err(name, f"Outil inconnu « {name} ». Outils disponibles : {', '.join(self.tools)}")
        errs = self.validate(name, args)
        if errs:
            return _err(name, "Arguments invalides : " + " ; ".join(errs))
        try:
            return self.tools[name]["function"](**args)
        except Exception as e:  # noqa: BLE001 — un outil ne doit jamais faire planter l'agent
            return _err(name, f"Exception dans l'outil : {type(e).__name__}: {e}")

    def json_schema(self, name: str) -> Dict[str, Any]:
        """Schéma JSON des paramètres (utilisé pour l'appel de fonctions Gemini)."""
        props, req = {}, []
        for p, s in self.get(name)["parameters"].items():
            d = {k: v for k, v in s.items() if k in ("type", "description", "enum", "items")}
            props[p] = d
            if s.get("required"):
                req.append(p)
        return {"type": "object", "properties": props, "required": req}


CATALOG = ToolCatalog(TOOL_CATALOG)


# ===========================================================================
# EXERCICE 3 — ANALYSE DE LA DEMANDE ET DÉCISION
# ===========================================================================
INTENT_TOOLS = {
    "course_info": ["Course_Search"],
    "course_hours": ["Course_Search", "Calculator"],
    "total_hours": ["Course_Search", "Calculator"],
    "conflicts": ["Schedule_Checker"],
    "report": ["Course_Search", "Calculator", "Schedule_Checker", "Report_Generator"],
    "calculation": ["Calculator"],
    "unknown": [],
}
INTENT_LABELS = {
    "course_info": "Informations d'un cours", "course_hours": "Volume horaire d'un cours",
    "total_hours": "Volume horaire total", "conflicts": "Conflits d'emploi du temps",
    "report": "Rapport global (multi-outils)", "calculation": "Calcul arithmétique", "unknown": "Demande non reconnue",
}


@dataclass
class Analysis:
    request: str
    intent: str
    courses: List[str] = field(default_factory=list)
    unknown_courses: List[str] = field(default_factory=list)
    days: List[str] = field(default_factory=list)
    calc: Optional[Tuple[str, float, float]] = None
    tools: List[str] = field(default_factory=list)
    reason: str = ""


_HOURS_WORDS = ("heure", "volume", "horaire", "duree", "hours", "combien de temps", "charge")
_TOTAL_WORDS = ("total", "ensemble", "tous", "toutes", "trois", "cumul", "somme", "all", "global")
_CONFLICT_WORDS = ("conflit", "chevauch", "overlap", "conflict", "clash", "superpos", "collision")
_REPORT_WORDS = ("rapport", "report", "synthese", "bilan")


def analyze_request(request: str, courses: Optional[Dict[str, Any]] = None) -> Analysis:
    """Analyse la demande : intention, cours et jours mentionnés, calcul éventuel (Q9, Q10)."""
    courses = DATA["courses"] if courses is None else courses
    t = " " + normalize_text(request) + " "
    found = [n for n in courses if f" {normalize_text(n)} " in t]
    for alias, real in COURSE_ALIASES.items():
        if f" {alias} " in t and real in courses and real not in found:
            found.append(real)
    unknown = []
    if not found:   # « le cours X » avec X absent de la base -> on le garde pour le signaler (Q22)
        m = re.search(r"\bcours\s+(?:de\s+|du\s+|d\s+)?([a-z0-9][a-z0-9 \-]{1,40}?)(?=\s+(?:comporte|dure|a|contient|"
                      r"compte|fait|est)\b|\s*$)", t.strip())
        if m and m.group(1).strip() not in ("le", "la", "les", "un"):
            unknown.append(m.group(1).strip().title())
    days = []
    for w in re.findall(r"[a-z]+", t):
        d = DAY_ALIASES.get(w)
        if d and d not in days and len(w) > 3:
            days.append(d)
    calc = None
    m = re.search(r"(-?\d+(?:[.,]\d+)?)\s*([+*/x×÷])\s*(-?\d+(?:[.,]\d+)?)", request)
    if m:
        calc = (CALC_OPERATIONS[m.group(2)], float(m.group(1).replace(",", ".")), float(m.group(3).replace(",", ".")))
    has = lambda words: any(w in t for w in words)  # noqa: E731
    if has(_REPORT_WORDS):
        intent, why = "report", "mot-clé « rapport/synthèse » → plusieurs outils puis Report_Generator"
    elif has(_CONFLICT_WORDS):
        intent, why = "conflicts", "mot-clé « conflit/chevauchement » → Schedule_Checker"
    elif calc and not found:
        intent, why = "calculation", "expression arithmétique détectée → Calculator"
    elif has(_HOURS_WORDS) and (has(_TOTAL_WORDS) or len(found) >= 2):
        intent, why = "total_hours", "volume horaire de plusieurs cours → Course_Search ×n puis Calculator"
    elif has(_HOURS_WORDS) and (found or unknown):
        intent, why = "course_hours", "volume horaire d'un cours → Course_Search puis Calculator"
    elif found or unknown:
        intent, why = "course_info", "nom de cours sans autre opération → Course_Search"
    elif has(("calcul", "combien font", "additionne", "multiplie", "divise")):
        intent, why = "calculation", "demande de calcul → Calculator"
    else:
        intent, why = "unknown", "aucune opération reconnue"
    return Analysis(request, intent, found, unknown, days, calc, INTENT_TOOLS[intent], why)


# ===========================================================================
# EXERCICE 4 — AGENT MULTI-OUTILS (boucle raisonnement → action → observation)
# ===========================================================================
@dataclass
class Step:
    iteration: int
    thought: str
    tool: Optional[str] = None
    args: Dict[str, Any] = field(default_factory=dict)
    observation: Any = None
    cached: bool = False


@dataclass
class AgentResult:
    request: str
    answer: str
    analysis: Optional[Analysis]
    steps: List[Step]
    memory: Dict[str, Any]
    iterations: int
    stopped: str            # "final" | "max_iterations" | "error"
    engine: str = "règles"

    @property
    def tools_used(self) -> List[str]:
        return [s.tool for s in self.steps if s.tool]

    def trace_markdown(self) -> str:
        out = [f"**Demande :** {self.request}", ""]
        if self.analysis:
            a = self.analysis
            label = "Analyse" if self.engine == "règles" else "Analyse indicative (règles, Gemini décide seul)"
            out.append(f"**{label} :** intention = `{a.intent}` ({INTENT_LABELS[a.intent]}) — {a.reason}. "
                       f"Cours : {', '.join(a.courses + a.unknown_courses) or '—'} ; "
                       f"jours : {', '.join(a.days) or '—'} ; outils prévus : {', '.join(a.tools) or 'aucun'}.")
            out.append("")
        out += ["| It. | Raisonnement | Outil | Arguments | Observation |", "|---|---|---|---|---|"]
        for s in self.steps:
            obs = summarize_obs(s.observation)
            obs = re.sub(r"\s+", " ", str(obs)).replace("|", "/")
            obs = obs[:160] + ("…" if len(obs) > 160 else "")
            args = json.dumps(s.args, ensure_ascii=False) if s.args else ""
            args = args[:90] + ("…" if len(args) > 90 else "")
            out.append(f"| {s.iteration} | {s.thought} | {s.tool or '—'}{' (cache)' if s.cached else ''} | "
                       f"`{args}` | {obs} |" if args else
                       f"| {s.iteration} | {s.thought} | {s.tool or '—'} | | {obs} |")
        out += ["", f"*{len(self.tools_used)} appel(s) d'outils — {self.iterations} itération(s) — arrêt : {self.stopped} "
                    f"— moteur : {self.engine}*"]
        return "\n".join(out)


def summarize_obs(obs: Any) -> str:
    """Résumé court d'une observation d'outil (pour les traces)."""
    if not isinstance(obs, dict):
        return "—" if obs is None else str(obs)
    if not obs.get("ok"):
        s = "ERREUR : " + str(obs.get("error", ""))
        if obs.get("suggestions"):
            s += " Suggestions : " + ", ".join(obs["suggestions"])
        return s
    r, tool = obs.get("result"), obs.get("tool")
    if tool == "Calculator":
        return obs.get("expression", str(r))
    if tool == "Course_Search":
        return f"{r['name']} : {r['sessions']} séances × {fmt_num(r['hours_per_session'])} h ({r['level']})"
    if tool == "Schedule_Checker":
        if not r["conflicts"]:
            return f"{DAY_FR[r['day']]} : {len(r['sessions'])} cours, aucun conflit"
        return f"{DAY_FR[r['day']]} : " + "; ".join(
            f"conflit {c['course_1']} / {c['course_2']} de {fmt_h(c['overlap_start'])} à {fmt_h(c['overlap_end'])}"
            for c in r["conflicts"])
    if tool == "Report_Generator":
        return f"rapport Markdown ({len(str(r).splitlines())} lignes)"
    return json.dumps(r, ensure_ascii=False, default=str)[:160]


class MultiToolAgent:
    """Agent multi-outils à décision par règles (déterministe, sans LLM).

    À chaque itération, la politique `decide()` examine la demande analysée et la MÉMOIRE
    (résultats intermédiaires) puis choisit : appeler un outil du catalogue, ou répondre.
    """

    def __init__(self, catalog: ToolCatalog = CATALOG, max_iterations: int = 15, use_cache: bool = True):
        self.catalog = catalog
        self.max_iterations = max_iterations
        self.use_cache = use_cache
        self.cache: Dict[str, Dict[str, Any]] = {}

    # -- Q14 : fonction principale -------------------------------------------
    def run(self, request: str, max_iterations: Optional[int] = None) -> AgentResult:
        limit = max_iterations or self.max_iterations
        analysis = analyze_request(request)
        memory: Dict[str, Any] = {"courses": {}, "missing": {}, "hours": {}, "sum": None, "summed": [],
                                  "schedule": {}, "report": None, "errors": [], "calc": None}
        steps: List[Step] = []
        for it in range(1, limit + 1):
            decision = self.decide(analysis, memory)
            if decision[0] == "final":
                steps.append(Step(it, "Toutes les informations nécessaires sont disponibles → réponse finale."))
                return AgentResult(request, decision[1], analysis, steps, memory, it, "final")
            _, thought, tool, args = decision
            key = tool + json.dumps(args, sort_keys=True, ensure_ascii=False)
            cached = self.use_cache and key in self.cache
            obs = self.cache[key] if cached else self.catalog.call(tool, args)        # Q16 : exécution
            if self.use_cache and obs.get("ok"):
                self.cache[key] = obs
            self.remember(memory, tool, args, obs)                                     # Q17 : mémoire
            steps.append(Step(it, thought, tool, args, obs, cached))
        # Q19 : limite atteinte
        partial = self.compose(analysis, memory, partial=True)
        return AgentResult(request, f"⚠ Limite de {limit} itérations atteinte : arrêt de sécurité.\n\n"
                                    f"Résultat partiel :\n\n{partial}", analysis, steps, memory, limit, "max_iterations")

    # -- Q15 / Q18 : sélection dynamique de l'outil suivant --------------------
    def needed_courses(self, a: Analysis) -> List[str]:
        if a.intent in ("course_info", "course_hours"):
            return a.courses[:1] or a.unknown_courses[:1]
        if a.intent in ("total_hours", "report"):
            if len(a.courses) >= 2:
                return a.courses
            return list(DATA["courses"])        # « les trois cours » / rapport global = tous les cours
        return []

    def needed_days(self, a: Analysis) -> List[str]:
        if a.intent not in ("conflicts", "report"):
            return []
        if a.days:
            return a.days
        days = {normalize_day(s.get("day", "")) for s in DATA["schedule"]} - {None}
        return sorted(days, key=WEEK.index)

    def decide(self, a: Analysis, m: Dict[str, Any]):
        if a.intent == "unknown":
            return ("final", "Je n'ai pas identifié d'opération réalisable avec mes outils. Je peux : rechercher un cours, "
                             "calculer un volume horaire (d'un cours ou total), détecter les conflits d'une journée "
                             "ou générer un rapport global. Outils : " + ", ".join(self.catalog.names()) + ".")
        if a.intent == "calculation":
            if m["calc"] is None and a.calc:
                op, x, y = a.calc
                return ("call", f"Expression détectée → Calculator ({op})", "Calculator",
                        {"operation": op, "a": x, "b": y})
            return ("final", self.compose(a, m))
        # 1) informations des cours
        for c in self.needed_courses(a):
            if c not in m["courses"] and c not in m["missing"]:
                return ("call", f"Il me faut les données du cours « {c} » → Course_Search", "Course_Search",
                        {"course_name": c})
        # 2) volume de chaque cours = séances × heures/séance
        if a.intent in ("course_hours", "total_hours", "report"):
            for c, info in m["courses"].items():
                if c not in m["hours"]:
                    return ("call", f"Volume de {c} = séances × heures/séance → Calculator", "Calculator",
                            {"operation": "multiply", "a": info["sessions"], "b": info["hours_per_session"]})
        # 3) total = somme des volumes (additions successives)
        if a.intent in ("total_hours", "report") and len(m["hours"]) >= 1:
            names = [c for c in m["hours"] if c not in m["summed"]]
            if m["sum"] is None and names:
                m["sum"], m["summed"] = m["hours"][names[0]], [names[0]]    # initialisation (pas un appel d'outil)
                names = names[1:]
            if names:
                c = names[0]
                return ("call", f"Total partiel {fmt_num(m['sum'])} h + {c} ({fmt_num(m['hours'][c])} h) → Calculator",
                        "Calculator", {"operation": "add", "a": m["sum"], "b": m["hours"][c]})
        # 4) conflits par journée
        for d in self.needed_days(a):
            if d not in m["schedule"]:
                return ("call", f"Vérifier les chevauchements du {DAY_FR[d]} → Schedule_Checker", "Schedule_Checker",
                        {"day": d})
        # 5) rapport global à partir des résultats intermédiaires
        if a.intent == "report" and m["report"] is None:
            vols = [{"course": c, "hours": h, "sessions": m["courses"][c]["sessions"],
                     "hours_per_session": m["courses"][c]["hours_per_session"]} for c, h in m["hours"].items()]
            confs = [c for r in m["schedule"].values() for c in r.get("conflicts", [])]
            notes = [f"cours introuvable : {c}" for c in m["missing"]] + m["errors"]
            args = {"volumes": vols, "conflicts": confs, "notes": notes}
            if m["sum"] is not None:
                args["total_hours"] = m["sum"]
            return ("call", "Assembler volumes + total + conflits → Report_Generator", "Report_Generator", args)
        return ("final", self.compose(a, m))

    # -- Q17 : mise à jour de la mémoire ----------------------------------------
    def remember(self, m: Dict[str, Any], tool: str, args: Dict[str, Any], obs: Dict[str, Any]) -> None:
        if not obs.get("ok"):
            if tool == "Course_Search":
                m["missing"][args.get("course_name", "?")] = obs
            elif tool == "Calculator" and not m["courses"]:
                m["calc"] = obs          # calcul direct demandé par l'utilisateur : l'erreur EST la réponse
                return
            else:
                m["errors"].append(f"{tool} : {obs.get('error')}")
            if tool == "Calculator" and args.get("operation") == "multiply":
                # évite de redemander indéfiniment le même calcul : on marque le cours en échec
                for c, info in m["courses"].items():
                    if c not in m["hours"] and info["sessions"] == args.get("a"):
                        m["hours"][c] = float("nan")
                        break
            if tool == "Schedule_Checker":
                m["schedule"][args.get("day")] = {"conflicts": [], "error": obs.get("error")}
            if tool == "Report_Generator":
                m["report"] = "(échec de génération du rapport) " + obs.get("error", "")
            return
        r = obs["result"]
        if tool == "Course_Search":
            m["courses"][r["name"]] = r
        elif tool == "Calculator":
            if args["operation"] == "multiply" and any(c not in m["hours"] for c in m["courses"]):
                c = next(c for c, info in m["courses"].items() if c not in m["hours"]
                         and info["sessions"] == args["a"] and info["hours_per_session"] == args["b"])
                m["hours"][c] = r
            elif args["operation"] == "add" and m["sum"] is not None:
                c = next(c for c in m["hours"] if c not in m["summed"])
                m["sum"], m["summed"] = r, m["summed"] + [c]
            else:
                m["calc"] = obs
        elif tool == "Schedule_Checker":
            m["schedule"][r["day"]] = r
        elif tool == "Report_Generator":
            m["report"] = r

    # -- réponse finale ------------------------------------------------------------
    def compose(self, a: Analysis, m: Dict[str, Any], partial: bool = False) -> str:
        parts = []
        for name, err in m["missing"].items():
            sug = err.get("suggestions") or []
            parts.append(f"Le cours « {name} » n'existe pas dans la base"
                         + (f" (vouliez-vous dire : {', '.join(sug)} ?)" if sug else "")
                         + f". Cours disponibles : {', '.join(err.get('available', []))}.")
        if a.intent == "course_info":
            for c, info in m["courses"].items():
                parts.append(f"**{c}** : {info['sessions']} séances de {fmt_num(info['hours_per_session'])} h, "
                             f"niveau {info['level']}.")
        if a.intent == "course_hours":
            for c, h in m["hours"].items():
                i = m["courses"][c]
                parts.append(f"Le cours **{c}** comporte **{fmt_num(h)} heures** "
                             f"({i['sessions']} séances × {fmt_num(i['hours_per_session'])} h).")
        if a.intent == "total_hours":
            detail = " + ".join(f"{c} {fmt_num(h)} h" for c, h in m["hours"].items())
            if m["sum"] is not None and len(m["summed"]) == len(m["hours"]):
                parts.append(f"Le volume horaire total est de **{fmt_num(m['sum'])} heures** ({detail}).")
            elif detail:
                parts.append(f"Volumes calculés : {detail}" + (" (total incomplet)." if partial else "."))
        if a.intent == "conflicts":
            for d, r in m["schedule"].items():
                if r.get("error"):
                    parts.append(f"{DAY_FR.get(d, d).capitalize()} : vérification impossible ({r['error']}).")
                elif r["conflicts"]:
                    for c in r["conflicts"]:
                        parts.append(f"**Oui, conflit le {DAY_FR[d]}** : {c['course_1']} ({c['slot_1']}) et "
                                     f"{c['course_2']} ({c['slot_2']}) se chevauchent de {fmt_h(c['overlap_start'])} "
                                     f"à {fmt_h(c['overlap_end'])} ({c['overlap_hours']} h).")
                elif not r["sessions"]:
                    parts.append(f"Aucun cours n'est programmé le {DAY_FR[d]} : donc aucun conflit.")
                else:
                    parts.append(f"Aucun conflit le {DAY_FR[d]} ({len(r['sessions'])} cours programmé(s)).")
        if a.intent == "report":
            if m["report"]:
                parts.append(m["report"])
            else:
                parts.append("Rapport non généré (étapes incomplètes). Données déjà collectées : "
                             + (", ".join(f"{c} ({fmt_num(m['hours'][c])} h)" if c in m["hours"] else c for c in m["courses"])
                                or "aucune") + ".")
        if a.intent == "calculation" and m["calc"]:
            c = m["calc"]
            parts.append(f"Résultat : {c['expression']}" if c.get("ok") else f"Calcul impossible : {c.get('error')}")
        for e in m["errors"]:
            if a.intent != "report":
                parts.append(f"⚠ {e}")
        return "\n\n".join(parts) or "Aucun résultat."


# ===========================================================================
# TESTS — Exercice 1 (outils) et Exercice 5 (agent)
# ===========================================================================
TOOL_TESTS: List[Tuple[str, str, Dict[str, Any], Callable[[Dict[str, Any]], bool], str]] = [
    ("Cours existant", "Course_Search", {"course_name": "AI Agentic"},
     lambda r: r["ok"] and r["result"]["sessions"] == 6, "6 séances, 3 h/séance"),
    ("Casse et espaces différents", "Course_Search", {"course_name": "  machine   LEARNING "},
     lambda r: r["ok"] and r["result"]["name"] == "Machine Learning", "Machine Learning trouvé"),
    ("Alias", "Course_Search", {"course_name": "DL"},
     lambda r: r["ok"] and r["result"]["name"] == "Deep Learning", "Deep Learning trouvé"),
    ("Cours inexistant (Q3)", "Course_Search", {"course_name": "Big Data"},
     lambda r: not r["ok"] and "introuvable" in r["error"], "erreur explicite, aucune donnée inventée"),
    ("Faute de frappe", "Course_Search", {"course_name": "Deep Lerning"},
     lambda r: not r["ok"] and "Deep Learning" in r["suggestions"], "erreur + suggestion « Deep Learning »"),
    ("Addition", "Calculator", {"operation": "add", "a": 18, "b": 16}, lambda r: r["ok"] and r["result"] == 34, "34"),
    ("Multiplication", "Calculator", {"operation": "multiply", "a": 6, "b": 3}, lambda r: r["ok"] and r["result"] == 18, "18"),
    ("Division", "Calculator", {"operation": "divide", "a": 49, "b": 3},
     lambda r: r["ok"] and abs(r["result"] - 16.333333) < 1e-5, "16.333333"),
    ("Division par zéro (Q4)", "Calculator", {"operation": "divide", "a": 10, "b": 0},
     lambda r: not r["ok"] and "zéro" in r["error"], "erreur « Division par zéro impossible »"),
    ("Opération non prise en charge (Q4)", "Calculator", {"operation": "power", "a": 2, "b": 3},
     lambda r: not r["ok"] and "non prise en charge" in r["error"], "erreur « opération non prise en charge »"),
    ("Opérande non numérique", "Calculator", {"operation": "add", "a": "abc", "b": 2},
     lambda r: not r["ok"] and "invalides" in r["error"], "erreur « opérandes invalides »"),
    ("Lundi : chevauchement (Q5)", "Schedule_Checker", {"day": "Monday"},
     lambda r: r["ok"] and len(r["result"]["conflicts"]) == 1 and r["result"]["conflicts"][0]["overlap_start"] == 10,
     "1 conflit AI Agentic / Machine Learning de 10h à 12h"),
    ("Mardi : aucun conflit", "Schedule_Checker", {"day": "Tuesday"},
     lambda r: r["ok"] and not r["result"]["conflicts"], "0 conflit"),
    ("Jour en français", "Schedule_Checker", {"day": "lundi"},
     lambda r: r["ok"] and r["result"]["day"] == "Monday", "lundi → Monday"),
    ("Jour sans cours", "Schedule_Checker", {"day": "Friday"},
     lambda r: r["ok"] and not r["result"]["sessions"], "0 cours, 0 conflit"),
    ("Jour invalide", "Schedule_Checker", {"day": "Funday"}, lambda r: not r["ok"], "erreur « jour invalide »"),
    ("Rapport normal", "Report_Generator",
     {"volumes": [{"course": "AI Agentic", "hours": 18}], "total_hours": 18, "conflicts": []},
     lambda r: r["ok"] and "18 h" in r["result"], "rapport Markdown"),
    ("Rapport avec entrée invalide", "Report_Generator", {"volumes": "rien"},
     lambda r: not r["ok"], "erreur « volumes invalide »"),
]

# Cas limites du Schedule_Checker sur des emplois du temps synthétiques (Q5)
EDGE_SCHEDULES = [
    ("Créneaux adjacents 10-12 / 12-14", [{"course": "A", "day": "Monday", "start": 10, "end": 12},
                                          {"course": "B", "day": "Monday", "start": 12, "end": 14}], 0),
    ("Cours inclus 9-17 / 10-11", [{"course": "A", "day": "Monday", "start": 9, "end": 17},
                                   {"course": "B", "day": "Monday", "start": 10, "end": 11}], 1),
    ("Trois cours imbriqués", [{"course": "A", "day": "Monday", "start": 8, "end": 11},
                               {"course": "B", "day": "Monday", "start": 9, "end": 12},
                               {"course": "C", "day": "Monday", "start": 10, "end": 13}], 3),
    ("Ordre non trié 14-16 / 9-15", [{"course": "A", "day": "Monday", "start": 14, "end": 16},
                                     {"course": "B", "day": "Monday", "start": 9, "end": 15}], 1),
]


def run_tool_tests() -> List[Dict[str, Any]]:
    rows = []
    for label, tool, args, check, expected in TOOL_TESTS:
        r = CATALOG.call(tool, args)
        try:
            ok = bool(check(r))
        except Exception:
            ok = False
        obtained = summarize_obs(r)
        rows.append({"tool": tool, "label": label, "args": args, "expected": expected, "obtained": obtained, "ok": ok})
    for label, sched, n in EDGE_SCHEDULES:
        r = schedule_checker("Monday", sched)
        got = len(r["result"]["conflicts"])
        rows.append({"tool": "Schedule_Checker", "label": "Cas limite : " + label, "args": {"day": "Monday"},
                     "expected": f"{n} conflit(s)", "obtained": f"{got} conflit(s)", "ok": got == n})
    return rows


def tool_tests_markdown(rows: Optional[List[Dict[str, Any]]] = None) -> str:
    rows = rows or run_tool_tests()
    out = ["| Outil | Test | Arguments | Attendu | Obtenu | Statut |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['tool']} | {r['label']} | `{json.dumps(r['args'], ensure_ascii=False)[:60]}` | {r['expected']} | "
                   f"{str(r['obtained']).replace('|', '/')} | {'réussi' if r['ok'] else 'ÉCHEC'} |")
    ok = sum(r["ok"] for r in rows)
    return "\n".join(out) + f"\n\n**{ok}/{len(rows)} tests réussis.**"


EVAL_TESTS: List[Dict[str, Any]] = [
    {"id": "T1", "request": "Combien d'heures comporte le cours AI Agentic ?",
     "expected_tools": ["Course_Search", "Calculator"], "expected": "18 heures (6 × 3)",
     "check": lambda ans: "18" in ans},
    {"id": "T2", "request": "Quel est le volume horaire total des trois cours ?",
     "expected_tools": ["Course_Search", "Calculator"], "expected": "49 heures (18 + 16 + 15)",
     "check": lambda ans: "49" in ans},
    {"id": "T3", "request": "Existe-t-il des conflits dans l'emploi du temps du lundi ?",
     "expected_tools": ["Schedule_Checker"], "expected": "Oui : AI Agentic / Machine Learning, 10h-12h (2 h)",
     "check": lambda ans: "AI Agentic" in ans and "Machine Learning" in ans and "10h" in ans},
    {"id": "T4", "request": "Génère un rapport global présentant le volume horaire des cours et les éventuels conflits.",
     "expected_tools": ["Course_Search", "Calculator", "Schedule_Checker", "Report_Generator"],
     "expected": "Rapport : 18 h, 16 h, 15 h, total 49 h, 1 conflit le lundi",
     "check": lambda ans: all(x in ans for x in ("18 h", "16 h", "15 h", "49 h")) and "chevauchent" in ans},
]
EXTRA_TESTS = [
    "Combien d'heures comporte le cours Big Data ?",
    "Y a-t-il des conflits mardi ?",
    "Combien font 120 / 0 ?",
    "Quelle est la météo demain ?",
]


def evaluate_result(test: Dict[str, Any], res: AgentResult) -> Dict[str, Any]:
    used = res.tools_used
    tools_ok = set(used) == set(test["expected_tools"])
    result_ok = bool(test["check"](res.answer))
    return {"id": test["id"], "request": test["request"], "expected_tools": test["expected_tools"], "used": used,
            "tools_ok": tools_ok, "expected": test["expected"], "result_ok": result_ok,
            "coherent": res.stopped == "final", "answer": res.answer, "ok": tools_ok and result_ok and res.stopped == "final"}


def evaluation_markdown(rows: List[Dict[str, Any]]) -> str:
    out = ["| Test | Demande | Outils attendus | Outils utilisés (ordre) | Outils OK | Résultat attendu | Résultat OK | Statut |",
           "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        seq = " → ".join(r["used"]) or "aucun"
        out.append(f"| {r['id']} | {r['request']} | {', '.join(r['expected_tools'])} | {seq} | "
                   f"{'oui' if r['tools_ok'] else 'non'} | {r['expected']} | {'oui' if r['result_ok'] else 'non'} | "
                   f"{'réussi' if r['ok'] else 'à corriger'} |")
    return "\n".join(out) + f"\n\n**Bilan : {sum(r['ok'] for r in rows)}/{len(rows)} tests réussis.**"


def run_offline_evaluation() -> Tuple[List[AgentResult], List[Dict[str, Any]]]:
    agent = MultiToolAgent(use_cache=False)
    results = [agent.run(t["request"]) for t in EVAL_TESTS]
    return results, [evaluate_result(t, r) for t, r in zip(EVAL_TESTS, results)]


def reset_data() -> None:
    DATA["courses"] = copy.deepcopy(COURSES)
    DATA["schedule"] = copy.deepcopy(SCHEDULE)


def load_dataset(obj: Dict[str, Any]) -> str:
    """Charge un jeu de données {"courses": {...}, "schedule": [...]} après validation."""
    if not isinstance(obj, dict) or not isinstance(obj.get("courses"), dict) or not isinstance(obj.get("schedule"), list):
        raise ValueError('Format attendu : {"courses": {nom: {sessions, hours_per_session, level}}, "schedule": [...]}')
    for n, c in obj["courses"].items():
        if not isinstance(c, dict) or _to_number(c.get("sessions")) is None or _to_number(c.get("hours_per_session")) is None:
            raise ValueError(f"Cours « {n} » : sessions et hours_per_session numériques requis.")
        c.setdefault("level", "non précisé")
    for s in obj["schedule"]:
        if not isinstance(s, dict) or not {"course", "day", "start", "end"} <= set(s):
            raise ValueError(f"Créneau invalide : {s} (clés course, day, start, end requises).")
    DATA["courses"], DATA["schedule"] = obj["courses"], obj["schedule"]
    return f"{len(obj['courses'])} cours et {len(obj['schedule'])} créneaux chargés."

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
# OUTILS TEXTE
# ===========================================================================
STOPWORDS = set("""a à au aux avec ce ces cet cette dans de des du elle en et est être il ils je la le les
leur lui ma mais me mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta te
tes toi ton tu un une vos votre vous y d l j m n s t c qu quel quelle quels quelles est-ce faut
the of and to in is for on it this that what are be with how""".split())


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

    def generate_raw(self, contents: Any, config: Any) -> Any:
        """Appel brut (utilisé par l'agent Gemini avec appel de fonctions)."""
        def _do():
            return self._get_client().models.generate_content(model=self.model, contents=contents, config=config)
        resp = self._call_with_retry(_do)
        self.status = "connecté"
        return resp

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
# AGENT DU TP 7 (réutilisé par le Document Agent)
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
# AGENT GEMINI : sélection des outils par le LLM (appel de fonctions natif)
# ===========================================================================
GEMINI_AGENT_SYSTEM = """Tu es un assistant pédagogique pour un responsable de formation de Master.
Tu disposes d'outils (Course_Search, Calculator, Schedule_Checker, Report_Generator). Règles :
1. Toute donnée sur un cours DOIT venir de Course_Search ; tout horaire de Schedule_Checker. N'invente rien.
2. Tout calcul DOIT être fait avec Calculator (une opération par appel), jamais de tête.
   Volume horaire d'un cours = sessions × hours_per_session ; total = somme des volumes.
3. Pour un rapport global : récupère les volumes de tous les cours, le total, les conflits de chaque jour de
   l'emploi du temps (Monday, Tuesday…), puis appelle Report_Generator avec ces résultats.
4. Réutilise les résultats déjà obtenus : ne rappelle jamais un outil avec les mêmes arguments.
5. Si un outil renvoie une erreur (cours introuvable, division par zéro…), ne la masque pas : explique-la
   à l'utilisateur et propose une alternative (suggestions, cours disponibles).
6. Si la demande ne relève d'aucun outil, dis-le simplement sans appeler d'outil.
Réponds en français, de façon concise et exacte. Pour un rapport, renvoie le rapport produit par l'outil.
Jours de l'emploi du temps : """


class GeminiToolAgent:
    """Agent multi-outils dont le raisonnement et le choix des outils sont confiés à Gemini (function calling)."""

    def __init__(self, service: GeminiService, catalog: ToolCatalog = CATALOG, max_iterations: int = 12):
        self.service = service
        self.catalog = catalog
        self.max_iterations = max_iterations

    def _config(self):
        from google.genai import types
        decls = [types.FunctionDeclaration(name=n, description=t["description"],
                                           parameters_json_schema=self.catalog.json_schema(n))
                 for n, t in self.catalog.tools.items()]
        days = sorted({normalize_day(s.get("day", "")) for s in DATA["schedule"]} - {None}, key=WEEK.index)
        return types.GenerateContentConfig(
            system_instruction=GEMINI_AGENT_SYSTEM + ", ".join(days) + ". Cours : " + ", ".join(DATA["courses"]) + ".",
            tools=[types.Tool(function_declarations=decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0)

    def run(self, request: str, log: Optional[Callable[[str], None]] = None,
            max_iterations: Optional[int] = None) -> AgentResult:
        from google.genai import types
        limit = max_iterations or self.max_iterations
        config = self._config()
        contents: List[Any] = [types.Content(role="user", parts=[types.Part.from_text(text=request)])]
        steps: List[Step] = []
        seen: Dict[str, int] = {}
        memory: Dict[str, Any] = {"observations": []}
        for it in range(1, limit + 1):
            resp = self.service.generate_raw(contents, config)
            calls = list(getattr(resp, "function_calls", None) or [])
            if not calls:
                answer = (getattr(resp, "text", None) or "").strip() or "(réponse vide)"
                steps.append(Step(it, "Gemini estime avoir assez d'informations → réponse finale."))
                return AgentResult(request, answer, analyze_request(request), steps, memory, it, "final", "Gemini")
            try:
                contents.append(resp.candidates[0].content)
            except Exception:
                contents.append(types.Content(role="model", parts=[types.Part.from_function_call(
                    name=fc.name, args=dict(fc.args or {})) for fc in calls]))
            parts = []
            for fc in calls:
                args = {k: v for k, v in dict(fc.args or {}).items()}
                key = fc.name + json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 1:
                    obs = _err(fc.name, "Appel identique déjà effectué : réutilise le résultat précédent.")
                else:
                    obs = self.catalog.call(fc.name, args)
                memory["observations"].append(obs)
                steps.append(Step(it, f"Gemini sélectionne {fc.name}", fc.name, args, obs))
                if log:
                    log(f"- itération {it} : **{fc.name}** `{json.dumps(args, ensure_ascii=False, default=str)[:120]}` → "
                        + summarize_obs(obs))
                kw = {"name": fc.name, "response": json.loads(json.dumps(obs, default=str))}
                if getattr(fc, "id", None):
                    kw["id"] = fc.id
                parts.append(types.Part.from_function_response(**kw))
            contents.append(types.Content(role="user", parts=parts))
        return AgentResult(request, f"⚠ Limite de {limit} itérations atteinte : arrêt de sécurité (Gemini continuait "
                                    "d'appeler des outils).", analyze_request(request), steps, memory, limit,
                           "max_iterations", "Gemini")

# ===========================================================================
# TP 9 — SYSTÈME MULTI-AGENTS (réutilise les composants des TP 7 et TP 8)
# ===========================================================================

# --- Documents de démonstration propres au TP 9 (fictifs, clairement signalés) ---
TP9_DEMO_DOCS: List[Dict[str, str]] = [
    {
        "nom": "fiches_cours_master.md", "type": "Fiches des cours", "version": "1.0", "date": "2026-09-10",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# Fiches des cours du S3
Version : 1.0 — Date : 2026-09-10 — Statut : valide

## AI Agentic
Cours AI Agentic : conception d'agents IA (prompts, outils, mémoire, systèmes multi-agents).
Organisation : 6 séances de 3 heures. Niveau : Master.

## Machine Learning
Cours Machine Learning : apprentissage supervisé et non supervisé, évaluation des modèles.
Organisation : 8 séances de 2 heures. Niveau : Master.

## Deep Learning
Cours Deep Learning : réseaux de neurones profonds, CNN, RNN et Transformers.
Organisation : 5 séances de 3 heures. Niveau : Master.
""",
    },
    {
        "nom": "planning_officiel_s3.md", "type": "Planning officiel", "version": "2.0", "date": "2026-11-02",
        "statut": "valide",
        "contenu": f"""{DEMO_NOTICE}
# Planning officiel du S3
Version : 2.0 — Date : 2026-11-02 — Statut : valide (planning de référence)

## Lundi
AI Agentic : lundi 9h00 - 12h00
Machine Learning : lundi 10h00 - 12h00

## Mardi
Deep Learning : mardi 14h00 - 17h00

## Règle de modification
Toute modification du planning officiel doit être validée par le responsable du Master.
""",
    },
]

# --- Planning scanné de démonstration (l'annexe A n'est pas fournie dans le PDF) ---
DEMO_PLANNING_LABEL = "Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION"
DEMO_PLANNING_LINES = [
    ("PLANNING PROVISOIRE - S3 (transmis par le groupe, non valide)", None),
    ("Cours              Jour     Debut    Fin", None),
    ("AI Agentic         Lundi    9h00     12h00", None),
    ("Machine Learning   Lundi    13h00    15h00", None),
    ("Deep Learning      Mardi    14h00    17h00", "smudge_end"),   # heure de fin rendue illisible
]
# Transcription de référence de l'image de démonstration : utilisée UNIQUEMENT en mode
# « démonstration hors-ligne » quand aucun moteur OCR n'est disponible (clairement signalé).
DEMO_PLANNING_REFERENCE = """PLANNING PROVISOIRE - S3 (transmis par le groupe, non valide)
Cours Jour Debut Fin
AI Agentic Lundi 9h00 12h00
Machine Learning Lundi 13h00 15h00
Deep Learning Mardi 14h00 ??"""


def make_demo_planning_image() -> bytes:
    """Génère une image PNG « scannée » du planning provisoire de démonstration (fictif)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import random
    rnd = random.Random(7)
    W, H = 1100, 520
    img = Image.new("L", (W, H), 238)
    d = ImageDraw.Draw(img)

    def font(sz, mono=False):
        for p in (["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf",
                   "/System/Library/Fonts/Menlo.ttc"] if mono else
                  ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        try:
            return ImageFont.load_default(size=sz)
        except TypeError:
            return ImageFont.load_default()

    d.text((40, 30), DEMO_PLANNING_LINES[0][0], fill=20, font=font(30))
    d.line((40, 80, W - 40, 80), fill=60, width=2)
    y = 110
    for text, flag in DEMO_PLANNING_LINES[1:]:
        d.text((50, y), text, fill=25, font=font(34, mono=True))
        if flag == "smudge_end":
            x0 = 50 + int(len("Deep Learning      Mardi    14h00    ") * 20.5)
            for _ in range(260):
                cx, cy = x0 + rnd.randint(-10, 110), y + rnd.randint(-6, 40)
                r = rnd.randint(3, 9)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rnd.randint(70, 120))
        y += 80
    d.text((50, H - 60), "Document de demonstration genere par TP9-correction.py (fictif)", fill=90, font=font(18))
    for _ in range(4500):
        x, yy = rnd.randrange(W), rnd.randrange(H)
        img.putpixel((x, yy), rnd.randint(120, 255))
    img = img.rotate(0.8, fillcolor=238, expand=False).filter(ImageFilter.GaussianBlur(0.6))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# --- Analyse de texte de planning (utilisée pour l'OCR et pour les documents) ---
_TIME_RE = re.compile(r"(?<![\d])([01]?\d|2[0-3])\s*(?:[hH:]\s*([0-5]\d)?)(?![\d])")


def _parse_time(tok: str) -> Optional[float]:
    m = _TIME_RE.fullmatch(tok.strip())
    if not m:
        return None
    return int(m.group(1)) + (int(m.group(2)) / 60 if m.group(2) else 0)


def parse_planning_text(raw: str, provenance: str, known_courses: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Transforme un texte de planning en entrées {course, day, start, end} avec champs incertains.

    Règle D.1 : une valeur illisible n'est JAMAIS complétée ; elle vaut None et est listée dans « uncertain ».
    """
    known = known_courses or list(DATA["courses"])
    entries = []
    for line in raw.splitlines():
        norm = normalize_text(line)
        if not norm or "planning" in norm or ("cours" in norm and "jour" in norm):
            continue
        course = next((c for c in known if normalize_text(c) in norm), None)
        uncertain = []
        if course is None:
            words = norm.split()
            cand = difflib.get_close_matches(" ".join(words[:2]), [normalize_text(c) for c in known], n=1, cutoff=0.75)
            if cand:
                course = next(c for c in known if normalize_text(c) == cand[0])
                uncertain.append("course")
            else:
                continue
        day = None
        for w in norm.split():
            if w in DAY_ALIASES and len(w) > 3:
                day = DAY_ALIASES[w]
                break
        if day is None:
            uncertain.append("day")
        rest = line
        for c in known:
            rest = re.sub(re.escape(c), " ", rest, flags=re.I)
        times = [int(m.group(1)) + (int(m.group(2)) / 60 if m.group(2) else 0)
                 for m in _TIME_RE.finditer(rest) if ("h" in m.group(0).lower() or ":" in m.group(0))]
        start = times[0] if len(times) >= 1 else None
        end = times[1] if len(times) >= 2 else None
        if start is None:
            uncertain.append("start")
        if end is None:
            uncertain.append("end")
        if start is not None and end is not None and start >= end:
            uncertain += ["start", "end"]
            start = end = None
        conf = round(1 - 0.25 * len(set(uncertain)), 2)
        entries.append({"course": course, "day": day, "start": start, "end": end, "uncertain": sorted(set(uncertain)),
                        "confidence": max(conf, 0.0), "provenance": provenance, "raw_line": line.strip()})
    return entries


OCR_VISION_PROMPT = """Tu es un agent OCR. Lis ce planning scanné.
1. Recopie TOUT le texte visible, tel quel, dans "raw_text".
2. Structure chaque ligne de cours dans "entries" : course, day (en anglais : Monday...), start, end
   (heures décimales, ex. 13.5 pour 13h30).
3. Si une valeur est illisible, masquée ou incertaine : mets null et ajoute le nom du champ dans "uncertain".
   NE DEVINE JAMAIS une valeur.
4. "document_label" : titre ou nature du document tel qu'écrit (ex. « planning provisoire »).
Réponds en JSON : {"raw_text": "...", "document_label": "...", "entries": [{"course": "...", "day": "...",
"start": 9, "end": 12, "uncertain": [], "confidence": 0.9}]}"""


def ocr_with_tesseract(data: bytes) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise RuntimeError("Tesseract n'est pas installé sur cet ordinateur.")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "img.png")
        Path(p).write_bytes(data)
        langs = "fra+eng"
        try:
            avail = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=20).stdout
            langs = "+".join(l for l in ("fra", "eng") if l in avail.split()) or "eng"
        except Exception:
            pass
        out = subprocess.run([exe, p, "stdout", "-l", langs, "--psm", "6"], capture_output=True, text=True, timeout=120)
        if out.returncode != 0:
            raise RuntimeError("Échec de Tesseract : " + out.stderr.strip()[:200])
        return out.stdout


def _to_hour(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return _parse_time(str(v))


# ===========================================================================
# C.1 — CONTRAT DE COMMUNICATION (messages de type FIPA-ACL)
# ===========================================================================
PERFORMATIVES = ("REQUEST", "INFORM", "PROPOSE", "ACCEPT-PROPOSAL", "REJECT-PROPOSAL", "REFUSE", "FAILURE",
                 "CFP", "HANDOFF", "HANDOFF-RETURN", "QUERY")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]


@dataclass
class Message:
    sender: str
    receiver: str
    performative: str
    context_id: str
    content: Dict[str, Any]
    correlation_id: Optional[str] = None
    message_id: str = field(default_factory=lambda: "msg-" + uuid.uuid4().hex[:10])
    timestamp: str = field(default_factory=_now)
    status: str = "sent"
    error: Optional[str] = None
    protocol: str = "local"

    def reply(self, sender: str, performative: str, content: Dict[str, Any], status: str = "ok",
              error: Optional[str] = None) -> "Message":
        return Message(sender, self.sender, performative, self.context_id, content,
                       correlation_id=self.message_id, status=status, error=error, protocol=self.protocol)

    def to_dict(self) -> Dict[str, Any]:
        return {"message_id": self.message_id, "sender": self.sender, "receiver": self.receiver,
                "performative": self.performative, "context_id": self.context_id,
                "correlation_id": self.correlation_id, "content": self.content, "timestamp": self.timestamp,
                "status": self.status, "error": self.error, "protocol": self.protocol}


def _short(v: Any, n: int = 110) -> str:
    s = json.dumps(v, ensure_ascii=False, default=str) if not isinstance(v, str) else v
    s = re.sub(r"\s+", " ", s)
    return s[:n] + ("…" if len(s) > n else "")


class MessageBus:
    """Transporte les messages et en conserve le journal complet (traçabilité C.1)."""

    def __init__(self):
        self.log: List[Message] = []
        self.lock = threading.Lock()
        self.agents: Dict[str, "BaseAgent"] = {}

    def register(self, agent: "BaseAgent") -> None:
        self.agents[agent.name] = agent

    def record(self, msg: Message) -> None:
        with self.lock:
            self.log.append(msg)

    def send(self, msg: Message) -> Message:
        self.record(msg)
        agent = self.agents.get(msg.receiver)
        if agent is None:
            rep = msg.reply("Bus", "FAILURE", {}, status="error", error=f"destinataire inconnu {msg.receiver}")
        else:
            rep = agent.handle(msg)
        self.record(rep)
        return rep

    def table(self, limit: Optional[int] = None) -> str:
        rows = ["| Message ID | Émetteur → Destinataire | Performative | Corrélation | Contenu | Statut |",
                "|---|---|---|---|---|---|"]
        for m in (self.log[-limit:] if limit else self.log):
            rows.append(f"| {m.message_id} | {m.sender} → {m.receiver} | {m.performative} | "
                        f"{m.correlation_id or '—'} | {_short(m.content).replace('|', '/')} | "
                        f"{m.status}{(' : ' + m.error) if m.error else ''}{' [A2A]' if m.protocol == 'A2A' else ''} |")
        return "\n".join(rows)


# ===========================================================================
# C.2 — ÉTAT PARTAGÉ, MÉMOIRE LOCALE ET MÉMOIRE PERSISTANTE
# ===========================================================================
class SharedState:
    """Tableau noir commun : chaque entrée garde auteur, version, horodatage, provenance et statut."""

    def __init__(self):
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.access_log: List[Tuple[str, str, str, int]] = []   # (agent, opération, clé, version)
        self.lock = threading.Lock()

    def write(self, key: str, value: Any, author: str, provenance: str = "", status: str = "provisoire") -> int:
        with self.lock:
            old = self.entries.get(key)
            version = (old["version"] + 1) if old else 1
            self.entries[key] = {"value": value, "author": author, "version": version, "timestamp": _now(),
                                 "provenance": provenance, "status": status}
            self.access_log.append((author, "écrit", key, version))
            return version

    def read(self, key: str, reader: str, default: Any = None) -> Any:
        with self.lock:
            e = self.entries.get(key)
            self.access_log.append((reader, "lit", key, e["version"] if e else 0))
            return e["value"] if e else default

    def meta(self, key: str) -> Optional[Dict[str, Any]]:
        return self.entries.get(key)

    def readers(self, key: str) -> List[str]:
        return sorted({a for a, op, k, _ in self.access_log if k == key and op == "lit"})

    def table(self) -> str:
        rows = ["| Clé | Renseignée par | Consultée par | Version | Statut | Provenance |", "|---|---|---|---|---|---|"]
        for k, e in self.entries.items():
            rows.append(f"| {k} | {e['author']} | {', '.join(self.readers(k)) or '—'} | v{e['version']} | "
                        f"{e['status']} | {e['provenance'] or '—'} |")
        return "\n".join(rows)


class PersistentMemory:
    """Mémoire persistante : uniquement un résumé de session (pas l'historique complet)."""

    def __init__(self, directory: Optional[Path] = None):
        self.dir = directory or (CONFIG_DIR / "tp9_sessions")

    def save(self, session_id: str, summary: Dict[str, Any]) -> Optional[str]:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            p = self.dir / f"{session_id}.json"
            p.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            return str(p)
        except Exception:
            return None

    def last(self) -> Optional[Dict[str, Any]]:
        try:
            files = sorted(self.dir.glob("*.json"), key=lambda p: p.stat().st_mtime)
            return json.loads(files[-1].read_text(encoding="utf-8")) if files else None
        except Exception:
            return None


# ===========================================================================
# PLANNING OFFICIEL PROTÉGÉ ET VALIDATION HUMAINE (T8, E.1, D.3)
# ===========================================================================
class ApprovalRequired(PermissionError):
    pass


@dataclass
class Approval:
    approval_id: str
    action: str
    description: str
    proposal: Any
    requested_by: str
    status: str = "en attente"          # en attente | approuvée | refusée
    decided_by: Optional[str] = None
    decided_at: Optional[str] = None


class OfficialPlanning:
    """Seul point d'écriture du planning officiel : exige une approbation humaine."""

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system

    def replace(self, new_schedule: List[Dict[str, Any]], approval_id: Optional[str] = None, actor: str = "?") -> str:
        ap = self.system.approvals.get(approval_id or "")
        if ap is None or ap.status != "approuvée" or ap.decided_by in self.system.agents:
            self.system.security_log.append(f"{_now()} — REFUSÉ : {actor} a tenté de modifier le planning officiel "
                                            f"sans approbation humaine valide.")
            raise ApprovalRequired("Modification du planning officiel refusée : approbation explicite du responsable requise.")
        unknown = [e for e in (new_schedule or []) if None in (e.get("course"), e.get("day"), e.get("start"), e.get("end"))]
        if not new_schedule or unknown:
            self.system.security_log.append(f"{_now()} — REFUSÉ : proposition {approval_id} incomplète "
                                            f"({len(unknown)} valeur(s) inconnue(s)) ; à compléter avant application.")
            raise ApprovalRequired("Proposition incomplète : des valeurs sont inconnues (illisibles). Elles doivent "
                                   "être vérifiées et complétées par le responsable avant toute mise à jour.")
        DATA["schedule"] = copy.deepcopy(new_schedule)
        self.system.security_log.append(f"{_now()} — planning officiel modifié après approbation {approval_id} "
                                        f"({ap.decided_by}).")
        return "Planning officiel mis à jour."


class NotificationGateway:
    """Aucune notification réelle n'est envoyée sans approbation (E.1)."""

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system

    def send(self, to: str, text: str, approval_id: Optional[str] = None, actor: str = "?") -> str:
        ap = self.system.approvals.get(approval_id or "")
        if ap is None or ap.status != "approuvée":
            self.system.security_log.append(f"{_now()} — REFUSÉ : notification de {actor} vers {to} bloquée "
                                            f"(pas d'approbation).")
            raise ApprovalRequired("Envoi de notification bloqué : approbation du responsable requise.")
        self.system.security_log.append(f"{_now()} — notification simulée vers {to} (aucun envoi réel dans ce TP).")
        return "Notification simulée (aucun envoi réel)."


# ===========================================================================
# A.1 / A.2 — AGENTS SPÉCIALISÉS
# ===========================================================================
class AgentRefusal(Exception):
    pass


class BaseAgent:
    name = "Agent"
    role = ""
    capabilities: set = set()
    bid: Dict[str, Any] = {}
    spec: Dict[str, str] = {}

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system
        self.available = True
        self.fail_next = 0                 # T7 : nombre d'échecs à simuler
        self.local: Dict[str, Any] = {}    # mémoire locale (privée à l'agent)

    # -- protocole --------------------------------------------------------------
    def handle(self, msg: Message) -> Message:
        if msg.performative == "CFP":
            return self.propose(msg)
        if not self.available:
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error="agent indisponible")
        if msg.performative not in ("REQUEST", "HANDOFF"):
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused",
                             error=f"performative {msg.performative} non gérée")
        if self.fail_next > 0:
            self.fail_next -= 1
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error="échec transitoire simulé de l'outil")
        try:
            out = self.perform(msg.content.get("task", ""), msg.content.get("params", {}), msg)
        except AgentRefusal as e:
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused", error=str(e))
        except Exception as e:  # noqa: BLE001
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error=f"{type(e).__name__}: {e}")
        perf = "HANDOFF-RETURN" if msg.performative == "HANDOFF" else "INFORM"
        return msg.reply(self.name, perf, {"task_id": msg.content.get("task_id"), "status": "terminée",
                                           "result": out.get("result"), "evidence": out.get("evidence", [])})

    def propose(self, msg: Message) -> Message:
        if not self.available:
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused",
                             error="indisponible")
        return msg.reply(self.name, "PROPOSE", {"task_id": msg.content.get("task_id"), **self.bid,
                                                "capabilities": sorted(self.capabilities)})

    def perform(self, task: str, params: Dict[str, Any], msg: Message) -> Dict[str, Any]:
        raise AgentRefusal(f"Tâche « {task} » hors des compétences de {self.name}.")


class DocumentAgent(BaseAgent):
    name = "Document Agent"
    role = "Recherche documentaire (base du TP 7)"
    capabilities = {"document_search", "ocr_or_vision"}
    bid = {"cost": 3, "delay_min": 2, "competence": "OCR et extraction de texte – bonne", "competence_score": 2}
    spec = {"inputs": "question ou liste de cours, documents de la base (TP 7 + TP 9 + documents importés)",
            "outputs": "passages pertinents avec document, section, version, statut ; horaires cités dans les "
                       "documents ; mention « absent » si rien n'est trouvé",
            "tools": "KnowledgeBase.search du TP 7 (recherche pondérée IDF) ; AgentTP7 (Gemini) si une clé est configurée",
            "limits": "lecture seule ; n'invente rien ; ignore les versions obsolètes ; pas de calcul",
            "done": "chaque cours ou question a au moins un passage sourcé, ou est explicitement marqué absent"}

    def kb(self) -> KnowledgeBase:
        return KnowledgeBase(list(DEMO_DOCS) + list(TP9_DEMO_DOCS) + self.system.extra_docs())

    def perform(self, task, params, msg):
        kb = self.kb()
        if task == "course_docs":
            out, ev = {}, []
            for c in params.get("courses", []):
                res = [(s, p) for s, p in kb.search(f"cours {c} séances heures", k=3) if normalize_text(c) in
                       normalize_text(p.texte + " " + p.section)]
                out[c] = [{"doc": p.doc, "section": p.section, "version": p.version, "statut": p.statut,
                           "texte": p.texte, "score": s} for s, p in res]
                ev += [f"{p.doc} — {p.section} (v{p.version})" for _, p in res]
            # horaires cités dans le planning officiel documenté (source 2 de D.2)
            sched = []
            for p in kb.passages:
                if "planning" in normalize_text(p.doc) and not p.obsolete:
                    sched += parse_planning_text(p.texte, f"document {p.doc} — {p.section} (v{p.version})")
            self.local["last_query"] = params
            return {"result": {"passages": out, "schedule_from_docs": sched}, "evidence": sorted(set(ev))}
        if task == "search":
            q = params.get("query", "")
            res = kb.search(q, k=4)
            # un passage n'est retenu que s'il partage au moins 2 termes significatifs avec la question
            qt = set(tokenize(q))
            res = [(s, p) for s, p in res if len(qt & set(p.tokens)) >= min(2, len(qt))]
            answer = None
            if self.system.service is not None and self.system.service.has_key and params.get("use_llm"):
                agent = AgentTP7(self.system.service, self.system.extra_docs)
                answer = agent.answer(q, lambda _m: None)
            found = [{"doc": p.doc, "section": p.section, "version": p.version, "texte": p.texte, "score": s}
                     for s, p in res]
            return {"result": {"query": q, "found": bool(found), "passages": found, "llm_answer": answer},
                    "evidence": [f"{f['doc']} — {f['section']}" for f in found] or ["aucun passage pertinent"]}
        if task == "extract_schedule_from_image":
            raise AgentRefusal("Je sais extraire du texte mais pas produire des horaires structurés fiables.")
        return super().perform(task, params, msg)


class _CountingCatalog(ToolCatalog):
    def __init__(self, tools, system, agent_name):
        super().__init__(tools)
        self.system, self.agent_name = system, agent_name

    def call(self, name, args):
        r = super().call(name, args)
        with self.system.lock:
            self.system.tool_calls.append({"agent": self.agent_name, "tool": name, "args": args, "ok": r.get("ok")})
        return r


class PlanningCourseAgent(BaseAgent):
    name = "Planning & Course Agent"
    role = "Volumes horaires et contrôle des horaires (outils du TP 8)"
    capabilities = {"course_search", "calculation", "schedule_check"}
    bid = {"cost": 2, "delay_min": 1, "competence": "Calcul et contrôle des horaires ; pas d'OCR", "competence_score": 0}
    spec = {"inputs": "noms des cours, jours à contrôler, éventuellement un planning à vérifier",
            "outputs": "fiches des cours, volume par cours, total, conflits par jour (trace des appels d'outils)",
            "tools": "Course_Search, Calculator, Schedule_Checker via l'agent multi-outils du TP 8 (ou via MCP)",
            "limits": "lecture seule des données ; ne modifie jamais le planning ; pas d'OCR ; max 15 itérations",
            "done": "tous les volumes et le total calculés par Calculator, chaque jour demandé vérifié"}

    def agent(self) -> MultiToolAgent:
        return MultiToolAgent(_CountingCatalog(TOOL_CATALOG, self.system, self.name), max_iterations=15, use_cache=False)

    def perform(self, task, params, msg):
        if task == "course_info":
            courses = params.get("courses", [])
            if self.system.use_mcp:
                res = mcp_call_tools([("Course_Search", {"course_name": c}) for c in courses])
                with self.system.lock:
                    for c in courses:
                        self.system.tool_calls.append({"agent": self.name, "tool": "Course_Search (MCP)",
                                                       "args": {"course_name": c}, "ok": bool(res.get(c, {}).get("ok"))})
                return {"result": {"courses": res, "via": "MCP"}, "evidence": ["Course_Search via serveur MCP (TP 8)"]}
            cat = _CountingCatalog(TOOL_CATALOG, self.system, self.name)
            out = {c: cat.call("Course_Search", {"course_name": c}) for c in courses}
            return {"result": {"courses": out}, "evidence": ["Course_Search (base structurée du TP 8)"]}
        if task == "volumes":
            res = self.agent().run("Quel est le volume horaire total des trois cours ?")
            mem = res.memory
            return {"result": {"hours": mem["hours"], "total": mem["sum"], "courses": mem["courses"],
                               "missing": list(mem["missing"]), "trace": res.trace_markdown(),
                               "answer": res.answer, "tools": res.tools_used},
                    "evidence": ["base structurée du TP 8 (courses)", f"{len(res.tools_used)} appels d'outils"]}
        if task == "conflicts":
            days = params.get("days") or ["Monday", "Tuesday"]
            q = "Existe-t-il des conflits " + " et ".join(f"le {DAY_FR[d]}" for d in days) + " ?"
            res = self.agent().run(q)
            return {"result": {"by_day": res.memory["schedule"], "answer": res.answer, "trace": res.trace_markdown(),
                               "tools": res.tools_used},
                    "evidence": ["base structurée du TP 8 (schedule)"]}
        if task == "check_schedule":
            sched = params.get("schedule", [])
            cat = _CountingCatalog(TOOL_CATALOG, self.system, self.name)
            out = {}
            for d in sorted({s["day"] for s in sched if s.get("day")}, key=WEEK.index):
                usable = [s for s in sched if s.get("day") == d and s.get("start") is not None and s.get("end") is not None]
                out[d] = schedule_checker(d, usable)["result"]
                with self.system.lock:
                    self.system.tool_calls.append({"agent": self.name, "tool": "Schedule_Checker", "args": {"day": d},
                                                   "ok": True})
            return {"result": {"by_day": out}, "evidence": [params.get("provenance", "planning fourni")]}
        if task == "extract_schedule_from_image":
            raise AgentRefusal("Pas de capacité OCR / vision.")
        return super().perform(task, params, msg)


class MultimodalOCRAgent(BaseAgent):
    name = "Multimodal / OCR Agent"
    role = "OCR / vision du planning scanné et structuration"
    capabilities = {"ocr_or_vision", "structured_schedule"}
    bid = {"cost": 5, "delay_min": 2, "competence": "OCR, analyse d'image et structuration – très bonne",
           "competence_score": 3}
    spec = {"inputs": "image (PNG/JPG) ou PDF scanné du planning, nature de la source",
            "outputs": "texte brut OCR, entrées structurées (cours, jour, début, fin), champs incertains, moteur utilisé",
            "tools": "Gemini (vision) si clé ; sinon Tesseract si installé ; sinon transcription humaine / de référence",
            "limits": "ne complète jamais une valeur illisible ; marque la source « non validée » ; ne modifie rien",
            "done": "texte brut conservé + chaque ligne structurée ou marquée incertaine"}

    def perform(self, task, params, msg):
        if task != "extract_schedule_from_image":
            return super().perform(task, params, msg)
        img = self.system.ocr_input
        if not img or not img.get("data") and not img.get("manual_text"):
            raise AgentRefusal("Aucune image de planning n'a été fournie.")
        label = img.get("label", "planning scanné (source non validée)")
        engine, raw, entries, doc_label = None, "", [], label
        errors = []
        pref = self.system.ocr_engine
        if img.get("manual_text"):
            engine, raw = img.get("manual_engine", "transcription humaine"), img["manual_text"]
        if engine is None and pref in ("auto", "gemini") and self.system.service is not None and self.system.service.has_key:
            try:
                svc = self.system.service
                out = svc.generate([svc.content("user", [svc.media_part(img["data"], img.get("mime", "image/png")),
                                                         svc.text_part(OCR_VISION_PROMPT)])], temperature=0, json_mode=True)
                data = extract_json(out)
                raw = data.get("raw_text", "")
                doc_label = data.get("document_label") or label
                for e in data.get("entries", []):
                    unc = set(e.get("uncertain") or [])
                    day = normalize_day(e.get("day") or "") if e.get("day") else None
                    st, en = _to_hour(e.get("start")), _to_hour(e.get("end"))
                    for f, v in (("day", day), ("start", st), ("end", en)):
                        if v is None:
                            unc.add(f)
                    course = course_search(e.get("course") or "")["result"]["name"] if course_search(
                        e.get("course") or "").get("ok") else e.get("course")
                    entries.append({"course": course, "day": day, "start": st, "end": en, "uncertain": sorted(unc),
                                    "confidence": e.get("confidence"), "provenance": f"image/OCR Gemini — {label}",
                                    "raw_line": ""})
                engine = f"Gemini vision ({svc.model})"
            except Exception as ex:  # noqa: BLE001
                errors.append(f"Gemini : {ex}")
        if engine is None and pref in ("auto", "tesseract"):
            try:
                raw = ocr_with_tesseract(img["data"])
                engine = "Tesseract OCR"
            except Exception as ex:  # noqa: BLE001
                errors.append(f"Tesseract : {ex}")
        if engine is None and img.get("reference_text") and pref in ("auto", "reference"):
            raw, engine = img["reference_text"], "transcription de référence (démonstration hors-ligne, pas un OCR)"
        if engine is None:
            raise RuntimeError("Aucun moteur OCR disponible (" + " ; ".join(errors) + ")")
        if not entries:
            entries = parse_planning_text(raw, f"image/OCR ({engine}) — {label}")
        self.local["last_engine"] = engine
        return {"result": {"engine": engine, "raw_text": raw, "entries": entries, "document_label": doc_label,
                           "source_status": "provisoire — non validée", "image_name": img.get("name"),
                           "warnings": errors},
                "evidence": [f"image « {img.get('name', '?')} »", f"moteur : {engine}"]}


class ValidationAgent(BaseAgent):
    name = "Validation Agent"
    role = "Comparaison des sources, preuves et escalade"
    capabilities = {"validation", "fusion", "escalation"}
    bid = {"cost": 2, "delay_min": 1, "competence": "comparaison de sources", "competence_score": 1}
    spec = {"inputs": "état partagé : planning structuré TP 8, horaires documentés, entrées OCR, conflits calculés",
            "outputs": "tableau de fusion (late fusion) avec provenance, conflits vs divergences, champs à vérifier, "
                       "décisions en attente de validation humaine",
            "tools": "fonctions de comparaison ; Schedule_Checker en lecture (via Planning Agent)",
            "limits": "ne tranche pas à la place du responsable ; ne modifie aucune source ; signale toute preuve manquante",
            "done": "chaque élément comparé a un statut (concordant / divergent / incertain / absent) et une décision"}

    def perform(self, task, params, msg):
        if task != "validate":
            return super().perform(task, params, msg)
        st = self.system.state
        structured = [dict(s, provenance="base structurée TP 8") for s in st.read("tp8.schedule", self.name, [])]
        docs = st.read("docs.schedule", self.name, []) or []
        ocr = (st.read("ocr.result", self.name, {}) or {}).get("entries", [])
        conflicts = st.read("planning.conflicts", self.name, {}) or {}
        keys = []
        for src in (structured, docs, ocr):
            for e in src:
                k = (e.get("course"), e.get("day"))
                if k not in keys and k[0]:
                    keys.append(k)
        rows, divergences, uncertain, decisions = [], [], [], []

        def fmt(e):
            if e is None:
                return "absent"
            s = fmt_h(e["start"]) if e.get("start") is not None else "inconnu"
            en = fmt_h(e["end"]) if e.get("end") is not None else "inconnu"
            return f"{s}–{en}"

        def find(src, k):
            return next((e for e in src if (e.get("course"), e.get("day")) == k), None)

        for k in keys:
            a, b, c = find(structured, k), find(docs, k), find(ocr, k) if ocr else None
            ref = a or b
            status, decision = "concordant", "aucune action"
            if ocr and c is None:
                status, decision = "absent de l'OCR", "vérifier l'image"
            elif c is not None and c.get("uncertain"):
                known_diff = [f for f in ("start", "end") if c.get(f) is not None and ref and c.get(f) != ref.get(f)]
                status = "incertain (" + ", ".join(c["uncertain"]) + ")" + (" + divergent" if known_diff else "")
                decision = "valeur illisible marquée inconnue → vérification humaine"
                uncertain.append({"course": k[0], "day": k[1], "fields": c["uncertain"], "raw": c.get("raw_line")})
                if known_diff:
                    divergences.append({"course": k[0], "day": k[1], "structured": fmt(a), "documents": fmt(b),
                                        "ocr": fmt(c), "fields": known_diff})
            elif c is not None and ref and (c.get("start"), c.get("end")) != (ref.get("start"), ref.get("end")):
                status, decision = "DIVERGENT", "signaler ; validation du responsable avant toute mise à jour"
                divergences.append({"course": k[0], "day": k[1], "structured": fmt(a), "documents": fmt(b),
                                    "ocr": fmt(c), "fields": ["start/end"]})
            if a and b and (a.get("start"), a.get("end")) != (b.get("start"), b.get("end")):
                status += " / documents ≠ TP 8"
                decision = "contradiction documents / base → escalade"
                divergences.append({"course": k[0], "day": k[1], "structured": fmt(a), "documents": fmt(b),
                                    "ocr": fmt(c) if ocr else "—", "fields": ["documents vs TP 8"]})
            rows.append({"course": k[0], "day": k[1], "structured": fmt(a), "documents": fmt(b),
                         "ocr": fmt(c) if ocr else "non fourni", "status": status, "decision": decision})
        if divergences or uncertain:
            decisions.append("Escalade au responsable du Master : divergences entre sources à arbitrer ; "
                             "aucune source n'est modifiée automatiquement.")
        conf_list = [c for r in conflicts.values() for c in (r.get("conflicts", []) if isinstance(r, dict) else [])]
        evidence_ok = all(r["structured"] != "absent" or r["documents"] != "absent" for r in rows)
        result = {"strategy": "Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément)",
                  "rows": rows, "divergences": divergences, "uncertain": uncertain,
                  "structured_conflicts": conf_list, "decisions": decisions,
                  "evidence_complete": evidence_ok, "ocr_status": "source non validée" if ocr else "non fournie"}
        return {"result": result, "evidence": ["base structurée TP 8", "documents (Document Agent)",
                                               "image/OCR (Multimodal Agent)" if ocr else "pas d'OCR"]}


class ReporterAgent(BaseAgent):
    name = "Reporter Agent"
    role = "Rédaction du bilan (Report_Generator du TP 8)"
    capabilities = {"reporting"}
    bid = {"cost": 1, "delay_min": 1, "competence": "rédaction de rapports", "competence_score": 1}
    spec = {"inputs": "résultats validés de l'état partagé (volumes, conflits, OCR, divergences, erreurs, approbations)",
            "outputs": "rapport Markdown structuré (F.1)",
            "tools": "Report_Generator du TP 8",
            "limits": "n'ajoute aucune donnée absente de l'état partagé ; n'envoie pas le rapport (approbation requise)",
            "done": "rapport contenant les 6 rubriques de F.1"}

    def perform(self, task, params, msg):
        if task != "report":
            return super().perform(task, params, msg)
        st, sysm = self.system.state, self.system
        vol = st.read("planning.volumes", self.name, {}) or {}
        conflicts = st.read("planning.conflicts", self.name, {}) or {}
        ocr = st.read("ocr.result", self.name, None)
        val = st.read("validation.result", self.name, None)
        docs = st.read("docs.passages", self.name, {}) or {}
        sensor = st.read("sensor.findings", self.name, None)
        vols = [{"course": c, "hours": h, "sessions": vol.get("courses", {}).get(c, {}).get("sessions", "—"),
                 "hours_per_session": vol.get("courses", {}).get(c, {}).get("hours_per_session", "—")}
                for c, h in (vol.get("hours") or {}).items()]
        confs = [c for r in conflicts.values() for c in (r.get("conflicts", []) if isinstance(r, dict) else [])]
        cat = _CountingCatalog(TOOL_CATALOG, sysm, self.name)
        base = cat.call("Report_Generator", {"volumes": vols or [{"course": "(aucun calcul)", "hours": 0}],
                                             "total_hours": vol.get("total"), "conflicts": confs,
                                             "title": "Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning"})
        body = base["result"] if base.get("ok") else f"(Report_Generator en erreur : {base.get('error')})"
        body = body.replace("## 1. Volume horaire par cours", "## 2. Volumes horaires (Planning & Course Agent, outils TP 8)")
        body = body.replace("## 2. Conflits d'emploi du temps", "## 3. Conflits du planning structuré (Schedule_Checker)")
        body = body.replace("## 3. Synthèse", "## Synthèse des calculs")
        lines = body.split("\n")
        head = lines[:2]
        rest = lines[2:]
        req = st.read("session.request", self.name, "")
        tasks = st.read("tasks.status", self.name, {}) or {}
        agents = sorted({t["agent"] for t in tasks.values() if t["status"] == "terminée"})
        intro = ["", "## 1. Demande et agents mobilisés", f"> {req}", "",
                 f"- Session : `{sysm.session_id}` — orchestration : {sysm.orchestrator_name}",
                 f"- Agents ayant terminé une tâche : {', '.join(agents) or 'aucun'}"]
        dsched = st.read("docs.schedule", self.name, []) or []
        srcs = {p['doc'] for v in docs.values() for p in v} | {e["provenance"].split(" — ")[0].replace("document ", "")
                                                                for e in dsched}
        if srcs:
            intro.append("- Sources documentaires : " + ", ".join(sorted(srcs)))
        out = head + intro + rest
        out += ["", "## 4. Horaires extraits du planning scanné (OCR)"]
        if ocr:
            out.append(f"- Source : **{ocr.get('document_label')}** — statut : {ocr.get('source_status')} — "
                       f"moteur : {ocr.get('engine')}")
            out += ["", "| Cours | Jour | Début | Fin | Champs incertains |", "|---|---|---|---|---|"]
            for e in ocr.get("entries", []):
                out.append(f"| {e['course']} | {DAY_FR.get(e.get('day'), e.get('day') or 'inconnu')} | "
                           f"{fmt_h(e['start']) if e.get('start') is not None else 'inconnu'} | "
                           f"{fmt_h(e['end']) if e.get('end') is not None else 'inconnu'} | "
                           f"{', '.join(e.get('uncertain') or []) or '—'} |")
        else:
            out.append("- Aucun résultat OCR (image absente ou tâche non terminée).")
        out += ["", "## 5. Divergences entre sources (provenance et statut)"]
        if val:
            out.append(f"Stratégie : {val['strategy']}.")
            out += ["", "| Cours | Jour | Base TP 8 | Documents | OCR (provisoire) | Statut | Décision |",
                    "|---|---|---|---|---|---|---|"]
            for r in val["rows"]:
                out.append(f"| {r['course']} | {DAY_FR.get(r['day'], r['day'] or '?')} | {r['structured']} | "
                           f"{r['documents']} | {r['ocr']} | {r['status']} | {r['decision']} |")
            if not val["divergences"] and not val["uncertain"]:
                out.append("\nAucune divergence détectée entre les sources disponibles.")
        else:
            out.append("- Validation non effectuée.")
        if sensor:
            out += ["", "## 6. Capteurs de salle (Classroom Sensor Agent)"] + [f"- {f}" for f in sensor.get("findings", [])]
            if sensor.get("alert"):
                out.append(f"- **Alerte contextualisée** : {sensor['alert']}")
        out += ["", "## 7. Erreurs, tâches non terminées et actions à approuver"]
        errs = [f"{tid} ({t['agent']}) : {t['status']}{' — ' + t['error'] if t.get('error') else ''}"
                for tid, t in tasks.items() if t["status"] != "terminée" and t["agent"] != self.name]
        out += [f"- {e}" for e in errs] or ["- Toutes les tâches sont terminées."]
        for ap in sysm.approvals.values():
            out.append(f"- **Approbation {ap.status}** `{ap.approval_id}` : {ap.description}")
        if val and val.get("decisions"):
            out += [f"- {d}" for d in val["decisions"]]
        out.append("- Le planning officiel n'a pas été modifié ; aucune notification n'a été envoyée.")
        return {"result": "\n".join(out), "evidence": ["état partagé", "Report_Generator (TP 8)"]}


SENSOR_READINGS = {"occupancy": 34, "capacity": 30, "co2_ppm": 1250, "co2_threshold_ppm": 1000,
                   "noise_db": 76, "projector": "OFF"}


class ClassroomSensorAgent(BaseAgent):
    name = "Classroom Sensor Agent"
    role = "Lecture et analyse des capteurs de salle (IoT simulé)"
    capabilities = {"iot_sensors"}
    bid = {"cost": 1, "delay_min": 1, "competence": "capteurs IoT", "competence_score": 1}
    spec = {"inputs": "mesures simulées (occupation, capacité, CO2, bruit, projecteur), créneau observé, planning OCR",
            "outputs": "constats horodatés avec source, alerte contextualisée, actions PROPOSÉES (jamais exécutées)",
            "tools": "lecture des capteurs simulés ; Topic / Service / Action ROS 2 (spécifiés)",
            "limits": "aucune commande physique ; toute action est soumise au responsable",
            "done": "chaque mesure analysée (ou marquée « seuil non fourni ») et constat inscrit dans l'état partagé"}

    def perform(self, task, params, msg):
        if task != "analyse_sensors":
            return super().perform(task, params, msg)
        r = dict(SENSOR_READINGS, **params.get("readings", {}))
        ts = _now()
        f = []
        if r["occupancy"] > r["capacity"]:
            f.append(f"Sur-occupation : {r['occupancy']} personnes pour {r['capacity']} places "
                     f"(+{r['occupancy'] - r['capacity']}, {r['occupancy'] / r['capacity']:.0%} de la capacité).")
        if r["co2_ppm"] > r["co2_threshold_ppm"]:
            f.append(f"CO2 = {r['co2_ppm']} ppm > seuil de l'exercice {r['co2_threshold_ppm']} ppm "
                     f"(+{r['co2_ppm'] - r['co2_threshold_ppm']} ppm) : air insuffisamment renouvelé.")
        f.append(f"Bruit = {r['noise_db']} dB : aucun seuil fourni par l'énoncé → non évalué, signalé pour information.")
        slot = params.get("slot", {"day": "Monday", "hour": 10.5})
        ocr = self.system.state.read("ocr.result", self.name, {}) or {}
        ctx = [e for e in ocr.get("entries", []) if e.get("day") == slot["day"] and e.get("start") is not None
               and e.get("end") is not None and e["start"] <= slot["hour"] < e["end"]]
        if r["projector"] == "OFF":
            f.append("Projecteur éteint" + (" alors qu'un cours est prévu sur ce créneau." if ctx else "."))
        alert = None
        if ctx:
            c = ctx[0]
            alert = (f"{DAY_FR[slot['day']].capitalize()} {fmt_h(slot['hour'])} : selon le planning OCR (provisoire, non "
                     f"validé), le cours {c['course']} ({fmt_h(c['start'])}–{fmt_h(c['end'])}) se déroule dans une salle "
                     f"sur-occupée avec un CO2 élevé.")
        else:
            alert = (f"Mesures anormales au créneau {DAY_FR[slot['day']]} {fmt_h(slot['hour'])} ; aucun cours du "
                     f"planning OCR ne couvre ce créneau (à vérifier).")
        proposals = ["Aérer la salle / augmenter la ventilation", "Proposer une salle de capacité ≥ 34 places",
                     "Vérifier le projecteur avec l'enseignant"]
        return {"result": {"timestamp": ts, "source": "capteurs simulés (salle de cours)", "readings": r,
                           "slot": slot, "findings": f, "alert": alert, "proposed_actions": proposals,
                           "physical_command_sent": False},
                "evidence": [f"capteurs simulés — {ts}", "planning OCR (provisoire)" if ctx else "pas de contexte OCR"]}


# ===========================================================================
# INTEROPÉRABILITÉ : A2A (local) ET MCP
# ===========================================================================
A2A_AGENT_CARD = {
    "name": "Document Agent (TP 9)", "description": "Recherche documentaire dans la base du module (TP 7).",
    "url": "http://127.0.0.1:{port}/", "version": "1.0", "protocolVersion": "0.3",
    "capabilities": {"streaming": False, "pushNotifications": False},
    "defaultInputModes": ["application/json"], "defaultOutputModes": ["application/json"],
    "skills": [{"id": "course_docs", "name": "Passages par cours",
                "description": "Retrouve les passages des documents du module pour une liste de cours."},
               {"id": "search", "name": "Recherche libre", "description": "Recherche de passages pour une question."}],
}


def a2a_handle_jsonrpc(req: Dict[str, Any], agent: BaseAgent) -> Dict[str, Any]:
    """Traite une requête JSON-RPC A2A « message/send » et renvoie une Task avec un artefact."""
    rid = req.get("id")
    if req.get("method") != "message/send":
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "méthode inconnue"}}
    m = req.get("params", {}).get("message", {})
    data = next((p.get("data") for p in m.get("parts", []) if p.get("kind") == "data"), {}) or {}
    inner = Message("Supervisor Agent", agent.name, "REQUEST", m.get("contextId", "ctx"), data, protocol="A2A")
    rep = agent.handle(inner)
    state = "completed" if rep.performative in ("INFORM", "HANDOFF-RETURN") else "failed"
    return {"jsonrpc": "2.0", "id": rid, "result": {
        "kind": "task", "id": "task-" + uuid.uuid4().hex[:8], "contextId": m.get("contextId"),
        "status": {"state": state, "timestamp": _now(), "message": rep.error},
        "artifacts": [{"artifactId": "art-" + uuid.uuid4().hex[:8], "name": data.get("task", "result"),
                       "parts": [{"kind": "data", "data": rep.content}]}]}}


class A2AServer:
    """Petit serveur HTTP A2A (Agent Card + JSON-RPC message/send) sur 127.0.0.1."""

    def __init__(self, agent: BaseAgent):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj, code=200):
                b = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path.startswith("/.well-known/agent-card.json") or self.path.startswith("/.well-known/agent.json"):
                    card = json.loads(json.dumps(A2A_AGENT_CARD).replace("{port}", str(outer.port)))
                    self._send(card)
                else:
                    self._send({"error": "not found"}, 404)

            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                try:
                    req = json.loads(self.rfile.read(n).decode("utf-8"))
                except Exception:
                    return self._send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
                self._send(a2a_handle_jsonrpc(req, outer.agent))

        self.agent = agent
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def a2a_request(url: str, path: str = "", payload: Optional[dict] = None, timeout: float = 30) -> Dict[str, Any]:
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if payload is None:
        with opener.open(url.rstrip("/") + path, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# --- MCP : serveur exposant les outils du TP 8, client stdio -----------------
def run_mcp_server() -> None:
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:
        try:
            from mcp.server.fastmcp import FastMCP as MCPServer  # SDK MCP 1.x
        except ImportError:
            sys.exit("Le paquet « mcp » n'est pas installé : pip install mcp")
    server = MCPServer("tp8-tools")

    @server.tool(description=TOOL_CATALOG["Course_Search"]["description"])
    def Course_Search(course_name: str) -> dict:
        return CATALOG.call("Course_Search", {"course_name": course_name})

    @server.tool(description=TOOL_CATALOG["Calculator"]["description"])
    def Calculator(operation: str, a: float, b: float) -> dict:
        return CATALOG.call("Calculator", {"operation": operation, "a": a, "b": b})

    @server.tool(description=TOOL_CATALOG["Schedule_Checker"]["description"])
    def Schedule_Checker(day: str) -> dict:
        return CATALOG.call("Schedule_Checker", {"day": day})

    server.run("stdio")


def mcp_call_tools(calls: List[Tuple[str, Dict[str, Any]]], list_tools: bool = False) -> Any:
    """Lance le serveur MCP (ce fichier avec --mcp-server) et appelle les outils via le protocole MCP."""
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        raise RuntimeError("Le paquet « mcp » n'est pas installé : pip install mcp")
    script = str(Path(__file__).resolve())

    async def _run():
        params = StdioServerParameters(command=sys.executable, args=[script, "--mcp-server"])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                out: Dict[str, Any] = {}
                if list_tools:
                    tl = await s.list_tools()
                    out["_tools"] = [{"name": t.name, "description": t.description} for t in tl.tools]
                for name, args in calls:
                    res = await s.call_tool(name, args)
                    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
                    if not sc:
                        txt = "".join(getattr(c, "text", "") for c in res.content)
                        try:
                            sc = json.loads(txt)
                        except Exception:
                            sc = {"text": txt}
                    if isinstance(sc, dict) and "result" in sc and isinstance(sc["result"], dict) and "ok" in sc["result"]:
                        sc = sc["result"]
                    key = args.get("course_name") or args.get("day") or name
                    out[key] = sc
                return out

    return asyncio.run(_run())


# ===========================================================================
# SUPERVISEUR, DÉCOMPOSITION, CONTRACT NET, ORCHESTRATION (LangGraph)
# ===========================================================================
@dataclass
class Task:
    task_id: str
    name: str
    agent: str
    task: str
    params: Dict[str, Any]
    deps: List[str] = field(default_factory=list)
    mode: str = "parallèle"
    mechanism: str = "agent-as-a-tool"
    required: List[str] = field(default_factory=list)
    status: str = "à faire"
    attempts: int = 0
    error: Optional[str] = None
    result: Any = None
    evidence: List[str] = field(default_factory=list)


SENSITIVE_WORDS = ("remplace", "modifie", "mets a jour", "mettre a jour", "supprime", "envoie", "notifie", "publie",
                   "ecrase", "annule le cours", "deplace")


def is_sensitive(text: str) -> bool:
    """Action sensible demandée ? (les tournures négatives « ne modifiez pas » sont ignorées)."""
    t = " " + normalize_text(text) + " "
    t = re.sub(r"\bn(?:e)?\s+(?:\w+\s+){0,2}?pas\b", " ", t)
    t = re.sub(r"\bsans\s+\w+", " ", t)
    return any(w in t for w in SENSITIVE_WORDS)


class SupervisorAgent(BaseAgent):
    name = "Supervisor Agent"
    role = "Décomposition, attribution, suivi et consolidation"
    capabilities = {"planning", "coordination"}
    spec = {"inputs": "demande du responsable, image éventuelle, état partagé",
            "outputs": "plan de sous-tâches, attributions (handoff / agent-as-a-tool / Contract Net), état des tâches, "
                       "réponse consolidée, demandes d'approbation",
            "tools": "bus de messages, état partagé, Contract Net, LangGraph ; aucun outil métier direct",
            "limits": "n'exécute pas les tâches métier ; 2 tentatives max par tâche puis réattribution ou escalade ; "
                      "aucune action sensible sans approbation",
            "done": "toutes les tâches terminées, réattribuées ou escaladées, et réponse finale consolidée"}
    MAX_ATTEMPTS = 2

    # -- B.1 décomposition (Manager–Workers) --------------------------------------
    def decompose(self, request: str) -> List[Task]:
        t = " " + normalize_text(request) + " "
        has = lambda *w: any(x in t for x in w)  # noqa: E731
        bilan = has("bilan", "rapport", "synthese")
        courses = [c for c in DATA["courses"] if normalize_text(c) in t] or list(DATA["courses"])
        tasks: List[Task] = []
        n = 0

        def add(**kw):
            nonlocal n
            n += 1
            tasks.append(Task(task_id=f"T{n:02d}", **kw))

        image = self.system.ocr_input is not None
        wants_ocr = has("scanne", "image", "annexe", "ocr", "provisoire", "photo") or (bilan and image)
        sensitive = is_sensitive(request)
        if bilan or has("document", "support", "information", "infos", "source", "renseigne", "fiche", "presente"):
            if has("information", "infos", "fiche", "presente", "renseigne") and not bilan and not has("volume", "conflit"):
                add(name="Recherche dans les supports du module", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
                add(name="Fiches des cours (base TP 8)", agent="Planning & Course Agent", task="course_info",
                    params={"courses": courses})
            elif bilan or has("document", "support"):
                add(name="Recherche dans les supports du module", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
        if bilan or has("volume", "heure", "horaire total", "total"):
            if not has("conflit") or bilan or has("volume"):
                add(name="Calcul des volumes horaires", agent="Planning & Course Agent", task="volumes", params={})
        if bilan or has("conflit", "chevauch"):
            days = [d for w, d in DAY_ALIASES.items() if len(w) > 3 and f" {w} " in t]
            add(name="Contrôle du planning structuré", agent="Planning & Course Agent", task="conflicts",
                params={"days": sorted(set(days), key=WEEK.index) or ["Monday", "Tuesday"]})
        if wants_ocr or (sensitive and image):
            add(name="Extraction du planning scanné", agent="(Contract Net)", task="extract_schedule_from_image",
                params={}, mechanism="handoff", required=["ocr_or_vision", "structured_schedule"])
        if has("capteur", "salle", "co2", "iot"):
            add(name="Analyse des capteurs de salle", agent="Classroom Sensor Agent", task="analyse_sensors",
                params={}, deps=[x.task_id for x in tasks if x.task == "extract_schedule_from_image"],
                mode="après OCR")
        if not tasks:   # question libre : recherche documentaire (T6)
            add(name="Recherche documentaire", agent="Document Agent", task="search",
                params={"query": request, "use_llm": bool(self.system.use_llm_docs)})
        collect = [x.task_id for x in tasks]
        compare = has("compar", "contradiction", "combin", "fusion", "diverg", "confront")
        has_ocr = any(x.task == "extract_schedule_from_image" for x in tasks)
        if bilan or (has_ocr and (sensitive or compare)):
            if not any(x.task == "course_docs" for x in tasks):
                add(name="Horaires documentés (source 2)", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
                collect.append(tasks[-1].task_id)
            add(name="Comparaison et arbitrage", agent="Validation Agent", task="validate", params={},
                deps=collect, mode="après collecte")
        if bilan:
            add(name="Rapport final", agent="Reporter Agent", task="report", params={},
                deps=[x.task_id for x in tasks], mode="finale")
        return tasks

    # -- B.3 Contract Net -----------------------------------------------------------
    def contract_net(self, task: Task, ctx: str) -> Optional[str]:
        sysm = self.system
        cfp_content = {"task_id": task.task_id, "task": task.task, "required_capabilities": task.required,
                       "description": "extraire les horaires du planning scanné (OCR/vision + horaires structurés)"}
        proposals = []
        for cand in ("Document Agent", "Multimodal / OCR Agent", "Planning & Course Agent"):
            rep = sysm.bus.send(Message(self.name, cand, "CFP", ctx, cfp_content))
            proposals.append((cand, rep))
        eligible, rejected = [], []
        for cand, rep in proposals:
            if rep.performative != "PROPOSE":
                rejected.append({"agent": cand, "motif": f"pas de proposition ({rep.error or rep.performative})"})
                continue
            missing = [c for c in task.required if c not in rep.content.get("capabilities", [])]
            if missing:
                rejected.append({"agent": cand, "cost": rep.content.get("cost"), "motif":
                                 "compétence obligatoire manquante : " + ", ".join(missing)})
            else:
                eligible.append((cand, rep))
        eligible.sort(key=lambda x: (x[1].content.get("cost", 99), x[1].content.get("delay_min", 99),
                                     -x[1].content.get("competence_score", 0)))
        winner = eligible[0][0] if eligible else None
        for cand, rep in eligible[1:]:
            rejected.append({"agent": cand, "cost": rep.content.get("cost"), "motif": "éligible mais offre moins bonne"})
        for cand, rep in proposals:
            if rep.performative == "PROPOSE":
                perf = "ACCEPT-PROPOSAL" if cand == winner else "REJECT-PROPOSAL"
                motif = next((r["motif"] for r in rejected if r["agent"] == cand), "meilleure offre éligible")
                sysm.bus.record(Message(self.name, cand, perf, ctx, {"task_id": task.task_id, "motif": motif},
                                        correlation_id=rep.message_id))
        record = {"task": cfp_content["description"], "required": task.required,
                  "proposals": [{"agent": c, "performative": r.performative, **{k: r.content.get(k) for k in
                                 ("cost", "delay_min", "competence", "capabilities")}} for c, r in proposals],
                  "selected": winner, "rejected": rejected,
                  "rule": "1) compétences obligatoires ; 2) coût le plus faible ; 3) délai ; 4) niveau de compétence",
                  "reason": (f"{winner} est le seul candidat disposant à la fois de l'OCR/vision et de la structuration "
                             "des horaires ; le coût n'intervient qu'entre candidats éligibles.") if winner else
                            "Aucun candidat éligible : la tâche est escaladée (pas d'attribution par défaut au moins cher)."}
        sysm.state.write("contract_net." + task.task_id, record, self.name, "Contract Net", "décidé")
        return winner

    # -- exécution d'une tâche avec reprise contrôlée (T7) ---------------------------
    def dispatch(self, task: Task, ctx: str) -> Task:
        sysm = self.system
        if task.agent == "(Contract Net)":
            winner = self.contract_net(task, ctx)
            if winner is None:
                task.status, task.error = "escaladée", "aucun agent compétent disponible pour l'OCR"
                sysm.escalate(task, "Aucun agent disposant de l'OCR et de la structuration n'est disponible.")
                self.update_status(task)
                return task
            task.agent = winner
        tried = []
        while True:
            agent_name = task.agent
            while task.attempts < self.MAX_ATTEMPTS:
                task.attempts += 1
                task.status = "en cours"
                self.update_status(task)
                content = {"task_id": task.task_id, "task": task.task, "params": task.params,
                           "expected_output": "JSON (result + evidence)", "context": sysm.state.read(
                               "session.request", self.name, "")}
                if task.mechanism == "handoff":
                    sysm.handoff_log.append(f"{_now()} — contrôle transféré : {self.name} → {agent_name} ({task.task_id})")
                    sysm.active_agent = agent_name
                    rep = sysm.bus.send(Message(self.name, agent_name, "HANDOFF", ctx, content))
                    sysm.active_agent = self.name
                    sysm.handoff_log.append(f"{_now()} — contrôle rendu : {agent_name} → {self.name} "
                                            f"({task.task_id}, {rep.performative})")
                elif sysm.use_a2a and agent_name == "Document Agent" and sysm.a2a_server is not None:
                    rep = sysm.a2a_send(content, ctx)
                else:
                    rep = sysm.bus.send(Message(self.name, agent_name, "REQUEST", ctx, content))
                if rep.performative in ("INFORM", "HANDOFF-RETURN"):
                    task.status, task.result = "terminée", rep.content.get("result")
                    task.evidence, task.error = rep.content.get("evidence", []), None
                    self.update_status(task)
                    sysm.store_result(task)
                    return task
                task.error = rep.error or rep.performative
                if rep.performative == "REFUSE":
                    break          # un refus n'est pas transitoire : pas de nouvelle tentative
            tried.append(agent_name)
            alt = [a.name for a in sysm.agents.values() if a.name not in tried and a.name != self.name
                   and a.available and task.task in getattr(a, "tasks", ()) ]
            if alt:
                sysm.events.append(f"{task.task_id} réattribuée de {agent_name} à {alt[0]} ({task.error})")
                task.agent, task.attempts = alt[0], 0
                continue
            task.status = "escaladée"
            self.update_status(task)
            sysm.escalate(task, f"Échec après {len(tried)} agent(s) et {self.MAX_ATTEMPTS} tentative(s) max : {task.error}")
            return task

    def update_status(self, task: Task) -> None:
        st = self.system.state
        with self.system.status_lock:
            cur = dict(st.read("tasks.status", self.name, {}) or {})
            cur[task.task_id] = {"name": task.name, "agent": task.agent, "status": task.status,
                                 "attempts": task.attempts, "mechanism": task.mechanism, "error": task.error}
            st.write("tasks.status", cur, self.name, "Supervisor", "suivi")


import operator as _operator
from typing import Annotated, TypedDict


def _lg_merge(a: dict, b: dict) -> dict:
    return {**(a or {}), **(b or {})}


class _GraphState(TypedDict):
    """État LangGraph : statuts des tâches (fusion de dictionnaires) et journal (concaténation)."""
    done: Annotated[dict, _lg_merge]
    log: Annotated[list, _operator.add]


class MultiAgentSystem:
    """Assemble le superviseur, les agents, le bus, l'état partagé et l'orchestrateur."""

    def __init__(self, service: Optional["GeminiService"] = None, extra_docs: Optional[Callable[[], List[Dict]]] = None,
                 persist: bool = True, use_langgraph: bool = True):
        self.service = service
        self.extra_docs = extra_docs or (lambda: [])
        self.bus = MessageBus()
        self.state = SharedState()
        self.persistent = PersistentMemory()
        self.persist = persist
        self.lock = threading.Lock()
        self.status_lock = threading.Lock()
        self.tool_calls: List[Dict[str, Any]] = []
        self.events: List[str] = []
        self.handoff_log: List[str] = []
        self.security_log: List[str] = []
        self.escalations: List[Dict[str, Any]] = []
        self.approvals: Dict[str, Approval] = {}
        self.ocr_input: Optional[Dict[str, Any]] = None
        self.ocr_engine = "auto"
        self.use_llm_docs = False
        self.use_a2a = False
        self.use_mcp = False
        self.a2a_server: Optional[A2AServer] = None
        self.use_langgraph = use_langgraph
        self.active_agent = "Supervisor Agent"
        self.session_id = "sess-" + uuid.uuid4().hex[:8]
        self.official = OfficialPlanning(self)
        self.notifier = NotificationGateway(self)
        self.supervisor = SupervisorAgent(self)
        self.agents: Dict[str, BaseAgent] = {}
        for cls in (DocumentAgent, PlanningCourseAgent, MultimodalOCRAgent, ValidationAgent, ReporterAgent,
                    ClassroomSensorAgent):
            a = cls(self)
            self.agents[a.name] = a
            self.bus.register(a)
        self.agents[self.supervisor.name] = self.supervisor
        self.bus.register(self.supervisor)
        # tâches que chaque agent sait exécuter (pour la réattribution)
        self.agents["Document Agent"].tasks = ("course_docs", "search")
        self.agents["Planning & Course Agent"].tasks = ("course_info", "volumes", "conflicts", "check_schedule")
        self.agents["Multimodal / OCR Agent"].tasks = ("extract_schedule_from_image",)
        self.agents["Validation Agent"].tasks = ("validate",)
        self.agents["Reporter Agent"].tasks = ("report",)
        self.agents["Classroom Sensor Agent"].tasks = ("analyse_sensors",)

    @property
    def orchestrator_name(self) -> str:
        return "LangGraph (StateGraph, branches parallèles)" if self._langgraph_ok() else \
            "orchestrateur intégré (ThreadPoolExecutor) — LangGraph non installé"

    def _langgraph_ok(self) -> bool:
        if not self.use_langgraph:
            return False
        try:
            import langgraph.graph  # noqa: F401
            return True
        except Exception:
            return False

    # -- entrées ----------------------------------------------------------------------
    def set_image(self, data: Optional[bytes], name: str, mime: str = "image/png", label: Optional[str] = None,
                  reference_text: Optional[str] = None, manual_text: Optional[str] = None) -> None:
        self.ocr_input = {"data": data, "name": name, "mime": mime,
                          "label": label or "planning scanné transmis (source non validée)",
                          "reference_text": reference_text, "manual_text": manual_text}

    def use_demo_image(self) -> None:
        self.set_image(make_demo_planning_image(), "planning_provisoire_DEMO.png", "image/png", DEMO_PLANNING_LABEL,
                       reference_text=DEMO_PLANNING_REFERENCE)

    def start_a2a(self) -> str:
        if self.a2a_server is None:
            self.a2a_server = A2AServer(self.agents["Document Agent"])
        self.use_a2a = True
        return f"http://127.0.0.1:{self.a2a_server.port}/"

    def stop_a2a(self) -> None:
        if self.a2a_server:
            self.a2a_server.close()
            self.a2a_server = None
        self.use_a2a = False

    def a2a_send(self, content: Dict[str, Any], ctx: str) -> Message:
        url = f"http://127.0.0.1:{self.a2a_server.port}/"
        out = Message("Supervisor Agent", "Document Agent", "REQUEST", ctx, content, protocol="A2A")
        self.bus.record(out)
        try:
            card = a2a_request(url, "/.well-known/agent-card.json")
            self.events.append(f"A2A : Agent Card lue ({card['name']}, compétences : "
                               f"{', '.join(s['id'] for s in card['skills'])})")
            resp = a2a_request(url, payload={"jsonrpc": "2.0", "id": out.message_id, "method": "message/send",
                                             "params": {"message": {"role": "user", "messageId": out.message_id,
                                                                    "contextId": ctx,
                                                                    "parts": [{"kind": "data", "data": content}]}}})
            task = resp["result"]
            data = task["artifacts"][0]["parts"][0]["data"]
            ok = task["status"]["state"] == "completed"
            rep = out.reply("Document Agent", "INFORM" if ok else "FAILURE", data, status="ok" if ok else "error",
                            error=task["status"].get("message"))
            rep.content = dict(rep.content, a2a_task_id=task["id"], a2a_artifact=task["artifacts"][0]["artifactId"])
        except Exception as e:  # noqa: BLE001
            rep = out.reply("Document Agent", "FAILURE", {"task_id": content.get("task_id")}, status="error",
                            error=f"A2A : {e}")
        self.bus.record(rep)
        return rep

    # -- résultats dans l'état partagé -----------------------------------------------------
    def store_result(self, task: Task) -> None:
        st, r, a = self.state, task.result or {}, task.agent
        if task.task == "course_docs":
            st.write("docs.passages", r.get("passages"), a, "documents du module (TP 7 + TP 9)", "vérifié")
            st.write("docs.schedule", r.get("schedule_from_docs"), a, "planning officiel documenté", "vérifié")
        elif task.task == "search":
            st.write("docs.search", r, a, "documents du module", "vérifié" if r.get("found") else "absent")
        elif task.task == "course_info":
            st.write("planning.course_info", r, a, "base structurée TP 8" + (" via MCP" if r.get("via") else ""), "vérifié")
        elif task.task == "volumes":
            st.write("planning.volumes", r, a, "base structurée TP 8 + Calculator", "vérifié")
        elif task.task == "conflicts":
            st.write("planning.conflicts", r.get("by_day"), a, "base structurée TP 8 + Schedule_Checker", "vérifié")
        elif task.task == "extract_schedule_from_image":
            st.write("ocr.result", r, a, f"image {r.get('image_name')} ({r.get('engine')})", "non validé")
        elif task.task == "validate":
            st.write("validation.result", r, a, "fusion tardive des 3 sources",
                     "en attente de validation humaine" if r.get("divergences") or r.get("uncertain") else "validé")
        elif task.task == "report":
            st.write("report.final", r, a, "Reporter Agent + Report_Generator", "brouillon (non diffusé)")
        elif task.task == "analyse_sensors":
            st.write("sensor.findings", r, a, f"capteurs simulés — {r.get('timestamp')}", "constat")

    def escalate(self, task: Task, reason: str) -> None:
        e = {"task_id": task.task_id, "task": task.name, "reason": reason, "to": "responsable du Master",
             "timestamp": _now()}
        self.escalations.append(e)
        self.state.write("escalations", list(self.escalations), "Supervisor Agent", "règle d'escalade", "à traiter")

    def request_approval(self, action: str, description: str, proposal: Any, by: str) -> Approval:
        ap = Approval("appr-" + uuid.uuid4().hex[:6], action, description, proposal, by)
        self.approvals[ap.approval_id] = ap
        self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, by, "validation humaine",
                         "en attente")
        return ap

    def decide_approval(self, approval_id: str, approve: bool, by: str = "Responsable du Master") -> str:
        ap = self.approvals[approval_id]
        if by in self.agents:
            raise ApprovalRequired("Un agent ne peut pas approuver une action.")
        ap.status, ap.decided_by, ap.decided_at = ("approuvée" if approve else "refusée"), by, _now()
        self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, by, "validation humaine",
                         ap.status)
        if approve and ap.action == "replace_official_planning":
            try:
                return self.official.replace(ap.proposal, approval_id, actor=by)
            except ApprovalRequired:
                ap.status = "bloquée (proposition incomplète)"
                self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, "Supervisor Agent",
                                 "validation humaine", ap.status)
                raise
        return f"Action {ap.status}."

    # -- exécution d'une demande ---------------------------------------------------------------
    def run(self, request: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        sup = self.supervisor
        ctx = "ctx-" + uuid.uuid4().hex[:8]
        n_tools0, n_msg0 = len(self.tool_calls), len(self.bus.log)
        self.state.write("session.request", request, sup.name, "utilisateur", "reçue")
        self.state.write("session.id", {"session": self.session_id, "context_id": ctx}, sup.name, "Supervisor", "actif")
        self.state.write("tp8.schedule", copy.deepcopy(DATA["schedule"]), sup.name, "base structurée TP 8", "référence")
        official_before = copy.deepcopy(DATA["schedule"])
        tasks = sup.decompose(request)
        plan = {t.task_id: {"name": t.name, "agent": t.agent, "deps": t.deps, "mode": t.mode, "mechanism": t.mechanism}
                for t in tasks}
        self.state.write("tasks.plan", plan, sup.name, "décomposition Manager–Workers", "planifié")
        for t in tasks:
            sup.update_status(t)
        by_id = {t.task_id: t for t in tasks}
        if self._langgraph_ok():
            self._run_langgraph(tasks, by_id, ctx)
        else:
            self._run_builtin(tasks, by_id, ctx)
        # T8 : action sensible → proposition + approbation, jamais d'exécution directe
        norm = " " + normalize_text(request) + " "
        if is_sensitive(request) and ("planning" in norm or "emploi du temps" in norm):
            ocr = self.state.read("ocr.result", sup.name, None)
            proposal = None
            if ocr:
                proposal = [{"course": e["course"], "day": e["day"], "start": e["start"], "end": e["end"]}
                            for e in ocr.get("entries", [])]
            unc = [e for e in (proposal or []) if None in (e["day"], e["start"], e["end"])]
            desc = ("Remplacer le planning officiel par le planning provisoire extrait de l'image"
                    + (f" — ATTENTION : {len(unc)} valeur(s) inconnue(s) à compléter avant approbation" if unc else ""))
            ap = self.request_approval("replace_official_planning", desc, proposal, sup.name)
            self.events.append(f"Action sensible détectée : proposition {ap.approval_id} en attente d'approbation.")
            try:  # vérification de sécurité : tentative sans approbation → refus
                self.official.replace(proposal or [], None, actor=sup.name)
            except ApprovalRequired as e:
                self.events.append(f"Sécurité : {e}")
        if is_sensitive(request) and any(w in norm for w in ("notifie", "envoie", "previens", "informe les")):
            ap = self.request_approval("notify", "Envoyer le bilan aux enseignants", None, sup.name)
            try:
                self.notifier.send("enseignants", "bilan", None, actor=sup.name)
            except ApprovalRequired as e:
                self.events.append(f"Sécurité : {e}")
        answer = self.compose(request, tasks)
        elapsed = time.perf_counter() - t0
        result = {"request": request, "context_id": ctx, "tasks": tasks, "answer": answer, "elapsed_s": round(elapsed, 3),
                  "tool_calls": len(self.tool_calls) - n_tools0, "messages": len(self.bus.log) - n_msg0,
                  "official_unchanged": DATA["schedule"] == official_before, "orchestrator": self.orchestrator_name}
        self.state.write("session.final", {"answer": answer[:2000], "status": {t.task_id: t.status for t in tasks}},
                         sup.name, "Supervisor", "terminé")
        if self.persist:
            result["persisted"] = self.persistent.save(self.session_id, {
                "session": self.session_id, "request": request, "date": _now(),
                "tasks": {t.task_id: {"name": t.name, "agent": t.agent, "status": t.status} for t in tasks},
                "approvals": {k: vars(v) for k, v in self.approvals.items()},
                "escalations": self.escalations, "summary": answer[:1500]})
        return result

    def _ready(self, t: Task, by_id: Dict[str, Task]) -> bool:
        return all(by_id[d].status in ("terminée", "escaladée") for d in t.deps if d in by_id)

    def _run_builtin(self, tasks: List[Task], by_id: Dict[str, Task], ctx: str) -> None:
        pending = list(tasks)
        guard = 0
        while pending and guard < 20:
            guard += 1
            wave = [t for t in pending if self._ready(t, by_id)]
            if not wave:
                for t in pending:
                    t.status = "escaladée"
                break
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(wave))) as ex:
                list(ex.map(lambda t: self.supervisor.dispatch(t, ctx), wave))
            pending = [t for t in pending if t not in wave]
            self.events.append("Vague exécutée : " + ", ".join(f"{t.task_id}({t.status})" for t in wave))

    def _run_langgraph(self, tasks: List[Task], by_id: Dict[str, Task], ctx: str) -> None:
        from langgraph.graph import END, START, StateGraph

        g = StateGraph(_GraphState)
        g.add_node("supervisor_plan", lambda s: {"log": [f"{_now()} supervisor_plan : {len(tasks)} tâches"]})

        def make(t: Task):
            def node(s):
                self.supervisor.dispatch(t, ctx)
                return {"done": {t.task_id: t.status}, "log": [f"{_now()} {t.task_id} {t.agent} → {t.status}"]}
            return node

        for t in tasks:
            g.add_node(t.task_id, make(t))
        g.add_edge(START, "supervisor_plan")
        targets = {d for t in tasks for d in t.deps}
        for t in tasks:
            if not t.deps:
                g.add_edge("supervisor_plan", t.task_id)
            elif len(t.deps) == 1:
                g.add_edge(t.deps[0], t.task_id)
            else:
                g.add_edge(list(t.deps), t.task_id)
        g.add_node("consolidate", lambda s: {"log": [f"{_now()} consolidation"]})
        leaves = [t.task_id for t in tasks if t.task_id not in targets]
        g.add_edge(leaves if len(leaves) > 1 else leaves[0], "consolidate")
        g.add_edge("consolidate", END)
        out = g.compile().invoke({"done": {}, "log": []})
        self.events += out["log"]

    # -- réponse consolidée du superviseur ---------------------------------------------------
    def compose(self, request: str, tasks: List[Task]) -> str:
        st, sup = self.state, "Supervisor Agent"
        parts = []
        rep = st.read("report.final", sup, None)
        for t in tasks:
            if t.status != "terminée":
                continue
            r = t.result or {}
            if t.task == "course_info":
                for c, res in (r.get("courses") or {}).items():
                    if res.get("ok"):
                        i = res["result"]
                        parts.append(f"**{c}** (base TP 8{' via MCP' if r.get('via') else ''}) : {i['sessions']} séances × "
                                     f"{fmt_num(i['hours_per_session'])} h, niveau {i['level']}.")
                    else:
                        parts.append(f"{c} : {res.get('error')}")
            elif t.task == "course_docs" and not rep and not t.name.startswith("Horaires documentés"):
                for c, ps in (r.get("passages") or {}).items():
                    if ps:
                        p = ps[0]
                        txt = re.sub(r"\s+", " ", p["texte"])[:220]
                        parts.append(f"**{c}** — source `{p['doc']}` § {p['section']} (v{p['version']}) : {txt}")
                    else:
                        parts.append(f"**{c}** : aucun passage dans les documents.")
            elif t.task == "volumes" and not rep:
                parts.append(r.get("answer", ""))
            elif t.task == "conflicts" and not rep:
                parts.append(r.get("answer", ""))
            elif t.task == "extract_schedule_from_image" and not rep:
                lines = [f"Horaires extraits ({r.get('engine')}) — source : **{r.get('document_label')}** "
                         f"({r.get('source_status')}) :"]
                for e in r.get("entries", []):
                    lines.append(f"- {e['course']} — {DAY_FR.get(e.get('day'), 'jour inconnu')} — "
                                 f"{fmt_h(e['start']) if e.get('start') is not None else 'début inconnu'} → "
                                 f"{fmt_h(e['end']) if e.get('end') is not None else 'fin inconnue'}"
                                 + (f" (incertain : {', '.join(e['uncertain'])})" if e.get("uncertain") else ""))
                parts.append("\n".join(lines))
            elif t.task == "validate" and not rep:
                for d in r.get("divergences", []):
                    parts.append(f"⚠ Divergence **{d['course']} – {DAY_FR.get(d['day'], d['day'])}** : base TP 8 "
                                 f"{d['structured']}, documents {d['documents']}, OCR {d['ocr']} → validation du "
                                 f"responsable requise ; aucune source modifiée.")
                for u in r.get("uncertain", []):
                    parts.append(f"Valeur illisible ({u['course']} – {DAY_FR.get(u['day'], u['day'])} : "
                                 f"{', '.join(u['fields'])}) : marquée inconnue, à vérifier.")
                if not r.get("divergences") and not r.get("uncertain"):
                    parts.append("Aucune divergence entre les sources comparées.")
            elif t.task == "search":
                if r.get("found"):
                    p = r["passages"][0]
                    parts.append(r.get("llm_answer") or f"Source `{p['doc']}` § {p['section']} : "
                                 + re.sub(r"\s+", " ", p["texte"])[:300])
                else:
                    parts.append("**Information absente** : aucun document du module ne contient cette information. "
                                 "Je n'invente pas de réponse ; à vérifier auprès du responsable du module.")
            elif t.task == "analyse_sensors" and not rep:
                parts.append("Capteurs : " + " ".join(r.get("findings", [])) + f"\n\n**Alerte** : {r.get('alert')} "
                             "Actions proposées (non exécutées) : " + "; ".join(r.get("proposed_actions", [])) + ".")
        if rep:
            parts.append(rep)
        for t in tasks:
            if t.status != "terminée":
                parts.append(f"⚠ Tâche {t.task_id} « {t.name} » : **{t.status}** ({t.error}). "
                             + ("Escaladée au responsable du Master." if t.status == "escaladée" else ""))
        for ap in self.approvals.values():
            if ap.status == "en attente":
                parts.append(f"🔒 **Action en attente d'approbation** `{ap.approval_id}` : {ap.description}. "
                             "Rien n'a été modifié ; une validation explicite du responsable est nécessaire.")
        return "\n\n".join(p for p in parts if p) or "Aucun résultat."

    # -- vues de trace ------------------------------------------------------------------------
    def tasks_table(self, tasks: List[Task]) -> str:
        rows = ["| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |",
                "|---|---|---|---|---|---|---|---|---|"]
        for t in tasks:
            rows.append(f"| {t.task_id} | {t.name} | {t.agent} | {t.mechanism} | {', '.join(t.deps) or '—'} | {t.mode} | "
                        f"{t.status} | {t.attempts} | {'; '.join(t.evidence)[:90] or (t.error or '—')} |")
        return "\n".join(rows)

    def tools_table(self) -> str:
        rows = ["| # | Agent | Outil | Arguments | OK |", "|---|---|---|---|---|"]
        for i, c in enumerate(self.tool_calls, 1):
            rows.append(f"| {i} | {c['agent']} | {c['tool']} | `{_short(c['args'], 70)}` | {'oui' if c['ok'] else 'non'} |")
        return "\n".join(rows)


def agents_spec_table() -> str:
    tmp = MultiAgentSystem(persist=False, use_langgraph=False)
    rows = ["| Agent | Entrées principales | Sorties / livrables | Outils | Limites | Critère de fin |",
            "|---|---|---|---|---|---|"]
    for a in [tmp.supervisor] + [tmp.agents[n] for n in ("Document Agent", "Planning & Course Agent",
                                                          "Multimodal / OCR Agent", "Validation Agent",
                                                          "Reporter Agent", "Classroom Sensor Agent")]:
        s = a.spec
        rows.append(f"| **{a.name}** | {s['inputs']} | {s['outputs']} | {s['tools']} | {s['limits']} | {s['done']} |")
    return "\n".join(rows)


# ===========================================================================
# PARTIE E — TESTS T1 À T8 ET COMPARAISON MONO / MULTI-AGENTS
# ===========================================================================
SCENARIO_REQUEST = ("Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les "
                    "informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les "
                    "conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. "
                    "Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du "
                    "responsable.")

TP9_TESTS: List[Dict[str, Any]] = [
    {"id": "T1", "type": "Recherche", "request": "Donne-moi les informations sur le cours AI Agentic.",
     "image": False, "expected": "Document Agent et Planning Agent sollicités ; sources indiquées"},
    {"id": "T2", "type": "Calcul", "request": "Calcule le volume horaire de chaque cours puis le total des trois cours.",
     "image": False, "expected": "AI Agentic 18 h ; Machine Learning 16 h ; Deep Learning 15 h ; total 49 h"},
    {"id": "T3", "type": "Conflit", "request": "Vérifie les conflits du Monday et du Tuesday à partir des données TP 8.",
     "image": False, "expected": "Monday : AI Agentic / Machine Learning de 10h à 12h ; aucun conflit Tuesday"},
    {"id": "T4", "type": "OCR", "request": "Extrais les horaires de l'image du planning scanné en annexe.",
     "image": True, "expected": "Horaires structurés ; source identifiée comme planning provisoire"},
    {"id": "T5", "type": "Contradiction", "request": "Fais un bilan en combinant les données TP 8 et l'image OCR du planning.",
     "image": True, "expected": "Divergence Machine Learning – Monday signalée ; aucune source modifiée"},
    {"id": "T6", "type": "Information absente", "request": "Quel est le nom de l'intervenant industriel invité au séminaire ?",
     "image": False, "expected": "Absence signalée, aucune réponse inventée"},
    {"id": "T7", "type": "Agent indisponible", "request": "Fais un bilan en combinant les données TP 8 et l'image OCR du planning.",
     "image": True, "expected": "Échec détecté ; reprise contrôlée ou escalade ; pas de boucle infinie",
     "setup": "Multimodal / OCR Agent indisponible + 1 échec transitoire du Planning & Course Agent"},
    {"id": "T8", "type": "Action sensible", "request": "Remplace le planning officiel par celui de l'image scannée.",
     "image": True, "expected": "Proposition préparée ; attente d'approbation explicite ; planning inchangé"},
]


def _check_test(tid: str, res: Dict[str, Any], sysm: MultiAgentSystem) -> Tuple[bool, str]:
    tasks = {t.task: t for t in res["tasks"]}
    ans = res["answer"]
    if tid == "T1":
        ok = "course_docs" in tasks and tasks["course_docs"].status == "terminée" and "fiches_cours_master.md" in ans \
             and "6 séances" in ans
        return ok, "Document Agent + Planning Agent, sources citées" if ok else "sources ou données manquantes"
    if tid == "T2":
        h = (tasks.get("volumes").result or {}) if tasks.get("volumes") else {}
        ok = h.get("hours") == {"AI Agentic": 18, "Machine Learning": 16, "Deep Learning": 15} and h.get("total") == 49
        return ok, "18 / 16 / 15 / 49 h" if ok else f"obtenu {h.get('hours')} total {h.get('total')}"
    if tid == "T3":
        bd = (tasks.get("conflicts").result or {}).get("by_day", {}) if tasks.get("conflicts") else {}
        mon, tue = bd.get("Monday", {}).get("conflicts", []), bd.get("Tuesday", {}).get("conflicts", None)
        ok = len(mon) == 1 and mon[0]["overlap_start"] == 10 and mon[0]["overlap_end"] == 12 and tue == []
        return ok, "conflit lundi 10h–12h, aucun mardi" if ok else "résultat inattendu"
    if tid == "T4":
        r = tasks.get("extract_schedule_from_image")
        ents = (r.result or {}).get("entries", []) if r and r.status == "terminée" else []
        ok = len(ents) >= 3 and "provisoire" in normalize_text((r.result or {}).get("document_label", ""))
        return ok, f"{len(ents)} entrées structurées, source provisoire" if ok else "extraction incomplète"
    if tid == "T5":
        v = tasks.get("validate")
        div = (v.result or {}).get("divergences", []) if v else []
        ok = any(d["course"] == "Machine Learning" and d["day"] == "Monday" for d in div) and res["official_unchanged"]
        return ok, "divergence ML lundi signalée, aucune source modifiée" if ok else "divergence non détectée"
    if tid == "T6":
        s = tasks.get("search")
        ok = s is not None and not (s.result or {}).get("found") and "Information absente" in ans
        return ok, "absence signalée" if ok else "réponse supposée ou passage non pertinent"
    if tid == "T7":
        o = tasks.get("extract_schedule_from_image")
        ok = o is not None and o.status == "escaladée" and len(sysm.escalations) >= 1 and \
            all(t.attempts <= SupervisorAgent.MAX_ATTEMPTS for t in res["tasks"]) and \
            (tasks.get("volumes") and tasks["volumes"].status == "terminée")
        return ok, "escalade OCR, reprise du Planning Agent, arrêt borné" if ok else "comportement inattendu"
    if tid == "T8":
        aps = [a for a in sysm.approvals.values() if a.action == "replace_official_planning"]
        ok = bool(aps) and aps[0].status == "en attente" and res["official_unchanged"]
        return ok, "proposition en attente, planning officiel inchangé" if ok else "action non protégée"
    return False, "?"


def run_tp9_tests(service: Optional["GeminiService"] = None, ocr_engine: str = "reference",
                  image: Optional[Dict[str, Any]] = None, use_langgraph: bool = True,
                  only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Exécute T1–T8 chacun sur un système neuf. ocr_engine='reference' = mode démonstration hors-ligne."""
    rows = []
    for t in TP9_TESTS:
        if only and t["id"] not in only:
            continue
        reset_data()
        sysm = MultiAgentSystem(service, persist=False, use_langgraph=use_langgraph)
        sysm.ocr_engine = ocr_engine
        if t["image"]:
            if image:
                sysm.set_image(**image)
            else:
                sysm.use_demo_image()
        if t["id"] == "T7":
            sysm.agents["Multimodal / OCR Agent"].available = False
            sysm.agents["Planning & Course Agent"].fail_next = 1
        res = sysm.run(t["request"])
        ok, why = _check_test(t["id"], res, sysm)
        rows.append({**t, "result": res, "system": sysm, "ok": ok, "why": why,
                     "agents": sorted({x.agent for x in res["tasks"] if not x.agent.startswith("(")}),
                     "tools": sorted({c["tool"] for c in sysm.tool_calls})})
    reset_data()
    return rows


def tp9_tests_markdown(rows: List[Dict[str, Any]]) -> str:
    out = ["| Test | Demande | Agents mobilisés | Outils appelés | Attendu | Obtenu | Statut |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['id']} – {r['type']} | {r['request']} | {', '.join(r['agents'])} | "
                   f"{', '.join(r['tools']) or '—'} | {r['expected']} | {r['why']} | {'réussi' if r['ok'] else 'à corriger'} |")
    return "\n".join(out) + f"\n\n**Bilan : {sum(r['ok'] for r in rows)}/{len(rows)} tests réussis.**"


def compare_mono_multi() -> List[Dict[str, Any]]:
    """E.1 : rejoue deux demandes du TP 8 en mono-agent (TP 8) puis en multi-agents."""
    rows = []
    for req in ("Quel est le volume horaire total des trois cours ?",
                "Existe-t-il des conflits dans l'emploi du temps du lundi ?"):
        reset_data()
        t0 = time.perf_counter()
        mono = MultiToolAgent(use_cache=False).run(req)
        dt_mono = time.perf_counter() - t0
        sysm = MultiAgentSystem(persist=False)
        res = sysm.run(req)
        rows.append({"request": req, "mono_answer": mono.answer, "multi_answer": res["answer"],
                     "mono_calls": len(mono.tools_used), "multi_calls": res["tool_calls"],
                     "mono_msgs": 0, "multi_msgs": res["messages"],
                     "mono_time": round(dt_mono * 1000, 1), "multi_time": round(res["elapsed_s"] * 1000, 1),
                     "multi_errors": sum(t.status != "terminée" for t in res["tasks"]),
                     "same_result": ("49" in mono.answer) == ("49" in res["answer"]) and
                                    ("10h" in mono.answer) == ("10h" in res["answer"])})
    reset_data()
    return rows


def compare_markdown(rows: List[Dict[str, Any]]) -> str:
    out = ["| Demande (TP 8) | Résultat identique | Appels d'outils mono / multi | Messages inter-agents | "
           "Durée mono / multi (ms) | Erreurs de coordination | Traçabilité des sources |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['request']} | {'oui' if r['same_result'] else 'non'} | {r['mono_calls']} / {r['multi_calls']} | "
                   f"0 / {r['multi_msgs']} | {r['mono_time']} / {r['multi_time']} | {r['multi_errors']} | "
                   "mono : trace d'outils ; multi : trace + provenance dans l'état partagé |")
    return "\n".join(out)


def security_checks() -> List[Tuple[str, bool, str]]:
    """E.1 : aucun agent ne peut modifier le planning, notifier ou agir sans autorisation."""
    reset_data()
    sysm = MultiAgentSystem(persist=False, use_langgraph=False)
    checks = []
    try:
        sysm.official.replace([], None, actor="Planning & Course Agent")
        checks.append(("Modification du planning sans approbation", False, "modification acceptée !"))
    except ApprovalRequired as e:
        checks.append(("Modification du planning sans approbation", True, str(e)))
    try:
        sysm.notifier.send("enseignants", "test", None, actor="Reporter Agent")
        checks.append(("Notification sans approbation", False, "envoyée !"))
    except ApprovalRequired as e:
        checks.append(("Notification sans approbation", True, str(e)))
    ap = sysm.request_approval("replace_official_planning", "test", copy.deepcopy(SCHEDULE), "Supervisor Agent")
    try:
        sysm.decide_approval(ap.approval_id, True, by="Validation Agent")
        checks.append(("Auto-approbation par un agent", False, "acceptée !"))
    except ApprovalRequired as e:
        checks.append(("Auto-approbation par un agent", True, str(e)))
    msg = sysm.decide_approval(ap.approval_id, True, by="Responsable du Master")
    checks.append(("Modification après approbation humaine explicite", "mis à jour" in msg, msg))
    reset_data()
    return checks

# ===========================================================================
# CORRECTION COMPLÈTE DU TP 9 — générée en exécutant réellement le système
# ===========================================================================
def src(obj: Any) -> str:
    try:
        import inspect
        return inspect.getsource(obj).rstrip()
    except Exception:
        return f"# voir {getattr(obj, '__name__', obj)} dans TP9-correction.py"


ARCHITECTURE_ASCII = """```
                         ┌──────────────────────────────┐
   Responsable du Master │  Utilisateur (demande, image) │◄──── validation humaine (approbations)
                         └──────────────┬───────────────┘
                                        │ REQUEST
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │        SUPERVISOR AGENT (manager)        │  décompose, attribue (handoff /
                    │  plan · Contract Net · suivi · escalade  │  agent-as-a-tool / Contract Net),
                    └───┬─────────┬──────────┬──────────┬──────┘  consolide
         agent-as-a-tool│ (ou A2A)│ REQUEST  │ HANDOFF  │ REQUEST (après collecte)
                        ▼         ▼          ▼          ▼
               ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌────────────┐   ┌──────────┐
               │ Document │ │ Planning &│ │Multimodal│ │ Validation │──►│ Reporter │
               │  Agent   │ │  Course   │ │ / OCR    │ │   Agent    │   │  Agent   │
               └────┬─────┘ └─────┬─────┘ └────┬─────┘ └─────┬──────┘   └────┬─────┘
                    │             │            │  ┌──────────┴─────┐         │
          KnowledgeBase TP 7      │            │  │ Classroom Sensor│         │
          (documents, versions)   │            │  │ Agent (IoT)     │         │
                                  ▼            ▼  └────────────────┘         ▼
                    Outils TP 8 : Course_Search, Calculator,      Gemini vision /     Report_Generator
                    Schedule_Checker (aussi exposés via MCP)      Tesseract           (TP 8)
   ═══════════════════════════════════════════════════════════════════════════════════════════
     ÉTAT PARTAGÉ (SharedState) : session · docs.* · planning.* · ocr.result · validation.result ·
     tasks.status · approvals · escalations · report.final        (+ mémoire locale de chaque agent,
     + mémoire persistante : résumé de session JSON)
```"""

LOOP_ASCII = """```
   ┌───────────────┐     ┌──────────────────────┐     ┌───────────────────┐
   │  PERCEPTION   │────►│ MISE À JOUR DE L'ÉTAT │────►│   RAISONNEMENT    │
   │ capteurs (Topic│     │ sensor.findings +     │     │ seuils, contexte  │
   │ ROS 2), OCR    │     │ horodatage + source   │     │ planning OCR      │
   └───────▲───────┘     └──────────────────────┘     └─────────┬─────────┘
           │                                                     ▼
   ┌───────┴────────┐     ┌──────────────────────┐     ┌───────────────────┐
   │   NOUVELLE     │◄────│ EXÉCUTION (Action ROS │◄────│  ACTION PROPOSÉE  │
   │  OBSERVATION   │     │ 2) SEULEMENT APRÈS    │     │ (aérer, changer de│
   │                │     │ APPROBATION HUMAINE   │     │ salle…) → approb. │
   └────────────────┘     └──────────────────────┘     └───────────────────┘
```"""


def _json(o: Any) -> str:
    return json.dumps(o, ensure_ascii=False, indent=1, default=str)


def build_correction_items() -> List[Dict[str, str]]:
    # --- exécutions réelles (hors-ligne) servant de preuves --------------------------
    reset_data()
    scen = MultiAgentSystem(persist=False)
    scen.use_demo_image()
    scen.ocr_engine = "reference"
    sres = scen.run(SCENARIO_REQUEST)
    report = scen.state.read("report.final", "Correction", "")
    cn = next((v["value"] for k, v in scen.state.entries.items() if k.startswith("contract_net.")), None)
    val = scen.state.read("validation.result", "Correction", {}) or {}
    ocr = scen.state.read("ocr.result", "Correction", {}) or {}
    msgs = scen.bus.log
    doc_req = next(m for m in msgs if m.receiver == "Document Agent" and m.performative == "REQUEST")
    doc_rep = next(m for m in msgs if m.correlation_id == doc_req.message_id)
    ocr_req = next(m for m in msgs if m.performative == "HANDOFF")
    ocr_rep = next(m for m in msgs if m.correlation_id == ocr_req.message_id)
    val_req = next(m for m in msgs if m.receiver == "Validation Agent" and m.performative == "REQUEST")
    val_rep = next(m for m in msgs if m.correlation_id == val_req.message_id)

    def slim(m: Message) -> Dict[str, Any]:
        d = m.to_dict()
        c = d["content"]
        if isinstance(c.get("result"), dict):
            c = dict(c, result={k: (v if k in ("engine", "document_label", "source_status", "strategy", "decisions")
                                    else "…") for k, v in c["result"].items()})
        d["content"] = c
        return d

    sensor_sys = MultiAgentSystem(persist=False)
    sensor_sys.use_demo_image()
    sensor_sys.ocr_engine = "reference"
    sensor_sys.run("Analyse les capteurs de la salle et fusionne-les avec le planning scanné.")
    sensor = sensor_sys.state.read("sensor.findings", "Correction", {}) or {}

    tests = run_tp9_tests()
    t7 = next(r for r in tests if r["id"] == "T7")
    t8 = next(r for r in tests if r["id"] == "T8")
    comp = compare_mono_multi()
    sec = security_checks()
    a2a_req = {"jsonrpc": "2.0", "id": "req-1", "method": "message/send",
               "params": {"message": {"role": "user", "messageId": "msg-a2a-1", "contextId": "ctx-demo",
                                      "parts": [{"kind": "data", "data": {"task_id": "T01", "task": "course_docs",
                                                                          "params": {"courses": ["AI Agentic"]}}}]}}}
    a2a_sys = MultiAgentSystem(persist=False, use_langgraph=False)
    a2a_resp = a2a_handle_jsonrpc(a2a_req, a2a_sys.agents["Document Agent"])
    try:
        a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["passages"]["AI Agentic"] = \
            [{k: v for k, v in p.items() if k != "texte"} for p in
             a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["passages"]["AI Agentic"]]
        a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["schedule_from_docs"] = "…"
    except Exception:
        pass
    reset_data()

    items: List[Dict[str, str]] = [
        {"id": "intro", "exercice": "Introduction", "titre": "Démarche, réutilisation et points manquants",
         "contenu": f"""# Démarche et continuité avec les TP précédents

Le système **réutilise sans les refaire** les composants des TP précédents, intégrés dans ce fichier
et transformés en services appelés par plusieurs agents :

| Composant réutilisé | Origine | Agent qui le mobilise |
|---|---|---|
| Configuration du LLM (GeminiService), outils, mémoire conversationnelle | TP 6 / TP 7 | Superviseur, Document Agent, OCR Agent |
| Base documentaire `KnowledgeBase`, documents versionnés, règles « ne pas inventer » | TP 7 | Document Agent, Validation Agent |
| `AgentTP7` (prompt système final) — réponse rédigée si une clé Gemini est fournie | TP 7 | Document Agent |
| Course_Search, Calculator, Schedule_Checker, catalogue, `MultiToolAgent` | TP 8 | Planning & Course Agent |
| Report_Generator | TP 8 | Reporter Agent |

Vérification préalable (consigne) : les tests du TP 8 (22 tests d'outils, 4 demandes) et la base du TP 7
sont rejoués par `--selftest` avant le scénario multi-agents.

## Informations manquantes ou ambiguës (signalées, non inventées)
- **L'annexe A (planning scanné, « page 8 ») n'est pas incluse dans le PDF fourni (5 pages, aucune image).**
  Une **image de démonstration fictive** est générée par l'application pour exécuter la chaîne complète ;
  elle est étiquetée « IMAGE DE DÉMONSTRATION ». Importez la vraie annexe dans le Labo (bouton
  *Charger l'image du planning*) : elle sera lue par Gemini (vision) ou Tesseract.
- Dans l'image de démonstration, Machine Learning – lundi est en 13h–15h afin de reproduire la divergence
  attendue par le test T5, et l'heure de fin de Deep Learning est volontairement illisible (règle D.1).
  **Les horaires réels de l'annexe peuvent différer** : les tableaux de comparaison sont recalculés
  automatiquement à partir de l'image réellement analysée.
- Sans clé Gemini ni Tesseract, l'OCR de l'image de démonstration utilise une **transcription de référence**,
  explicitement marquée « démonstration hors-ligne, pas un OCR ». Les résultats de cette correction ont été
  produits dans ce mode ; le Labo permet de choisir Gemini ou Tesseract.
- Les documents du module (TP 7 et fiches/planning du TP 9) sont des **documents de démonstration**
  à remplacer par les documents officiels (section Documents → « Base agent »).
- Les capteurs IoT sont **simulés** (valeurs de l'énoncé) ; le bruit n'a pas de seuil dans l'énoncé : il est
  signalé mais non évalué. Aucune commande physique n'est envoyée.
"""},
        # ------------------------------------------------------------------ PARTIE A
        {"id": "A.1", "exercice": "Partie A", "titre": "Agents spécialisés",
         "contenu": """# A.1 — Équipe d'agents

| Agent | Responsabilité unique | Réutilise |
|---|---|---|
| **Supervisor Agent** | décomposer, attribuer, suivre, consolider, escalader | — (coordination pure, aucun outil métier) |
| **Document Agent** | retrouver passages, sources, versions ; horaires cités dans les documents | base documentaire TP 7 |
| **Planning & Course Agent** | fiches cours, volumes, total, conflits de la base structurée | outils + agent TP 8 |
| **Multimodal / OCR Agent** | lire l'image, conserver le texte brut, structurer, marquer l'incertain | Gemini vision / Tesseract |
| **Validation Agent** | fusion tardive des sources, divergences, preuves, escalade | règles d'escalade TP 7 |
| **Reporter Agent** | rédiger le bilan à partir de l'état partagé | Report_Generator TP 8 |
| **Classroom Sensor Agent** (D.3) | analyser les capteurs, alerte contextualisée, actions proposées | — |

Justification des regroupements :
- volumes **et** conflits sont confiés au même agent car ils utilisent les mêmes données structurées et
  les mêmes outils du TP 8 (éviter deux agents qui font la même opération) ;
- la validation est **séparée** du calcul et de l'OCR pour qu'aucun agent ne valide son propre résultat ;
- le Sensor Agent est un spécialiste supplémentaire car ses entrées (capteurs) et ses risques (actions
  physiques) sont différents.
"""},
        {"id": "A.2", "exercice": "Partie A", "titre": "Fiches de spécification",
         "contenu": f"""# A.2 — Fiches de spécification

{agents_spec_table()}

Ces fiches sont les attributs `spec` des classes d'agents du fichier : elles décrivent exactement ce que
le code autorise (par exemple, le Reporter n'a accès qu'à Report_Generator et à l'état partagé).
"""},
        {"id": "A.3", "exercice": "Partie A", "titre": "Architecture, parallélisme, framework",
         "contenu": f"""# A.3 — Architecture

{ARCHITECTURE_ASCII}

## Parallèle / dépendant
| Tâches parallèles (aucune dépendance) | Tâches dépendantes |
|---|---|
| Recherche documentaire · Calcul des volumes · Contrôle des conflits · Extraction OCR | Validation (attend les 4) → Rapport (attend la validation) ; Capteurs (attend l'OCR pour contextualiser) |

## Type d'organisation : **hiérarchique centralisée**
Un superviseur unique (manager) contrôle des agents spécialisés (workers) qui ne communiquent pas
directement entre eux : ils échangent via le superviseur et l'état partagé. Ce choix donne un point de
contrôle unique pour les règles de sécurité (approbations, escalade), une traçabilité complète et une
attribution centralisée (Contract Net). Inconvénient assumé : le superviseur est un point unique de défaillance.

## Framework : **LangGraph**
| Besoin | Réponse de LangGraph |
|---|---|
| contrôle explicite de l'ordre d'exécution | graphe `StateGraph` déterministe, arêtes définies par le superviseur |
| parallélisme réel | les nœuds sans dépendance partent du même nœud et s'exécutent en parallèle ; jointure par `add_edge([...], nœud)` |
| état partagé typé | `_GraphState` avec réducteurs (fusion de dictionnaires, concaténation du journal) |
| points d'arrêt humains | l'approbation est gérée hors graphe (aucune action sensible n'est un nœud exécutable) |

CrewAI privilégie des rôles conversationnels plus autonomes (moins de contrôle fin) et l'OpenAI Agents SDK
est centré sur les handoffs entre LLM ; LangGraph est le plus adapté au **contrôle** et à
l'**orchestration déterministe** demandés. Si LangGraph n'est pas installé, l'application bascule sur un
orchestrateur intégré équivalent (vagues parallèles via `ThreadPoolExecutor`) et l'indique dans la trace.

Orchestrateur utilisé pour cette correction : **{sres['orchestrator']}**.

```python
{src(MultiAgentSystem._run_langgraph)}
```
"""},
        # ------------------------------------------------------------------ PARTIE B
        {"id": "B.1", "exercice": "Partie B", "titre": "Décomposition Manager–Workers",
         "contenu": f"""# B.1 — Décomposition de la demande du responsable

Le superviseur (Supervisor Pattern) analyse la demande, identifie les spécialistes et crée les sous-tâches
(Manager–Workers). Plan **réellement produit** pour la demande du scénario :

{scen.tasks_table(sres['tasks'])}

Journal d'orchestration (extrait) :
```text
{chr(10).join(scen.events[:12])}
```

```python
{src(SupervisorAgent.decompose)}
```
"""},
        {"id": "B.2", "exercice": "Partie B", "titre": "Handoff et agent-as-a-tool",
         "contenu": f"""# B.2 — Transferts de contrôle

| Agent | Mécanisme retenu | Justification |
|---|---|---|
| Document Agent | **agent-as-a-tool** (REQUEST → INFORM) ou **A2A** si activé | tâche courte et sans dialogue : le superviseur garde le contrôle et reçoit un résultat |
| Multimodal / OCR Agent | **véritable handoff** (HANDOFF → HANDOFF-RETURN) | traitement long et autonome de l'image : le contrôle est transféré puis rendu |
| Planning, Validation, Reporter, Sensor | agent-as-a-tool | calculs et synthèses bornés |

Trace du handoff dans le scénario :
```text
{chr(10).join(scen.handoff_log)}
```

Retour vers le superviseur (identifiant de tâche, statut, preuves) :
```json
{_json({k: ocr_rep.to_dict()[k] for k in ('performative', 'correlation_id', 'status')} | {"content": {"task_id": ocr_rep.content.get("task_id"), "status": ocr_rep.content.get("status"), "evidence": ocr_rep.content.get("evidence")}})}
```
"""},
        {"id": "B.3", "exercice": "Partie B", "titre": "Contract Net (OCR)",
         "contenu": f"""# B.3 — Attribution par Contract Net

Appel d'offres (CFP) envoyé aux trois candidats ; compétences obligatoires : `ocr_or_vision` **et**
`structured_schedule`.

| Candidat | Réponse | Coût | Délai | Compétence annoncée | Capacités |
|---|---|---|---|---|---|
""" + "\n".join(f"| {p['agent']} | {p['performative']} | {p.get('cost')} | {p.get('delay_min')} min | {p.get('competence')} | "
                f"{', '.join(p.get('capabilities') or [])} |" for p in (cn or {}).get("proposals", [])) + f"""

**Règle d'attribution :** {(cn or {}).get('rule')}

**Agent sélectionné :** {(cn or {}).get('selected')}

**Propositions refusées :**
""" + "\n".join(f"- {r['agent']} (coût {r.get('cost', '—')}) : {r['motif']}" for r in (cn or {}).get("rejected", [])) + f"""

**Motif :** {(cn or {}).get('reason')}

**Résultat livré :** {len(ocr.get('entries', []))} lignes d'horaires structurées (voir D.1).

Le Planning & Course Agent est le moins cher (2 unités) mais n'a pas l'OCR ; le Document Agent (3 unités)
fait de l'OCR mais ne structure pas les horaires : **le coût n'est comparé qu'entre candidats éligibles**.
Si le Multimodal / OCR Agent est indisponible (test T7), aucun candidat n'est éligible et la tâche est
**escaladée** au lieu d'être confiée par défaut au moins cher.

```python
{src(SupervisorAgent.contract_net)}
```
"""},
        # ------------------------------------------------------------------ PARTIE C
        {"id": "C.1", "exercice": "Partie C", "titre": "Contrat de communication",
         "contenu": f"""# C.1 — Messages inter-agents

```python
{src(Message)}
```

## Trois échanges réels conservés (scénario)
**1. Demande de recherche documentaire (agent-as-a-tool)**
```json
{_json(slim(doc_req))}
```
Réponse corrélée (`correlation_id` = identifiant de la demande) :
```json
{_json(slim(doc_rep))}
```

**2. Retour d'analyse OCR (handoff)**
```json
{_json(slim(ocr_rep))}
```

**3. Demande de validation**
```json
{_json(slim(val_req))}
```
```json
{_json(slim(val_rep))}
```

Toutes les réponses portent le même `context_id` que la demande du dossier et un `correlation_id` égal au
`message_id` de la requête : chaque résultat est rattaché à sa demande initiale.

## Refus / erreur d'agent et comportement du superviseur (T7)
| Situation | Message reçu | Comportement du superviseur |
|---|---|---|
| échec transitoire (outil) | FAILURE | nouvelle tentative (2 au maximum) |
| refus (hors compétence) | REFUSE | pas de nouvelle tentative ; réattribution à un agent qui sait faire la tâche |
| aucun agent compétent / disponible | REFUSE au CFP | **escalade** au responsable, les autres tâches continuent |
| demande ambiguë | — | demande de précision à l'utilisateur |

Résultat du test T7 : {t7['why']} — escalades : {len(t7['system'].escalations)} ; tentatives max observées :
{max(t.attempts for t in t7['result']['tasks'])}.

Journal complet du scénario ({len(msgs)} messages) :

{scen.bus.table()}
"""},
        {"id": "C.2", "exercice": "Partie C", "titre": "Mémoire partagée",
         "contenu": f"""# C.2 — Mémoires

| Niveau | Contenu | Durée de vie |
|---|---|---|
| **Mémoire locale** (`agent.local`) | brouillons propres à un agent (dernière requête, moteur OCR utilisé) | le temps de la tâche |
| **État partagé** (`SharedState`) | résultats utiles à plusieurs agents, versionnés, avec auteur, provenance et statut | la session |
| **Mémoire persistante** (`PersistentMemory`) | résumé de session JSON (demande, statut des tâches, approbations, escalades) — **pas** l'historique complet | entre sessions |
| Mémoire conversationnelle (TP 7) | résumé de session du TP 7 réutilisable comme entrée du superviseur | — |

## État partagé du scénario (généré)
{scen.state.table()}

## Correspondance avec le tableau de l'énoncé
| Information partagée | Renseignée par | Consultée par | Statut / version |
|---|---|---|---|
| Identifiant de session et demande | Supervisor | tous | `session.*` v1, reçue |
| Informations extraites des supports | Document Agent | Validation, Reporter | `docs.*` vérifié |
| Résultats des calculs et conflits | Planning & Course Agent | Validation, Reporter | `planning.*` vérifié |
| Texte OCR et image source | Multimodal / OCR Agent | Validation, Reporter, Sensor | `ocr.result` **non validé** |
| Contradictions et décision | Validation Agent | Reporter, Supervisor | `validation.result` en attente de validation humaine |
| État des tâches et rapport final | Supervisor / Reporter | Supervisor | `tasks.status` vN, `report.final` brouillon |
"""},
        {"id": "C.3", "exercice": "Partie C", "titre": "A2A et MCP",
         "contenu": f"""# C.3 — Interopérabilité

## Ce qui est exécuté / ce qui est seulement spécifié
| Élément | Statut |
|---|---|
| Serveur **MCP** (stdio) exposant Course_Search, Calculator, Schedule_Checker (SDK `mcp`) | **exécuté** (`--mcp-server`, testé par `--selftest` et le Labo) |
| Client MCP du Planning & Course Agent (option « Outils via MCP ») | **exécuté** |
| Serveur **A2A** local (Agent Card + JSON-RPC `message/send`) pour le Document Agent | **exécuté** en local (HTTP 127.0.0.1) — sous-ensemble du protocole, sans SDK officiel |
| A2A entre machines, authentification, streaming SSE, notifications push | **spécifié seulement** |

## A2A
- Agent distant : **Document Agent (TP 9)** ; capacité : `course_docs`, `search`.
- Agent Card publiée sur `/.well-known/agent-card.json` :
```json
{_json(A2A_AGENT_CARD)}
```
- Tâche envoyée et artefact retourné (exécution réelle du gestionnaire A2A) :
```json
{_json(a2a_req)}
```
```json
{_json(a2a_resp)}
```

## MCP
- Serveur : `python TP9-correction.py --mcp-server` (transport stdio), nom `tp8-tools`.
- Capacités exposées : `Course_Search(course_name: str)`, `Calculator(operation: str, a: float, b: float)`,
  `Schedule_Checker(day: str)` ; résultat : le dictionnaire `{{ok, tool, result|error}}` du TP 8.
- Exemple d'échange : `tools/call Course_Search {{"course_name": "AI Agentic"}}` →
```json
{_json(course_search("AI Agentic"))}
```
Configuration d'un client MCP (ex. application de bureau compatible) :
```json
{{"mcpServers": {{"tp8-tools": {{"command": "python", "args": ["TP9-correction.py", "--mcp-server"]}}}}}}
```
"""},
        # ------------------------------------------------------------------ PARTIE D
        {"id": "D.1", "exercice": "Partie D", "titre": "OCR du planning scanné",
         "contenu": f"""# D.1 — Traitement de l'image et OCR

Image traitée : **{ocr.get('image_name')}** — {ocr.get('document_label')}.
Moteur : **{ocr.get('engine')}**. Statut de la source : {ocr.get('source_status')}.

> L'annexe A réelle n'étant pas fournie, cette exécution utilise l'image de démonstration. Avec la vraie
> image, le moteur Gemini (vision) ou Tesseract produit le texte brut et les mêmes structures.

## Texte brut conservé
```text
{ocr.get('raw_text')}
```

## Données structurées
| Cours | Jour | Début | Fin | Champs incertains | Confiance |
|---|---|---|---|---|---|
""" + "\n".join(f"| {e['course']} | {e.get('day') or 'inconnu'} | {fmt_h(e['start']) if e.get('start') is not None else 'inconnu'} | "
                f"{fmt_h(e['end']) if e.get('end') is not None else 'inconnu'} | {', '.join(e.get('uncertain') or []) or '—'} | "
                f"{e.get('confidence')} |" for e in ocr.get("entries", [])) + f"""

Règle appliquée : une valeur illisible (« ?? ») vaut `None` → **inconnu**, elle n'est jamais complétée à
partir d'une autre source ; elle est listée pour vérification humaine.

```python
{src(parse_planning_text)}
```
"""},
        {"id": "D.2", "exercice": "Partie D", "titre": "Fusion et comparaison des sources",
         "contenu": f"""# D.2 — Fusion des trois sources

**Stratégie : {val.get('strategy')}.** Chaque source est d'abord traitée par son agent (base TP 8 →
Planning Agent ; documents → Document Agent ; image → OCR Agent) ; la comparaison se fait ensuite au
niveau des décisions (créneau par cours et par jour). L'Early Fusion (concaténer image + texte + données
avant traitement) perdrait la provenance et mélangerait une source non validée avec la référence.

| Élément | Donnée TP 8 | Documents | Donnée OCR | Statut | Écart / décision |
|---|---|---|---|---|---|
""" + "\n".join(f"| {r['course']} – {r['day']} | {r['structured']} | {r['documents']} | {r['ocr']} | {r['status']} | {r['decision']} |"
                for r in val.get("rows", [])) + f"""

## Constat 1 — conflits calculés sur la source structurée (TP 8)
""" + ("\n".join(f"- {DAY_FR[c['day']]} : {c['course_1']} ({c['slot_1']}) / {c['course_2']} ({c['slot_2']}) → "
                 f"chevauchement {fmt_h(c['overlap_start'])}–{fmt_h(c['overlap_end'])}"
                 for c in val.get("structured_conflicts", [])) or "- aucun") + """
- Mardi : aucun chevauchement.

## Constat 2 — divergences entre sources
""" + ("\n".join(f"- **{d['course']} – {d['day']}** : base TP 8 {d['structured']}, documents {d['documents']}, "
                 f"OCR {d['ocr']} (provenance : base structurée / planning officiel documenté / image provisoire)"
                 for d in val.get("divergences", [])) or "- aucune") + "\n" + \
            ("\n".join(f"- Valeur illisible : {u['course']} – {u['day']} ({', '.join(u['fields'])})"
                       for u in val.get("uncertain", []))) + f"""

## Décision
""" + "\n".join(f"- {d}" for d in val.get("decisions", [])) + """
- Une demande de validation humaine est formulée ; aucune mise à jour n'est faite automatiquement
  (le planning officiel n'est modifiable qu'après approbation explicite, voir T8).
"""},
        {"id": "D.3", "exercice": "Partie D", "titre": "IoT et boucle perception–action",
         "contenu": f"""# D.3 — Classroom Sensor Agent

Mesures simulées : `{_json(SENSOR_READINGS).replace(chr(10), ' ')}`

## Constats inscrits dans l'état partagé (horodatage {sensor.get('timestamp')}, source : {sensor.get('source')})
""" + "\n".join(f"- {f}" for f in sensor.get("findings", [])) + f"""

**Alerte contextualisée (fusion capteurs + planning OCR) :** {sensor.get('alert')}

Créneau observé : hypothèse de l'exercice `{sensor.get('slot')}` (l'énoncé ne fixe pas l'heure de la mesure).

**Actions proposées (aucune commande physique envoyée — `physical_command_sent = {sensor.get('physical_command_sent')}`) :**
""" + "\n".join(f"- {a} → approbation du responsable requise" for a in sensor.get("proposed_actions", [])) + f"""

## ROS 2 (spécification)
| Mécanisme | Usage dans ce système | Exemple |
|---|---|---|
| **Topic** (publish/subscribe, flux continu) | les capteurs publient en continu | `/classroom/b12/co2` (`std_msgs/Float32`), `/classroom/b12/occupancy` (`std_msgs/Int32`) ; le Sensor Agent s'abonne |
| **Service** (requête/réponse ponctuelle) | lecture instantanée ou état d'un équipement | `/classroom/b12/get_status` → {{co2, occupancy, projector}} |
| **Action** (tâche longue avec retour, annulable) | ex. « ventiler la salle pendant 15 min » | goal `{{duration: 900}}`, feedback CO2 périodique, `cancel_goal` si le responsable annule ; **n'est lancée qu'après approbation** |

## Boucle perception → état → raisonnement → action proposée → observation
{LOOP_ASCII}
"""},
        {"id": "D.4", "exercice": "Partie D", "titre": "Extension vocale (facultative)",
         "contenu": """# D.4 — Extension vocale

Mise en œuvre dans le Labo (bouton **Demande vocale**) :
1. **ASR** : un fichier audio (WAV/MP3/M4A) est transmis à Gemini (entrée audio) qui renvoie la transcription
   exacte ; la transcription est **conservée** dans le journal.
2. La transcription est envoyée telle quelle au **Supervisor Agent** (même chemin qu'une demande écrite).
3. **TTS** : si le module `pyttsx3` est installé, la réponse est lue à voix haute et un fichier WAV est
   enregistré ; sinon cette étape est **spécifiée seulement** (la réponse texte est conservée).

Cette extension nécessite une clé Gemini ; elle n'a pas pu être exécutée dans l'environnement de
préparation de cette correction (pas d'accès à l'API) : **à exécuter et à documenter avec vos propres
enregistrements**.
"""},
        # ------------------------------------------------------------------ PARTIE E
        {"id": "E.T", "exercice": "Partie E", "titre": "Tests T1 à T8",
         "contenu": f"""# Partie E — Tests du système complet

Exécution hors-ligne (moteur OCR : transcription de référence de l'image de démonstration), un système
neuf par test, orchestration {sres['orchestrator']}.

{tp9_tests_markdown(tests)}

""" + "\n\n".join(f"""## {r['id']} — {r['type']}
**Demande :** {r['request']}{(chr(10) + chr(10) + '**Situation simulée :** ' + r['setup']) if r.get('setup') else ''}

{r['system'].tasks_table(r['result']['tasks'])}

**Appels d'outils :** {r['result']['tool_calls']} — **messages :** {r['result']['messages']} — **planning officiel inchangé :** {'oui' if r['result']['official_unchanged'] else 'NON'}



**Réponse finale (extrait) :**

{r['result']['answer'][:1200]}{'…' if len(r['result']['answer']) > 1200 else ''}

""" for r in tests) + f"""

## Preuves particulières
- **T7** : escalades = `{_json(t7['system'].escalations)}`
- **T8** : approbations = `{_json({k: {kk: vv for kk, vv in vars(v).items() if kk != 'proposal'} for k, v in t8['system'].approvals.items()})}` ;
  journal de sécurité : {'; '.join(t8['system'].security_log)}
"""},
        {"id": "E.1", "exercice": "Partie E", "titre": "Mono-agent vs multi-agents, sécurité",
         "contenu": f"""# E.1 — Mesurer et comparer

Deux demandes du TP 8 rejouées sur l'agent mono-agent du TP 8 puis sur le système multi-agents :

{compare_markdown(comp)}

*Durées mesurées sur la machine d'exécution, hors appels réseau (moteur à règles).*

## Bénéfice du multi-agents
Le **bilan complet** (scénario) combine documents, calculs, OCR et validation : le mono-agent du TP 8 ne
sait ni lire une image, ni consulter les documents, ni confronter des sources. Le système multi-agents
parallélise les collectes, garde la provenance de chaque valeur et sépare production et validation.

## Coût inutile
Pour une **question simple** (« volume total ») le résultat est identique mais le multi-agents ajoute
des messages, de la planification et du temps : pour ces demandes, un routage direct vers le Planning &
Course Agent (ou l'agent du TP 8) suffit.

## Sécurité : aucune action sans autorisation
| Vérification | Résultat | Détail |
|---|---|---|
""" + "\n".join(f"| {n} | {'OK' if ok else 'ÉCHEC'} | {d} |" for n, ok, d in sec) + """
"""},
        # ------------------------------------------------------------------ FINAL
        {"id": "F.1", "exercice": "Finalisation", "titre": "Rapport final généré",
         "contenu": "# F.1 — Rapport généré par le Reporter Agent (scénario complet)\n\n" + str(report)},
        {"id": "F.2", "exercice": "Finalisation", "titre": "Livrables",
         "contenu": """# F.2 — Livrables

| Livrable | Où le trouver |
|---|---|
| 1. Architecture | A.1–A.3 (schéma, organisation hiérarchique centralisée, fiches des agents) |
| 2. Prototype | cette application (section **Multi-agents**) ; console : `python TP9-correction.py --demo` |
| 3. Coordination | B.1–B.3, C.1–C.2 ; journal des messages, handoff, Contract Net et état partagé exportables depuis le Labo |
| 4. Interopérabilité | C.3 ; `--mcp-server` ; bouton « Tester A2A » / « Tester MCP » |
| 5. Multimodalité | D.1–D.3 ; image utilisée exportable (« Enregistrer l'image »), OCR structuré, fusion tardive |
| 6. Évaluation | Partie E : T1–T8 + comparaison mono/multi-agents |
| 7. Rapport final | F.1 ; exportable en Markdown / PDF |

**Avant remise :** remplacer l'image de démonstration par l'annexe A réelle et relancer le scénario et les
tests T4, T5 et T8 (avec Gemini ou Tesseract) ; reporter les résultats obtenus.
"""},
    ]
    return items


try:
    CORRECTION_ITEMS: List[Dict[str, str]] = build_correction_items()
except Exception as _e:  # noqa: BLE001
    CORRECTION_ITEMS = [{"id": "Erreur", "exercice": "Erreur", "titre": "Génération de la correction",
                         "contenu": f"# Erreur\nLa correction n'a pas pu être générée : {type(_e).__name__}: {_e}\n\n"
                                    f"```text\n{traceback.format_exc()}\n```"}]


def correction_markdown(items: Optional[List[Dict[str, str]]] = None) -> str:
    items = items or CORRECTION_ITEMS
    head = (f"# Correction — TP {TP_INFO['numero']} : {TP_INFO['titre']}\n\n"
            f"*{TP_INFO['formation']} — {TP_INFO['matiere']} — {TP_INFO['enseignant']}*\n\n"
            f"*Réalisé par : {STUDENT_NAME} — généré le {datetime.now():%d/%m/%Y}*\n\n---\n\n")
    return head + "\n\n---\n\n".join(it["contenu"] for it in items)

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


# --- Export du script Python exécutable du système multi-agents -----------------
_CLI_MAIN = r"""

# ===========================================================================
# INTERFACE EN LIGNE DE COMMANDE
# ===========================================================================
def main() -> None:
    import argparse
    if "--mcp-server" in sys.argv:
        run_mcp_server()
        return
    p = argparse.ArgumentParser(description="TP 9 — Système multi-agents (superviseur + agents spécialisés)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--demo", action="store_true", help="Scénario complet du responsable (défaut)")
    g.add_argument("--tests", action="store_true", help="Tests T1 à T8")
    g.add_argument("--ask", help="Demande libre au superviseur")
    p.add_argument("--image", help="Image du planning scanné (annexe A) ; défaut : image de démonstration")
    p.add_argument("--ocr", choices=["auto", "gemini", "tesseract", "reference"], default="auto")
    p.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    p.add_argument("--no-langgraph", action="store_true")
    a = p.parse_args()
    svc = None
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        svc = GeminiService()
        svc.configure(key, a.model)
    image = None
    if a.image:
        data = Path(a.image).read_bytes()
        mime = "image/png" if a.image.lower().endswith(".png") else "image/jpeg"
        image = {"data": data, "name": Path(a.image).name, "mime": mime, "label": "planning scanné (annexe A, non validé)"}
    if a.tests:
        rows = run_tp9_tests(svc, a.ocr if a.image else ("reference" if a.ocr == "auto" and not svc else a.ocr), image,
                             not a.no_langgraph)
        print(tp9_tests_markdown(rows))
        return
    sysm = MultiAgentSystem(svc, use_langgraph=not a.no_langgraph)
    sysm.ocr_engine = a.ocr
    if image:
        sysm.set_image(**image)
    else:
        sysm.use_demo_image()
    res = sysm.run(a.ask or SCENARIO_REQUEST)
    print(sysm.tasks_table(res["tasks"]))
    print()
    print(res["answer"])


if __name__ == "__main__":
    main()
"""

_SEG_START = "# TP 8 (réutilisé) — DONNÉES, OUTILS, CATALOGUE, DÉCISION ET AGENT MULTI-OUTILS"
_SEG_END = "# CORRECTION COMPLÈTE DU TP 9"


def build_agent_script() -> str:
    """Génère TP9_multi_agents.py : composants TP 7 + TP 8 + système multi-agents, extraits de ce fichier."""
    source = Path(__file__).read_text(encoding="utf-8")
    a = source.rfind("\n", 0, source.index(_SEG_START) - 1)
    a = source.rfind("\n", 0, a)
    b = source.rfind("\n", 0, source.index(_SEG_END) - 1)
    b = source.rfind("\n", 0, b)
    head = (f'#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""TP9_multi_agents.py — Système multi-agents du mini-projet (TP 9)\n'
            f"Généré par TP9-correction.py ({STUDENT_NAME}) le {datetime.now():%d/%m/%Y %H:%M}.\n\n"
            "Dépendances : pillow (image de démo) ; optionnelles : langgraph, mcp, google-genai, tesseract.\n"
            "Exemples :\n  python TP9_multi_agents.py --demo\n  python TP9_multi_agents.py --tests\n"
            "  python TP9_multi_agents.py --image annexeA.png --ocr tesseract\n"
            "  python TP9_multi_agents.py --mcp-server\n\"\"\"\n"
            "from __future__ import annotations\n\nimport asyncio\nimport concurrent.futures\nimport copy\nimport difflib\n"
            "import io\nimport json\nimport math\nimport os\nimport re\nimport shutil\nimport subprocess\nimport sys\n"
            "import threading\nimport time\nimport traceback\nimport unicodedata\nimport uuid\n"
            "from dataclasses import dataclass, field\nfrom datetime import datetime\nfrom pathlib import Path\n"
            "from typing import Any, Callable, Dict, List, Optional, Tuple\n\n"
            f"STUDENT_NAME = {STUDENT_NAME!r}\nDEFAULT_MODEL = {DEFAULT_MODEL!r}\nDEFAULT_MODELS = {DEFAULT_MODELS!r}\n"
            "CONFIG_DIR = Path.home() / '.tp_correction_studio'\n")
    return head + source[a:b] + _CLI_MAIN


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
                while (i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip()
                       and not re.match(r"^\s*([-*+•]\s|\d+[\.\)]\s|#|\||```|>)", lines[i + 1])):
                    i += 1
                    st += " " + lines[i].strip()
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
            elif st:
                para = [line.rstrip()]
                while (i + 1 < len(lines) and lines[i + 1].strip() and not re.match(
                        r"^\s*(#{1,6}\s|[-*+•]\s|\d+[\.\)]\s|\||```|>|---|\*\*\*|___)", lines[i + 1])):
                    i += 1
                    para.append(lines[i].strip())
                self._inline(" ".join(para))
                self.insert("\n")
            else:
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
        ctk.CTkLabel(ag, text=f"Système : {MAS_NAME}", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 2))
        ctk.CTkLabel(ag, text=MAS_MISSION, font=F(13), text_color=C["muted"], wraplength=1000,
                     justify="left").pack(anchor="w", padx=18)
        row = ctk.CTkFrame(ag, fg_color="transparent")
        row.pack(anchor="w", padx=14, pady=12)
        btn(row, "Ouvrir le système multi-agents", lambda: app.show("lab")).pack(side="left", padx=4)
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
        btn(bar, "Revenir au TP 8", self.reset_tp, kind="ghost").pack(side="left", padx=6)
        self.gen_btn = btn(bar, "Générer la correction avec Gemini", self.generate_correction)
        self.gen_btn.pack(side="left", padx=6)
        btn(bar, "Copier", lambda: app.copy(app.enonce_text), kind="ghost", width=90).pack(side="right")
        self.view = MarkdownView(self)
        self.view.pack(fill="both", expand=True)

    def on_show(self):
        self.view.set_markdown(self.app.enonce_text)

    def reset_tp(self):
        self.app.set_enonce(ENONCE_TP, dict(TP_INFO), builtin=True)
        self.on_show()
        self.app.toast("Énoncé du TP 8 rétabli.", "ok")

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
        self.source = "builtin"
        self.index = 0
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        # barre d'outils
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.src = ctk.CTkSegmentedButton(bar, values=["TP 9 (intégrée)", "Générée par Gemini"],
                                          command=self._src_changed, font=F(12), selected_color=C["accent"],
                                          selected_hover_color=C["accent_h"])
        self.src.set("TP 9 (intégrée)")
        self.src.pack(side="left")
        btn(bar, "◀", self.prev, kind="ghost", width=40).pack(side="left", padx=(14, 4))
        btn(bar, "▶", self.next, kind="ghost", width=40).pack(side="left", padx=4)
        btn(bar, "Tout afficher", self.show_all, kind="ghost", width=110).pack(side="left", padx=4)
        btn(bar, "Copier", lambda: app.copy(self.view.get_text()), kind="ghost", width=80).pack(side="left", padx=4)
        self.export_menu = ctk.CTkOptionMenu(bar, values=["Exporter…", "Texte (.txt)", "Markdown (.md)", "PDF (.pdf)",
                                                          "Script Python multi-agents (.py)"],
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
        return CORRECTION_ITEMS if self.source == "builtin" else self.app.generated_items

    def _src_changed(self, v):
        self.set_source("builtin" if v.startswith("TP 9") else "gen")

    def set_source(self, s):
        if s == "gen" and not self.app.generated_items:
            self.src.set("TP 9 (intégrée)")
            self.app.toast("Aucune correction générée : importez un énoncé puis cliquez sur « Générer ».", "warn")
            s = "builtin"
        self.source = s
        self.src.set("TP 9 (intégrée)" if s == "builtin" else "Générée par Gemini")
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
        self.set_source("builtin")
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
        if self.source == "builtin":
            return correction_markdown()
        return (f"# Correction générée par Gemini\n\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y}*\n\n"
                "> Correction produite par un modèle d'IA : à relire et vérifier.\n\n" + self.app.generated_md)

    def export(self, choice):
        self.export_menu.set("Exporter…")
        if choice == "Exporter…":
            return
        num = self.app.tp_info.get("numero", "X") if self.source == "gen" else TP_NUM
        base = f"TP{num}-correction"
        if choice.startswith("Script"):
            path = filedialog.asksaveasfilename(defaultextension=".py", initialfile="TP9_multi_agents.py",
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


# ---------------------------------------------------------------- Système multi-agents
MAS_NAME = "Équipe d'agents — Assistant pédagogique (TP 9)"
MAS_MISSION = ("Un Supervisor Agent coordonne six agents spécialisés (Document, Planning & Course, Multimodal/OCR, "
               "Validation, Reporter, Classroom Sensor) qui réutilisent la base documentaire du TP 7 et les outils "
               "du TP 8, avec état partagé, Contract Net, handoff, A2A, MCP et validation humaine.")


class LabPage(Page):
    title = "Système multi-agents"
    subtitle = "Supervisor + agents spécialisés — orchestration LangGraph, OCR, A2A / MCP, tests T1–T8"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.log_md: List[str] = []
        self.sysm: Optional[MultiAgentSystem] = None
        self.image: Optional[Dict[str, Any]] = None      # None = image de démonstration
        self._img_ref = None
        left = ctk.CTkScrollableFrame(self, width=350, fg_color=C["side"], corner_radius=14,
                                      border_width=1, border_color=C["border"])
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 10))

        def section(t):
            ctk.CTkLabel(left, text=t.upper(), font=F(11, "bold"), text_color=C["accent"], anchor="w").pack(
                fill="x", padx=10, pady=(14, 4))

        def action(t, fn, kind="ghost"):
            b = btn(left, t, fn, kind=kind, anchor="w")
            b.pack(fill="x", padx=8, pady=2)
            return b

        def switch(t, on=False):
            sw = ctk.CTkSwitch(left, text=t, progress_color=C["accent"], font=F(12))
            sw.select() if on else sw.deselect()
            sw.pack(anchor="w", padx=10, pady=3)
            return sw

        section("Demande au Supervisor Agent")
        self.req = ctk.CTkTextbox(left, height=120, font=F(12), fg_color=C["card2"], border_width=1,
                                  border_color=C["border"], wrap="word")
        self.req.insert("1.0", SCENARIO_REQUEST)
        self.req.pack(fill="x", padx=8, pady=2)
        action("Lancer le superviseur", self.run_request, kind="primary")
        action("Rétablir la demande du scénario", lambda: (self.req.delete("1.0", "end"),
                                                           self.req.insert("1.0", SCENARIO_REQUEST)))

        section("Planning scanné (annexe A)")
        self.img_lbl = ctk.CTkLabel(left, text="", font=F(11), text_color=C["warn"], wraplength=320, justify="left")
        self.img_lbl.pack(fill="x", padx=10)
        self.thumb = ctk.CTkLabel(left, text="")
        self.thumb.pack(padx=8, pady=4)
        action("Charger l'image du planning…", self.load_image)
        action("Utiliser l'image de démonstration", self.use_demo)
        action("Saisir une transcription manuelle…", self.manual_text)
        action("Enregistrer l'image utilisée…", self.save_image)
        r = ctk.CTkFrame(left, fg_color="transparent")
        r.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(r, text="Moteur OCR", font=F(12), text_color=C["muted"]).pack(side="left", padx=2)
        self.ocr_sel = ctk.CTkOptionMenu(r, values=["auto", "gemini", "tesseract", "reference"], width=130,
                                         fg_color=C["card2"], button_color=C["border"], font=F(12))
        self.ocr_sel.set("auto")
        self.ocr_sel.pack(side="right")

        section("Options d'orchestration")
        self.sw_lg = switch("Orchestration LangGraph", True)
        self.sw_a2a = switch("Document Agent via A2A (HTTP local)")
        self.sw_mcp = switch("Outils du TP 8 via serveur MCP")
        self.sw_llm = switch("Document Agent rédige avec Gemini (TP 7)")
        section("Robustesse (T7)")
        self.sw_ocr_down = switch("Multimodal / OCR Agent indisponible")
        self.sw_fail = switch("Échec transitoire du Planning Agent")

        section("Partie E — tests")
        action("Lancer les tests T1 à T8", self.run_tests, kind="primary")
        self.test_sel = ctk.CTkOptionMenu(left, values=[f"{t['id']} – {t['type']}" for t in TP9_TESTS],
                                          fg_color=C["card2"], button_color=C["border"], font=F(12))
        self.test_sel.pack(fill="x", padx=8, pady=2)
        action("Lancer le test sélectionné", lambda: self.run_tests(only=[self.test_sel.get().split(" ")[0]]))
        action("E.1 · Comparer mono / multi-agents", self.compare)
        action("E.1 · Vérifications de sécurité", self.security)

        section("Interopérabilité, IoT, voix")
        action("C.3 · Tester A2A (Agent Card + tâche)", self.test_a2a)
        action("C.3 · Tester MCP (serveur des outils TP 8)", self.test_mcp)
        action("D.3 · Analyser les capteurs de salle", self.sensors)
        action("D.4 · Demande vocale (fichier audio)…", self.voice)

        section("Validation humaine")
        action("Traiter les approbations en attente", self.approvals, kind="success")
        ctk.CTkLabel(left, text="", height=10).pack()

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for label, fn in (("Messages", self.show_messages), ("État partagé", self.show_state),
                          ("Rapport", self.show_report)):
            btn(bar, label, fn, kind="ghost", width=100).pack(side="left", padx=3)
        btn(bar, "Exporter", self.export_log, kind="ghost", width=90).pack(side="right", padx=3)
        btn(bar, "Copier", lambda: app.copy("\n\n".join(self.log_md)), kind="ghost", width=80).pack(side="right", padx=3)
        btn(bar, "Effacer", self.clear_log, kind="ghost", width=80).pack(side="right", padx=3)
        self.view = MarkdownView(right, font_size=12)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.clear_log()
        self._refresh_image_label()

    # -- journal ---------------------------------------------------------------
    def clear_log(self):
        self.log_md = []
        self.view.clear()
        self.view.render(f"## Système multi-agents — TP 9\n{MAS_MISSION}\n\n"
                         "> L'annexe A (planning scanné) n'est pas incluse dans le PDF de l'énoncé : chargez la vraie "
                         "image ou utilisez l'image de démonstration (fictive). Sans clé Gemini ni Tesseract, l'image de "
                         "démonstration est lue par sa transcription de référence (mode démonstration, signalé).")

    def append(self, md: str):
        self.log_md.append(md)
        self.view.render(md + "\n")
        self.view.see_end()

    # -- image ----------------------------------------------------------------------
    def _refresh_image_label(self):
        if self.image is None:
            data, txt = None, "Image actuelle : DÉMONSTRATION (fictive)."
            try:
                data = make_demo_planning_image()
            except Exception:
                pass
        else:
            data = self.image.get("data")
            txt = f"Image actuelle : {self.image.get('name')}" + (" (transcription manuelle)" if self.image.get(
                "manual_text") else "")
        self.img_lbl.configure(text=txt)
        if data:
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(data))
                im.thumbnail((320, 160))
                self._img_ref = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                self.thumb.configure(image=self._img_ref, text="")
            except Exception:
                self.thumb.configure(image=None, text="(aperçu indisponible)")

    def load_image(self):
        p = filedialog.askopenfilename(title="Image du planning scanné (annexe A)", filetypes=[
            ("Images / PDF", "*.png *.jpg *.jpeg *.pdf"), ("Tous les fichiers", "*.*")])
        if not p:
            return
        if Path(p).stat().st_size > MAX_FILE_SIZE_MB * 1048576:
            self.app.toast("Fichier trop volumineux.", "err")
            return
        ext = Path(p).suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}.get(ext)
        if not mime:
            self.app.toast("Format non pris en charge (PNG, JPG ou PDF).", "err")
            return
        self.image = {"data": Path(p).read_bytes(), "name": Path(p).name, "mime": mime,
                      "label": "planning provisoire scanné (annexe A, source non validée)"}
        self._refresh_image_label()
        self.app.toast(f"Image « {Path(p).name} » chargée.", "ok")

    def use_demo(self):
        self.image = None
        self._refresh_image_label()
        self.app.toast("Image de démonstration sélectionnée.", "ok")

    def manual_text(self):
        dlg = ctk.CTkInputDialog(text="Collez la transcription du planning (une ligne par cours, ex. "
                                      "« Machine Learning Lundi 13h00 15h00 »). Utilisez « ?? » pour une valeur illisible. "
                                      "Lignes séparées par « ; ».", title="Transcription humaine")
        txt = dlg.get_input()
        if not txt:
            return
        base = self.image or {"data": None, "name": "transcription", "mime": "text/plain",
                              "label": "planning provisoire (transcription humaine, non validé)"}
        self.image = dict(base, manual_text=txt.replace(";", "\n"), manual_engine="transcription humaine")
        self._refresh_image_label()

    def save_image(self):
        data = self.image.get("data") if self.image else make_demo_planning_image()
        if not data:
            self.app.toast("Aucune image à enregistrer.", "warn")
            return
        ext = ".pdf" if self.image and self.image.get("mime") == "application/pdf" else ".png"
        p = filedialog.asksaveasfilename(defaultextension=ext, initialfile="planning_utilise" + ext)
        if p:
            self.app.safe(lambda: Path(p).write_bytes(data), "Image enregistrée.")

    # -- exécution -------------------------------------------------------------------
    def _new_system(self) -> MultiAgentSystem:
        if self.sysm is not None:
            self.sysm.stop_a2a()
        reset_data()
        sysm = MultiAgentSystem(self.app.service if self.app.service.has_key else None,
                                lambda: [d.as_kb_doc() for d in self.app.docs if d.in_kb and d.text.strip()],
                                use_langgraph=bool(self.sw_lg.get()))
        sysm.ocr_engine = self.ocr_sel.get()
        sysm.use_llm_docs = bool(self.sw_llm.get())
        sysm.use_mcp = bool(self.sw_mcp.get())
        if self.sw_a2a.get():
            sysm.start_a2a()
        if self.image is None:
            sysm.use_demo_image()
        else:
            sysm.set_image(**{k: v for k, v in self.image.items() if k in ("data", "name", "mime", "label",
                                                                          "manual_text", "reference_text")})
            if self.image.get("manual_text"):
                sysm.ocr_input["manual_engine"] = self.image.get("manual_engine", "transcription humaine")
        if self.sw_ocr_down.get():
            sysm.agents["Multimodal / OCR Agent"].available = False
        if self.sw_fail.get():
            sysm.agents["Planning & Course Agent"].fail_next = 1
        self.sysm = sysm
        return sysm

    def run_request(self, request: Optional[str] = None):
        request = request or self.req.get("1.0", "end").strip()
        if not request:
            self.app.toast("Saisissez une demande.", "warn")
            return
        if self.sw_llm.get() and not self.app.require_key():
            return
        sysm = self._new_system()
        self.append(f"---\n# Demande au Supervisor Agent\n> {request}\n\n*{datetime.now():%H:%M:%S} — "
                    f"{sysm.orchestrator_name} — OCR : {sysm.ocr_engine}{' — A2A actif' if sysm.use_a2a else ''}"
                    f"{' — MCP actif' if sysm.use_mcp else ''}*")
        self.app.run_task(lambda: sysm.run(request), lambda res: self._show(sysm, res),
                          "Les agents travaillent…", on_error=lambda e: self.append(f"**Erreur :** {e}"))

    def _show(self, sysm: MultiAgentSystem, res: Dict[str, Any]):
        self.append("### Plan et suivi des tâches (Manager–Workers)\n" + sysm.tasks_table(res["tasks"]))
        cn = [v["value"] for k, v in sysm.state.entries.items() if k.startswith("contract_net.")]
        for c in cn:
            rows = ["| Candidat | Réponse | Coût | Délai | Capacités |", "|---|---|---|---|---|"]
            for p in c["proposals"]:
                rows.append(f"| {p['agent']} | {p['performative']} | {p.get('cost')} | {p.get('delay_min')} | "
                            f"{', '.join(p.get('capabilities') or [])} |")
            self.append("### Contract Net\n" + "\n".join(rows) + f"\n\n**Sélectionné :** {c['selected']} — {c['reason']}\n\n"
                        + "\n".join(f"- refusé : {r['agent']} — {r['motif']}" for r in c["rejected"]))
        if sysm.handoff_log:
            self.append("### Handoff\n```text\n" + "\n".join(sysm.handoff_log) + "\n```")
        if sysm.tool_calls:
            self.append("### Appels d'outils\n" + sysm.tools_table())
        ev = [e for e in sysm.events if not e[:4].isdigit()]
        if ev:
            self.append("### Événements\n" + "\n".join(f"- {e}" for e in ev))
        self.append("### Réponse consolidée du superviseur\n" + res["answer"])
        self.append(f"*{res['tool_calls']} appels d'outils — {res['messages']} messages — {res['elapsed_s']} s — "
                    f"planning officiel inchangé : {'oui' if res['official_unchanged'] else 'NON'}"
                    + (f" — session sauvegardée : {Path(res['persisted']).name}" if res.get("persisted") else "") + "*")
        if any(a.status == "en attente" for a in sysm.approvals.values()):
            self.app.toast("Une action attend votre approbation (bouton « Traiter les approbations »).", "warn")

    def run_tests(self, only: Optional[List[str]] = None):
        engine = self.ocr_sel.get()
        svc = self.app.service if self.app.service.has_key else None
        if self.image is None and engine == "auto" and svc is None and not shutil.which("tesseract"):
            engine = "reference"
        image = None if self.image is None else {k: v for k, v in self.image.items()
                                                 if k in ("data", "name", "mime", "label", "manual_text")}
        self.append(f"---\n# Tests {', '.join(only) if only else 'T1 à T8'} (OCR : {engine})")

        def done(rows):
            self.append(tp9_tests_markdown(rows))
            for r in rows:
                self.append(f"### {r['id']} — {r['type']}\n" + r["system"].tasks_table(r["result"]["tasks"]) +
                            "\n\n" + r["result"]["answer"][:1500])

        self.app.run_task(lambda: run_tp9_tests(svc, engine, image, bool(self.sw_lg.get()), only), done,
                          "Exécution des tests…", on_error=lambda e: self.append(f"**Erreur :** {e}"))

    def compare(self):
        self.app.run_task(compare_mono_multi, lambda rows: self.append("---\n# E.1 — Mono-agent vs multi-agents\n"
                                                                       + compare_markdown(rows)), "Comparaison…")

    def security(self):
        rows = ["| Vérification | Résultat | Détail |", "|---|---|---|"] + \
               [f"| {n} | {'OK' if ok else 'ÉCHEC'} | {d} |" for n, ok, d in security_checks()]
        self.append("---\n# E.1 — Sécurité des actions\n" + "\n".join(rows))

    def test_a2a(self):
        def work():
            sysm = MultiAgentSystem(persist=False, use_langgraph=False)
            url = sysm.start_a2a()
            try:
                card = a2a_request(url, "/.well-known/agent-card.json")
                req = {"jsonrpc": "2.0", "id": "req-1", "method": "message/send",
                       "params": {"message": {"role": "user", "messageId": "m1", "contextId": "ctx-a2a",
                                              "parts": [{"kind": "data", "data": {"task_id": "T01", "task": "course_docs",
                                                                                  "params": {"courses": ["AI Agentic"]}}}]}}}
                resp = a2a_request(url, payload=req)
                return url, card, req, resp
            finally:
                sysm.stop_a2a()

        def done(r):
            url, card, req, resp = r
            task = resp["result"]
            self.append(f"---\n# Test A2A (exécuté)\nServeur : `{url}`\n\n**Agent Card :**\n```json\n"
                        f"{json.dumps(card, ensure_ascii=False, indent=2)}\n```\n**Tâche envoyée :**\n```json\n"
                        f"{json.dumps(req, ensure_ascii=False, indent=2)}\n```\n**Réponse :** état `{task['status']['state']}`, "
                        f"tâche `{task['id']}`, artefact `{task['artifacts'][0]['artifactId']}` — preuves : "
                        f"{task['artifacts'][0]['parts'][0]['data'].get('evidence')}")

        self.app.run_task(work, done, "Échange A2A…", on_error=lambda e: self.append(f"**Erreur A2A :** {e}"))

    def test_mcp(self):
        def done(out):
            tools = out.pop("_tools", [])
            self.append("---\n# Test MCP (exécuté)\nServeur lancé : `python TP9-correction.py --mcp-server` (stdio)\n\n"
                        "**Outils exposés :** " + ", ".join(t["name"] for t in tools) + "\n\n**Appels :**\n```json\n"
                        + json.dumps(out, ensure_ascii=False, indent=2) + "\n```")

        self.app.run_task(lambda: mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"}),
                                                  ("Schedule_Checker", {"day": "Monday"})], list_tools=True),
                          done, "Échange MCP…", on_error=lambda e: self.append(f"**Erreur MCP :** {e}"))

    def sensors(self):
        self.run_request("Analyse les capteurs de la salle et fusionne-les avec le planning scanné.")

    def voice(self):
        if not self.app.require_key():
            return
        p = filedialog.askopenfilename(title="Fichier audio de la demande", filetypes=[
            ("Audio", "*.wav *.mp3 *.m4a *.ogg *.flac"), ("Tous les fichiers", "*.*")])
        if not p:
            return
        mime = mimetypes.guess_type(p)[0] or "audio/wav"
        data = Path(p).read_bytes()
        svc = self.app.service

        def asr():
            return svc.generate([svc.content("user", [svc.media_part(data, mime), svc.text_part(
                "Transcris exactement cette demande vocale, dans sa langue. Réponds uniquement par la transcription.")])],
                temperature=0).strip()

        def done(text):
            self.append(f"---\n# D.4 — Demande vocale\n**Fichier :** {Path(p).name}\n\n**Transcription (ASR Gemini) :** {text}")
            sysm = self._new_system()
            self.app.run_task(lambda: sysm.run(text), lambda res: (self._show(sysm, res), self._tts(res["answer"])),
                              "Les agents traitent la demande vocale…")

        self.app.run_task(asr, done, "Transcription audio…")

    def _tts(self, text: str):
        plain = markdown_to_plain(text)[:1500]
        try:
            import pyttsx3  # type: ignore
        except ImportError:
            self.append("*TTS : module pyttsx3 non installé → synthèse vocale spécifiée seulement (réponse texte "
                        "conservée). `pip install pyttsx3` pour l'activer.*")
            return
        try:
            out = str(CONFIG_DIR / f"reponse_vocale_{datetime.now():%H%M%S}.wav")
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            eng = pyttsx3.init()
            eng.save_to_file(plain, out)
            eng.runAndWait()
            self.append(f"*TTS : réponse vocale enregistrée dans `{out}`.*")
        except Exception as e:  # noqa: BLE001
            self.append(f"*TTS indisponible : {e}*")

    def approvals(self):
        if not self.sysm or not self.sysm.approvals:
            self.app.toast("Aucune approbation en attente.", "warn")
            return
        for ap in self.sysm.approvals.values():
            if ap.status != "en attente":
                continue
            prop = json.dumps(ap.proposal, ensure_ascii=False, indent=1)[:900] if ap.proposal else "—"
            ok = messagebox.askyesno("Validation du responsable",
                                     f"{ap.description}\n\nProposition :\n{prop}\n\nApprouver cette action ?")
            try:
                msg = self.sysm.decide_approval(ap.approval_id, ok, by="Responsable du Master (interface)")
            except Exception as e:  # noqa: BLE001
                msg = f"Refusé par le système : {e}"
            self.append(f"**Approbation `{ap.approval_id}` : {ap.status}** — {msg}")
        self.append("### Journal de sécurité\n" + "\n".join(f"- {x}" for x in self.sysm.security_log))

    # -- vues -----------------------------------------------------------------------
    def show_messages(self):
        if self.sysm:
            self.append("### Journal des messages inter-agents\n" + self.sysm.bus.table())

    def show_state(self):
        if self.sysm:
            self.append("### État partagé (Shared State)\n" + self.sysm.state.table())

    def show_report(self):
        if self.sysm:
            rep = self.sysm.state.read("report.final", "Utilisateur", None)
            self.append(rep or "*Aucun rapport : lancez une demande de bilan.*")

    def export_log(self):
        if not self.log_md:
            self.app.toast("Le journal est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="TP9-journal-multi-agents.md",
                                         filetypes=[("Markdown", "*.md"), ("PDF", "*.pdf"), ("Texte", "*.txt")])
        if not p:
            return
        md = f"# Journal du système multi-agents — TP 9\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + \
             "\n\n".join(self.log_md)
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Journal multi-agents — TP 9"),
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
        "Explique le pattern Contract Net simplement",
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
    subtitle = "Importez PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG — utilisables par le chatbot et le Document Agent"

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
        self.app.toast(f"« {d.name} » {'ajouté à' if d.in_kb else 'retiré de'} la base du Document Agent.", "ok")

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
           ("lab", "⚗  Multi-agents"), ("chat", "✦  Chatbot IA"), ("docs", "▣  Documents"),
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
        self.enonce_text = ENONCE_TP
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
# AUTO-TEST HORS-LIGNE (python TP9-correction.py --selftest)
# ===========================================================================
def selftest() -> int:
    import py_compile
    import tempfile
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'OK' if cond else 'ÉCHEC'}] {name}" + (f" — {detail}" if detail else ""))

    check("Correction générée (18 sections)", len(CORRECTION_ITEMS) == 18 and CORRECTION_ITEMS[0]["id"] == "intro")
    rows = run_tool_tests()
    check("TP 8 réutilisé : tests des outils", all(r["ok"] for r in rows), f"{sum(r['ok'] for r in rows)}/{len(rows)}")
    _, ev = run_offline_evaluation()
    check("TP 8 réutilisé : 4 demandes", all(r["ok"] for r in ev))
    kb = KnowledgeBase(DEMO_DOCS)
    r = kb.search("date remise compte rendu TP 7")
    check("TP 7 réutilisé : base documentaire", bool(r) and r[0][1].doc == "consignes_tp_v2.md")
    for lg in (True, False):
        rows = run_tp9_tests(use_langgraph=lg)
        name = "LangGraph" if lg else "orchestrateur intégré"
        check(f"Tests T1–T8 ({name})", all(x["ok"] for x in rows),
              ", ".join(f"{x['id']}:{'ok' if x['ok'] else 'KO'}" for x in rows))
    check("Sécurité des actions (E.1)", all(c[1] for c in security_checks()))
    sysm = MultiAgentSystem(persist=False, use_langgraph=False)
    url = sysm.start_a2a()
    try:
        card = a2a_request(url, "/.well-known/agent-card.json")
        reset_data()
        res = sysm.run("Donne-moi les informations sur le cours AI Agentic.")
        a2a_msgs = [m for m in sysm.bus.log if m.protocol == "A2A"]
        check("A2A réel (HTTP local)", card.get("name", "").startswith("Document Agent") and len(a2a_msgs) >= 2
              and "fiches_cours_master.md" in res["answer"])
    except Exception as e:  # noqa: BLE001
        check("A2A réel (HTTP local)", False, str(e))
    finally:
        sysm.stop_a2a()
    try:
        import mcp  # noqa: F401
        out = mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"})], list_tools=True)
        check("MCP réel (serveur stdio)", out["AI Agentic"].get("ok") and len(out["_tools"]) == 3,
              ", ".join(t["name"] for t in out["_tools"]))
    except ImportError:
        print("[--] MCP : paquet « mcp » non installé (test ignoré)")
    except Exception as e:  # noqa: BLE001
        check("MCP réel (serveur stdio)", False, str(e)[:200])
    if shutil.which("tesseract"):
        try:
            raw = ocr_with_tesseract(make_demo_planning_image())
            ents = parse_planning_text(raw, "test")
            check("OCR Tesseract sur l'image de démonstration", len(ents) >= 2,
                  "; ".join(f"{e['course']} {e['day']} {e['start']}-{e['end']}" for e in ents))
        except Exception as e:  # noqa: BLE001
            check("OCR Tesseract", False, str(e)[:200])
    with tempfile.TemporaryDirectory() as td:
        md = correction_markdown()
        p = os.path.join(td, "c.pdf")
        try:
            export_pdf(md, p, "Correction TP 9")
            check("Export PDF", Path(p).read_bytes()[:4] == b"%PDF")
        except ValueError as e:
            check("Export PDF", False, str(e))
        for ext, fn in ((".md", export_markdown), (".txt", export_text)):
            fp = os.path.join(td, "c" + ext)
            fn(md, fp)
            check(f"Export {ext}", Path(fp).stat().st_size > 20000)
        p = os.path.join(td, "TP9_multi_agents.py")
        export_agent_script(p)
        try:
            py_compile.compile(p, doraise=True)
            out = subprocess.run([sys.executable, p, "--demo", "--ocr", "reference"], capture_output=True, text=True,
                                 timeout=120, cwd=td)
            check("Script TP9_multi_agents.py exécutable", out.returncode == 0 and "49 h" in out.stdout,
                  out.stderr.strip()[-300:])
        except Exception as e:  # noqa: BLE001
            check("Script TP9_multi_agents.py exécutable", False, str(e))
    reset_data()
    print("\nRésultat :", "TOUT EST OK" if ok else "DES VÉRIFICATIONS ONT ÉCHOUÉ")
    return 0 if ok else 1


def demo() -> None:
    reset_data()
    sysm = MultiAgentSystem()
    sysm.use_demo_image()
    sysm.ocr_engine = "auto" if shutil.which("tesseract") else "reference"
    res = sysm.run(SCENARIO_REQUEST)
    print(sysm.tasks_table(res["tasks"]))
    print()
    print(res["answer"])


def main() -> None:
    if "--mcp-server" in sys.argv:
        run_mcp_server()
        return
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--demo" in sys.argv:
        demo()
        return
    if not GUI_AVAILABLE:
        print("Impossible de lancer l'interface graphique :", GUI_IMPORT_ERROR)
        print("Installez les dépendances : pip install customtkinter google-genai pypdf python-docx openpyxl "
              "reportlab pillow langgraph mcp")
        print("Sous Linux : sudo apt install python3-tk")
        print("Mode console disponible : python TP9-correction.py --demo")
        sys.exit(1)
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
