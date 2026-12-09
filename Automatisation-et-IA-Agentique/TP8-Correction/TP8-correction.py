#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TP8-correction.py
=================

Application de correction du TP 8 « Conception d'un agent intelligent multi-outils avec
raisonnement et prise de décision autonome » (Masters S3 M2I – AI&DB, module
Automation & Agentic AI).

Étudiant : Kazdabi Nbark

Fonctionnalités principales
---------------------------
* Tableau de bord du TP, énoncé et correction complète (25 questions + tests de
  l'exercice 5), navigation question par question.
* « Labo Agent » : les 4 outils (Course_Search, Calculator, Schedule_Checker,
  Report_Generator), le catalogue d'outils, le mécanisme de décision et l'agent
  multi-outils sont réellement implémentés. Deux moteurs :
    - moteur à règles (hors-ligne, déterministe, sans clé API) ;
    - moteur Gemini (appel de fonctions natif, l'IA choisit les outils).
* Chatbot Gemini généraliste (toutes questions), réponses en streaming.
* Gestion de documents (PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG).
* Configuration de l'API Gemini depuis l'interface (clé masquée, test, modèle).
* Exports : TXT, Markdown, PDF et script Python exécutable de l'agent (TP8_agent.py).

Installation
------------
    pip install customtkinter google-genai pypdf python-docx openpyxl reportlab pillow

Lancement
---------
    python TP8-correction.py              # interface graphique
    python TP8-correction.py --selftest   # vérifications hors-ligne (sans GUI)
    python TP8-correction.py --demo       # exécute l'agent sur les 4 demandes du TP (console)

Aucune clé API n'est écrite dans ce fichier.
"""

from __future__ import annotations

import base64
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
# Métadonnées et énoncé du TP 8 (fourni par l'étudiant)
# ---------------------------------------------------------------------------
TP_NUM = "8"
TP_INFO: Dict[str, Any] = {
    "numero": "8",
    "titre": "Conception d'un agent intelligent multi-outils avec raisonnement et prise de décision autonome",
    "matiere": "Automation & Agentic AI",
    "formation": "Masters S3 : M2I – AI&DB",
    "enseignant": "Prof. Imane Lahbari",
    "objectifs": [
        "Développer un assistant pédagogique pour un responsable de formation",
        "Implémenter 4 outils : Course_Search, Calculator, Schedule_Checker, Report_Generator",
        "Construire un catalogue d'outils consultable par l'agent",
        "Analyser une demande et sélectionner dynamiquement les outils adaptés",
        "Enchaîner plusieurs appels et réutiliser les résultats intermédiaires",
        "Limiter les itérations, tester et analyser le comportement de l'agent",
    ],
    "exercices": [
        ("Exercice 1", "Implémentation et test des outils", "Q1 – Q5"),
        ("Exercice 2", "Construction du catalogue d'outils", "Q6 – Q8"),
        ("Exercice 3", "Mécanisme de prise de décision", "Q9 – Q13"),
        ("Exercice 4", "Développement de l'agent multi-outils", "Q14 – Q19"),
        ("Exercice 5", "Tests fonctionnels et évaluation", "4 tests"),
        ("Exercice 6", "Analyse du comportement de l'agent", "Q20 – Q25"),
    ],
    "nb_questions": 25,
}

ENONCE_TP = """# TP 8 : Conception d'un agent intelligent multi-outils
## avec raisonnement et prise de décision autonome

*Masters (S3) : M2I – AI&DB — Automation & Agentic AI — Prof. Imane Lahbari*

## Contexte du TP

Vous devez développer un assistant pédagogique intelligent destiné à aider un responsable de formation à analyser les cours d'un Master. L'assistant devra rechercher les informations relatives aux cours, calculer les volumes horaires, détecter les conflits dans un emploi du temps et produire un rapport synthétique.

L'objectif est de concevoir un agent capable d'analyser une demande, de sélectionner les outils adaptés, d'enchaîner plusieurs appels lorsque cela est nécessaire et d'exploiter les résultats intermédiaires pour produire une réponse.

## Données mises à votre disposition

**1. Base de données des cours**
```python
courses = {
 "AI Agentic": {"sessions": 6, "hours_per_session": 3, "level": "Master"},
 "Machine Learning": {"sessions": 8, "hours_per_session": 2, "level": "Master"},
 "Deep Learning": {"sessions": 5, "hours_per_session": 3, "level": "Master"}
}
```

**2. Emploi du temps**
```python
schedule = [
 {"course": "AI Agentic", "day": "Monday", "start": 9, "end": 12},
 {"course": "Machine Learning", "day": "Monday", "start": 10, "end": 12},
 {"course": "Deep Learning", "day": "Tuesday", "start": 14, "end": 17}
]
```

## Outils à développer

| Outil | Fonction attendue |
|---|---|
| Course_Search | Rechercher les informations d'un cours à partir de son nom. |
| Calculator | Effectuer des opérations arithmétiques : addition, multiplication et division. |
| Schedule_Checker | Détecter les chevauchements entre les cours d'une journée donnée. |
| Report_Generator | Générer un rapport à partir des résultats obtenus. |

## Exercice 1 — Implémentation et test des outils

1. Implémenter en Python les quatre outils décrits précédemment.
2. Tester chaque outil indépendamment à l'aide de plusieurs exemples.
3. Prévoir le comportement de Course_Search lorsqu'un cours demandé n'existe pas.
4. Tester Calculator avec une division par zéro et avec une opération non prise en charge.
5. Vérifier que Schedule_Checker détecte correctement les chevauchements horaires.

## Exercice 2 — Construction du catalogue d'outils

6. Créer un catalogue regroupant les quatre outils disponibles.
7. Pour chaque outil, préciser son nom, sa description, ses paramètres, le type de chaque paramètre et le type de résultat retourné.
8. Définir une structure permettant à l'agent de consulter ce catalogue afin de choisir l'outil adapté à une demande.

## Exercice 3 — Mécanisme de prise de décision

9. Développer un mécanisme qui analyse la demande de l'utilisateur et identifie l'opération à réaliser.
10. Associer chaque type de demande à l'outil correspondant.
11. Traiter une demande portant sur le volume horaire d'un cours : rechercher d'abord les informations du cours, puis calculer son volume horaire.
12. Traiter une demande portant sur les conflits d'une journée : sélectionner la journée concernée et appeler l'outil de vérification de l'emploi du temps.
13. Prévoir le cas d'une demande nécessitant plusieurs outils, notamment la génération d'un rapport global.

## Exercice 4 — Développement de l'agent multi-outils

14. Développer la fonction principale de l'agent, chargée de recevoir et d'analyser la demande de l'utilisateur.
15. Permettre à l'agent de sélectionner dynamiquement un outil parmi ceux du catalogue.
16. Mettre en place l'exécution des outils et la récupération de leurs résultats.
17. Conserver les résultats intermédiaires afin qu'ils puissent être réutilisés par les étapes suivantes.
18. Permettre à l'agent d'enchaîner plusieurs appels d'outils avant de produire sa réponse finale.
19. Limiter le nombre d'itérations afin d'éviter une boucle d'appels infinie.

## Exercice 5 — Tests fonctionnels et évaluation

Exécuter l'agent avec les demandes suivantes :
- Combien d'heures comporte le cours AI Agentic ?
- Quel est le volume horaire total des trois cours ?
- Existe-t-il des conflits dans l'emploi du temps du lundi ?
- Génère un rapport global présentant le volume horaire des cours et les éventuels conflits.

Pour chaque test, vérifier la pertinence des outils sélectionnés, l'exactitude des résultats et la cohérence de la réponse finale.

## Exercice 6 — Analyse du comportement de l'agent

À partir des tests réalisés, répondre aux questions suivantes :

20. L'agent a-t-il sélectionné les outils appropriés pour chaque demande ? Justifier.
21. A-t-il correctement enchaîné plusieurs outils pour produire le rapport global ?
22. Comment l'agent réagit-il lorsqu'un cours demandé n'existe pas ?
23. Comment doit-il réagir lorsqu'un outil renvoie une erreur ou un résultat inattendu ?
24. Quelles améliorations pourraient réduire le nombre d'appels inutiles aux outils ?
25. Dans quelles situations une validation humaine serait-elle nécessaire avant l'exécution d'une action ?
"""

# ===========================================================================
# TP 8 — DONNÉES, OUTILS, CATALOGUE, DÉCISION ET AGENT MULTI-OUTILS
# (code Python pur : fonctionne sans Gemini ni interface graphique)
# ===========================================================================

AGENT_NAME = "Assistant pédagogique multi-outils"
AGENT_MISSION = ("Aider un responsable de formation à analyser les cours du Master : rechercher les cours, calculer "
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
# OUTILS TEXTE
# ===========================================================================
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
# CORRECTION COMPLÈTE DU TP 8 (les codes et résultats sont extraits/produits
# à partir du code réellement exécuté ci-dessus)
# ===========================================================================
def src(obj: Any) -> str:
    """Code source réel d'une fonction/classe de ce fichier (garantit la cohérence correction ↔ code)."""
    try:
        import inspect
        return inspect.getsource(obj).rstrip()
    except Exception:
        return f"# voir {getattr(obj, '__name__', obj)} dans TP8-correction.py"


def _catalog_table() -> str:
    rows = ["| Outil | Description | Paramètres (type) | Résultat retourné |", "|---|---|---|---|"]
    for t in CATALOG.describe():
        params = ", ".join(f"{p} : {s['type']}{'' if s.get('required') else ' (opt.)'}"
                           for p, s in t["parameters"].items())
        rows.append(f"| {t['name']} | {t['description']} | {params} | {t['returns']['type']} — "
                    f"{t['returns']['description']} |")
    return "\n".join(rows)


def _intent_table() -> str:
    rows = ["| Type de demande (intention) | Exemple | Outil(s) associé(s) |", "|---|---|---|"]
    ex = {"course_info": "Donne-moi les infos du cours Deep Learning", "course_hours": "Combien d'heures comporte AI Agentic ?",
          "total_hours": "Volume horaire total des trois cours ?", "conflicts": "Conflits du lundi ?",
          "report": "Génère un rapport global", "calculation": "Combien font 12 * 4 ?", "unknown": "Quelle est la météo ?"}
    for k, tools in INTENT_TOOLS.items():
        rows.append(f"| `{k}` — {INTENT_LABELS[k]} | {ex[k]} | {' → '.join(tools) or 'aucun (réponse directe)'} |")
    return "\n".join(rows)


def _analysis_table(requests: List[str]) -> str:
    rows = ["| Demande | Intention | Cours | Jours | Outils prévus |", "|---|---|---|---|---|"]
    for r in requests:
        a = analyze_request(r)
        rows.append(f"| {r} | `{a.intent}` | {', '.join(a.courses + a.unknown_courses) or '—'} | "
                    f"{', '.join(a.days) or '—'} | {', '.join(a.tools) or '—'} |")
    return "\n".join(rows)


def build_correction_items() -> List[Dict[str, str]]:
    results, evals = run_offline_evaluation()
    extra = {q: MultiToolAgent(use_cache=False).run(q) for q in EXTRA_TESTS}
    limited = MultiToolAgent(use_cache=False).run(EVAL_TESTS[3]["request"], max_iterations=5)
    cached_agent = MultiToolAgent(use_cache=True)
    cached_agent.run(EVAL_TESTS[1]["request"])
    second = cached_agent.run(EVAL_TESTS[3]["request"])
    n_cached = sum(s.cached for s in second.steps)
    tool_rows = run_tool_tests()
    n_ok = sum(r["ok"] for r in tool_rows)
    big = extra[EXTRA_TESTS[0]]

    items: List[Dict[str, str]] = [
        {"id": "intro", "exercice": "Introduction", "titre": "Architecture de la solution et hypothèses",
         "contenu": f"""# Architecture de la solution

L'agent suit le schéma classique **raisonner → agir (appeler un outil) → observer → recommencer**,
jusqu'à disposer de tout ce qu'il faut pour répondre.

```
 Demande utilisateur
        │
        ▼
 analyze_request()  ──► intention + cours + jours (Exercice 3)
        │
        ▼
 ┌──────────── boucle de l'agent (max_iterations) ─────────────┐
 │ decide(analyse, mémoire) ──► outil suivant OU réponse finale │
 │        │                                                     │
 │        ▼                                                     │
 │ ToolCatalog.call(outil, args)  (validation + exécution)      │
 │        │                                                     │
 │        ▼                                                     │
 │ remember(mémoire, observation)  (résultats intermédiaires)   │
 └──────────────────────────────────────────────────────────────┘
        │
        ▼
 compose()  ──► réponse finale + trace complète
```

Deux moteurs de décision sont fournis :
1. **Moteur à règles** (`MultiToolAgent`) : déterministe, hors-ligne, entièrement explicable.
   C'est lui qui produit les résultats de cette correction.
2. **Moteur Gemini** (`GeminiToolAgent`) : le LLM choisit lui-même les outils grâce à l'appel
   de fonctions natif de l'API (*function calling*) à partir du même catalogue.
   À lancer depuis le **Labo Agent** (clé API nécessaire).

## Hypothèses (non précisées par l'énoncé)
- **Volume horaire d'un cours** = `sessions × hours_per_session` (seule interprétation possible des données).
- **Chevauchement** : intervalles semi-ouverts `[début, fin[` ; deux cours qui se touchent (10-12 et
  12-14) ne sont pas en conflit.
- **Rapport global** : il couvre tous les cours de la base et tous les jours présents dans l'emploi du temps.
- **Calculator** ne fait que des opérations à deux opérandes (addition, multiplication, division),
  comme demandé : le total de 3 cours nécessite donc 2 additions.
- Les jours peuvent être donnés en anglais (Monday) ou en français (lundi).

Tous les tableaux « obtenu » de cette correction sont **générés en exécutant le code** au lancement
de l'application ; ils ne sont pas saisis à la main.
"""},
        # ------------------------------------------------------------ EX 1
        {"id": "Q1", "exercice": "Exercice 1", "titre": "Implémenter les quatre outils",
         "contenu": f"""# Q1 — Implémentation des quatre outils

Chaque outil renvoie un **dictionnaire homogène** : `{{"ok": True, "tool": ..., "result": ...}}` en cas de succès,
`{{"ok": False, "tool": ..., "error": ...}}` en cas d'échec. Ce format unique permet à l'agent de traiter tous
les résultats de la même manière (et de ne jamais planter sur une exception).

## Course_Search
```python
{src(course_search)}
```

## Calculator
```python
{src(calculator)}
```

## Schedule_Checker
La condition de chevauchement de deux intervalles est : $début_1 < fin_2$ **et** $début_2 < fin_1$.
```python
{src(schedule_checker)}
```

## Report_Generator
```python
{src(report_generator)}
```
"""},
        {"id": "Q2", "exercice": "Exercice 1", "titre": "Tester chaque outil indépendamment",
         "contenu": f"""# Q2 — Tests unitaires des outils

Chaque outil est appelé **seul**, via le catalogue (donc avec validation des arguments), sur des cas
normaux, des cas limites et des cas d'erreur. Le tableau ci-dessous est produit par `run_tool_tests()`.

{tool_tests_markdown(tool_rows)}

## Code de test
```python
{src(run_tool_tests)}
```
Dans l'application : **Labo Agent → Exercice 1 → Tester les outils**.
"""},
        {"id": "Q3", "exercice": "Exercice 1", "titre": "Course_Search : cours inexistant",
         "contenu": f"""# Q3 — Comportement quand le cours n'existe pas

## Choix de conception
- L'outil **ne lève pas d'exception** et **n'invente aucune donnée** : il renvoie `ok = False` avec un
  message explicite.
- Il ajoute la **liste des cours disponibles** et des **suggestions** proches (`difflib`, similarité ≥ 0,6)
  pour aider l'agent à corriger une faute de frappe.
- Il tolère la casse, les accents, les espaces multiples et quelques alias (ML, DL, IA agentique).

## Exemples obtenus
```python
>>> course_search("Big Data")
{json.dumps(course_search("Big Data"), ensure_ascii=False, indent=1)}

>>> course_search("Deep Lerning")
{json.dumps(course_search("Deep Lerning"), ensure_ascii=False, indent=1)}
```
"""},
        {"id": "Q4", "exercice": "Exercice 1", "titre": "Calculator : division par zéro, opération inconnue",
         "contenu": f"""# Q4 — Cas d'erreur de Calculator

```python
>>> calculator("divide", 10, 0)
{json.dumps(calculator("divide", 10, 0), ensure_ascii=False)}

>>> calculator("power", 2, 3)
{json.dumps(calculator("power", 2, 3), ensure_ascii=False)}

>>> calculator("add", "abc", 2)
{json.dumps(calculator("add", "abc", 2), ensure_ascii=False)}

>>> calculator("divide", 49, 3)
{json.dumps(calculator("divide", 49, 3), ensure_ascii=False)}
```

## Points importants
- La division par zéro est testée **avant** le calcul (pas de `ZeroDivisionError`).
- Les opérations acceptent des synonymes (`+`, `addition`, `plus`, `*`, `×`, `/`…), mais toute autre
  opération (puissance, soustraction, modulo) est **refusée** avec la liste des opérations disponibles :
  l'énoncé ne demande que l'addition, la multiplication et la division.
- Les booléens et les valeurs infinies/NaN sont refusés comme opérandes.
"""},
        {"id": "Q5", "exercice": "Exercice 1", "titre": "Vérifier la détection des chevauchements",
         "contenu": f"""# Q5 — Vérification de Schedule_Checker

## Sur les données du TP
- **Lundi** : AI Agentic 9h-12h et Machine Learning 10h-12h → chevauchement de **10h à 12h (2 h)**.
- **Mardi** : Deep Learning seul → aucun conflit.

```python
>>> schedule_checker("Monday")["result"]["conflicts"]
{json.dumps(schedule_checker("Monday")["result"]["conflicts"], ensure_ascii=False, indent=1)}
```

## Cas limites vérifiés (emplois du temps synthétiques)
| Cas | Conflits attendus | Pourquoi |
|---|---|---|
| 10-12 et 12-14 | 0 | intervalles qui se touchent seulement |
| 9-17 et 10-11 | 1 | un cours inclus dans un autre |
| 8-11, 9-12, 10-13 | 3 | toutes les paires se chevauchent (comparaison deux à deux) |
| 14-16 et 9-15 (non triés) | 1 | l'outil trie les créneaux avant comparaison |

Les quatre cas sont exécutés dans `run_tool_tests()` (voir Q2) : tous réussis.

Complexité : comparaison de toutes les paires, $O(n^2)$ — suffisant pour une journée de cours.
"""},
        # ------------------------------------------------------------ EX 2
        {"id": "Q6", "exercice": "Exercice 2", "titre": "Créer le catalogue d'outils",
         "contenu": f"""# Q6 — Catalogue des outils

Le catalogue est un dictionnaire `TOOL_CATALOG` (nom → fiche de l'outil), encapsulé dans la classe
`ToolCatalog`. Chaque fiche contient la **fonction Python** à exécuter, mais aussi les métadonnées
qui permettent à l'agent de raisonner sur l'outil sans l'exécuter.

```python
CATALOG = ToolCatalog(TOOL_CATALOG)
CATALOG.names()  # {CATALOG.names()}
```
"""},
        {"id": "Q7", "exercice": "Exercice 2", "titre": "Nom, description, paramètres, types, retour",
         "contenu": f"""# Q7 — Fiche de chaque outil

{_catalog_table()}

## Exemple de fiche complète (Calculator)
```python
"Calculator": {{
    "description": "{TOOL_CATALOG['Calculator']['description']}",
    "parameters": {{
        "operation": {{"type": "string", "required": True, "enum": ["add", "multiply", "divide"]}},
        "a": {{"type": "number", "required": True}},
        "b": {{"type": "number", "required": True}},
    }},
    "returns": {{"type": "number", ...}},
    "function": calculator,
    "keywords": [...],   # pour la sélection par mots-clés
    "intents": [...],    # types de demandes pour lesquels l'outil est utile
}}
```

Le même catalogue est converti automatiquement en **schéma JSON** pour l'API Gemini :
```json
{json.dumps(CATALOG.json_schema('Calculator'), ensure_ascii=False, indent=1)}
```
"""},
        {"id": "Q8", "exercice": "Exercice 2", "titre": "Structure de consultation du catalogue",
         "contenu": f"""# Q8 — Comment l'agent consulte le catalogue

La classe `ToolCatalog` offre à l'agent les opérations suivantes :

| Méthode | Rôle |
|---|---|
| `names()` / `describe()` | lister les outils et leurs fiches (sans le code) |
| `tools_for_intent(intent)` | outils utiles pour un type de demande |
| `rank_by_keywords(texte)` | classement des outils par mots-clés présents dans la demande |
| `validate(nom, args)` | vérifier paramètres obligatoires et types **avant** exécution |
| `call(nom, args)` | exécuter en sécurité (validation + capture d'exception) |
| `json_schema(nom)` | exporter la fiche pour un LLM (appel de fonctions) |

```python
{src(ToolCatalog)}
```

Exemple : `CATALOG.rank_by_keywords("Génère un rapport des conflits")` →
`{CATALOG.rank_by_keywords("Génère un rapport des conflits")}`
"""},
        # ------------------------------------------------------------ EX 3
        {"id": "Q9", "exercice": "Exercice 3", "titre": "Analyser la demande",
         "contenu": f"""# Q9 — Analyse de la demande

`analyze_request()` normalise le texte (minuscules, sans accents) puis extrait :
- l'**intention** (opération à réaliser), par règles de priorité : rapport > conflits > calcul >
  volume total > volume d'un cours > informations d'un cours ;
- les **cours** cités (noms exacts, alias) et les **cours inconnus** (« le cours X ») pour pouvoir les signaler ;
- les **jours** (anglais ou français) ;
- une **expression arithmétique** éventuelle (`12 * 4`).

```python
{src(analyze_request)}
```

## Résultats sur les demandes de test
{_analysis_table([t["request"] for t in EVAL_TESTS] + EXTRA_TESTS)}
"""},
        {"id": "Q10", "exercice": "Exercice 3", "titre": "Associer demande et outil",
         "contenu": f"""# Q10 — Association type de demande → outils

{_intent_table()}

```python
INTENT_TOOLS = {json.dumps(INTENT_TOOLS, ensure_ascii=False, indent=1)}
```

Cette table sert de **plan** ; l'ordre et le nombre exact d'appels sont décidés dynamiquement par
`decide()` selon ce qui est déjà en mémoire (Q15).
"""},
        {"id": "Q11", "exercice": "Exercice 3", "titre": "Volume horaire d'un cours",
         "contenu": f"""# Q11 — Rechercher le cours, PUIS calculer

La décision impose l'ordre : tant que les informations du cours ne sont pas en mémoire, l'agent
appelle `Course_Search` ; ensuite seulement il appelle `Calculator` avec les valeurs **issues de
l'observation** (et non saisies en dur).

{results[0].trace_markdown()}

**Réponse finale :** {results[0].answer}
"""},
        {"id": "Q12", "exercice": "Exercice 3", "titre": "Conflits d'une journée",
         "contenu": f"""# Q12 — Sélection de la journée et vérification

1. `analyze_request` détecte « lundi » → `Monday` (dictionnaire `DAY_ALIASES`).
2. `decide()` appelle `Schedule_Checker(day="Monday")`.
3. Si aucun jour n'est précisé, l'agent vérifie **chaque jour présent** dans l'emploi du temps (hypothèse).

{results[2].trace_markdown()}

**Réponse finale :** {results[2].answer}

Avec « Y a-t-il des conflits mardi ? » : {extra[EXTRA_TESTS[1]].answer}
"""},
        {"id": "Q13", "exercice": "Exercice 3", "titre": "Demande multi-outils : rapport global",
         "contenu": f"""# Q13 — Demande nécessitant plusieurs outils

Pour un rapport global, l'agent doit **combiner les quatre outils** :
1. `Course_Search` pour chaque cours (3 appels) ;
2. `Calculator` (multiplication) pour chaque volume (3 appels) ;
3. `Calculator` (addition) pour le total : 18 + 16 puis 34 + 15 (2 appels) ;
4. `Schedule_Checker` pour chaque jour de l'emploi du temps (lundi, mardi : 2 appels) ;
5. `Report_Generator` avec **tous les résultats intermédiaires** (1 appel).

Soit **11 appels d'outils**. La trace complète est donnée à l'exercice 5 (test T4).
"""},
        # ------------------------------------------------------------ EX 4
        {"id": "Q14", "exercice": "Exercice 4", "titre": "Fonction principale de l'agent",
         "contenu": f"""# Q14 — Fonction principale `run()`

```python
{src(MultiToolAgent.run)}
```

Elle reçoit la demande, l'analyse (`analyze_request`), initialise la mémoire puis exécute la boucle
décision → action → observation, et renvoie un `AgentResult` (réponse, trace, mémoire, nombre
d'itérations, motif d'arrêt).
"""},
        {"id": "Q15", "exercice": "Exercice 4", "titre": "Sélection dynamique de l'outil",
         "contenu": f"""# Q15 — Choix dynamique de l'outil suivant

L'outil n'est pas fixé à l'avance : à **chaque itération**, `decide()` regarde ce qui manque dans la mémoire
et choisit l'outil du catalogue capable de le fournir. Si un cours est introuvable, la suite du plan
s'adapte (pas de calcul pour ce cours).

```python
{src(MultiToolAgent.decide)}
```
"""},
        {"id": "Q16", "exercice": "Exercice 4", "titre": "Exécution et récupération des résultats",
         "contenu": f"""# Q16 — Exécution des outils

L'exécution passe toujours par `CATALOG.call(nom, args)` :
1. l'outil existe-t-il ? sinon erreur « outil inconnu » ;
2. validation des paramètres obligatoires et des types ;
3. exécution dans un `try/except` : une exception devient un résultat `ok = False`.

Le résultat est ensuite **toujours** un dictionnaire `ok / result / error` que l'agent sait interpréter.

```python
>>> CATALOG.call("Calculator", {{"operation": "multiply", "a": 6}})
{json.dumps(CATALOG.call("Calculator", {"operation": "multiply", "a": 6}), ensure_ascii=False)}
>>> CATALOG.call("Translator", {{}})
{json.dumps(CATALOG.call("Translator", {}), ensure_ascii=False)}
```
"""},
        {"id": "Q17", "exercice": "Exercice 4", "titre": "Mémoire des résultats intermédiaires",
         "contenu": f"""# Q17 — Conservation des résultats intermédiaires

La mémoire est un dictionnaire mis à jour après chaque observation par `remember()` :

| Clé | Contenu | Utilisée par |
|---|---|---|
| `courses` | fiches des cours trouvés | Calculator (séances × heures), Report_Generator |
| `missing` | cours introuvables + suggestions | réponse finale, notes du rapport |
| `hours` | volume de chaque cours | additions, rapport |
| `sum`, `summed` | total partiel et cours déjà additionnés | additions suivantes, rapport |
| `schedule` | résultat de Schedule_Checker par jour | rapport, réponse |
| `report` | rapport généré | réponse finale |
| `errors` | erreurs d'outils | réponse finale |

Mémoire finale du test T2 (volume total) :
```json
{json.dumps({k: v for k, v in results[1].memory.items() if k in ("hours", "sum", "summed")}, ensure_ascii=False, indent=1)}
```

```python
{src(MultiToolAgent.remember)}
```
"""},
        {"id": "Q18", "exercice": "Exercice 4", "titre": "Enchaîner plusieurs appels",
         "contenu": f"""# Q18 — Enchaînement de plusieurs outils

La boucle continue tant que `decide()` renvoie un appel d'outil ; la réponse finale n'est produite
que lorsque toutes les informations nécessaires sont en mémoire. Exemple : volume total
(8 appels enchaînés, chaque résultat étant réutilisé par l'appel suivant).

{results[1].trace_markdown()}

**Réponse finale :** {results[1].answer}
"""},
        {"id": "Q19", "exercice": "Exercice 4", "titre": "Limiter le nombre d'itérations",
         "contenu": f"""# Q19 — Garde-fou contre les boucles infinies

- Paramètre `max_iterations` (15 par défaut, ajustable dans le Labo).
- À la limite, l'agent **s'arrête**, signale l'arrêt de sécurité et renvoie un **résultat partiel**.
- Protections supplémentaires : cache des appels identiques (moteur à règles) et refus des appels
  répétés à l'identique (moteur Gemini).

Démonstration : rapport global avec `max_iterations=5` (11 appels nécessaires) :

**Motif d'arrêt :** `{limited.stopped}` après {limited.iterations} itérations.

> {limited.answer.replace(chr(10), ' ')}
"""},
        # ------------------------------------------------------------ EX 5
        {"id": "Ex5", "exercice": "Exercice 5", "titre": "Tests fonctionnels (4 demandes)",
         "contenu": f"""# Exercice 5 — Tests fonctionnels et évaluation

## Synthèse (moteur à règles, exécuté au lancement)
{evaluation_markdown(evals)}

Critères : **outils pertinents** (ensemble des outils utilisés = outils attendus), **exactitude**
(valeurs attendues présentes dans la réponse), **cohérence** (arrêt normal avec réponse finale).

## T1 — Combien d'heures comporte le cours AI Agentic ?
{results[0].trace_markdown()}

**Réponse :** {results[0].answer}

## T2 — Volume horaire total des trois cours
Vérification manuelle : 6×3 + 8×2 + 5×3 = 18 + 16 + 15 = **49 h**.

**Réponse :** {results[1].answer}

## T3 — Conflits du lundi
**Réponse :** {results[2].answer}

## T4 — Rapport global
{results[3].trace_markdown()}

**Rapport produit :**

{results[3].answer}

## Tests complémentaires
| Demande | Outils | Réponse |
|---|---|---|
""" + "\n".join(f"| {q} | {' → '.join(r.tools_used) or 'aucun'} | {r.answer.replace(chr(10), ' ')[:200]} |"
                for q, r in extra.items()) + """

Le moteur **Gemini** peut être évalué sur les mêmes demandes dans le Labo (bouton « Évaluer avec Gemini ») :
ses résultats dépendent du modèle et ne sont donc pas figés dans cette correction.
"""},
        # ------------------------------------------------------------ EX 6
        {"id": "Q20", "exercice": "Exercice 6", "titre": "Outils appropriés ?",
         "contenu": f"""# Q20 — Sélection des outils

**Oui** pour les quatre demandes (voir tableau de l'exercice 5) :
- T1 : `Course_Search` puis `Calculator` — il faut d'abord les données (séances, heures), puis le produit.
- T2 : `Course_Search` ×3 puis `Calculator` ×5 — trois volumes (×) et deux additions (+), car Calculator
  n'accepte que deux opérandes.
- T3 : `Schedule_Checker` seul — aucune donnée de cours ni calcul n'est nécessaire.
- T4 : les quatre outils — le rapport agrège volumes, total et conflits.

Aucun outil superflu n'est appelé (par exemple, pas de `Schedule_Checker` pour T1/T2) et la demande hors
périmètre (« météo ») ne déclenche **aucun** appel.

*Limite* : la décision repose sur des mots-clés ; une formulation inhabituelle (« cumul des créneaux »)
pourrait être mal classée. Le moteur Gemini est plus robuste à la paraphrase mais moins prévisible.
"""},
        {"id": "Q21", "exercice": "Exercice 6", "titre": "Enchaînement pour le rapport global",
         "contenu": f"""# Q21 — Enchaînement pour le rapport

**Oui** : {len(results[3].tools_used)} appels dans un ordre logique (recherche → volumes → total → conflits →
rapport). Chaque étape exploite les résultats précédents : les multiplications utilisent les valeurs
renvoyées par `Course_Search`, les additions utilisent les produits, et `Report_Generator` reçoit les
volumes, le total ({fmt_num(results[3].memory['sum'])} h) et la liste des conflits issus de la mémoire.

Le rapport contient les 3 volumes (18 h, 16 h, 15 h), le total de 49 h et le conflit du lundi de 10h à 12h,
conformément au calcul manuel.
"""},
        {"id": "Q22", "exercice": "Exercice 6", "titre": "Cours inexistant",
         "contenu": f"""# Q22 — Réaction à un cours inexistant

Demande : « {EXTRA_TESTS[0]} »

{big.trace_markdown()}

**Réponse :** {big.answer}

Comportement :
1. `Course_Search` renvoie une erreur explicite (pas d'exception, pas de valeur inventée) ;
2. le cours est placé dans `memory["missing"]` ; l'agent **n'appelle pas** Calculator pour ce cours ;
3. la réponse indique l'absence, propose d'éventuelles suggestions et la liste des cours disponibles ;
4. dans un rapport, le cours manquant apparaît dans les remarques au lieu de fausser le total.
"""},
        {"id": "Q23", "exercice": "Exercice 6", "titre": "Erreur ou résultat inattendu d'un outil",
         "contenu": """# Q23 — Gestion des erreurs et résultats inattendus

| Situation | Réaction attendue de l'agent |
|---|---|
| Erreur métier (cours introuvable, division par zéro, jour invalide) | ne pas masquer : expliquer l'erreur, proposer une alternative (suggestion, cours disponibles), continuer les autres sous-tâches |
| Arguments invalides (type, paramètre manquant) | détecté par `validate()` avant exécution ; corriger les arguments ou demander une précision |
| Exception imprévue dans l'outil | capturée par `call()` → résultat `ok = False`, consignée dans `errors` |
| Résultat incohérent (volume négatif, `start ≥ end`, NaN) | contrôle de vraisemblance ; le créneau invalide est ignoré et signalé dans `anomalies` |
| Erreur transitoire (réseau, quota API) | nouvelle tentative limitée avec délai croissant (déjà fait pour Gemini : 429/5xx) |
| Erreur persistante | arrêt propre, réponse partielle clairement identifiée, jamais de résultat inventé |

Principes : **ne jamais propager une valeur fausse** dans les étapes suivantes, **tracer** l'erreur,
**dégrader proprement** (répondre sur ce qui a fonctionné) et **escalader** à l'utilisateur quand la
décision lui revient.
"""},
        {"id": "Q24", "exercice": "Exercice 6", "titre": "Réduire les appels inutiles",
         "contenu": f"""# Q24 — Réduire le nombre d'appels

Mesure actuelle : T2 = {len(results[1].tools_used)} appels, T4 = {len(results[3].tools_used)} appels.

| Amélioration | Effet |
|---|---|
| **Cache** des résultats (déjà implémenté, `use_cache=True`) | après T2, le rapport T4 réutilise {n_cached} résultats sans rappeler l'outil |
| Mémoire partagée entre demandes de la session | T4 après T2 n'a plus besoin de rechercher ni de multiplier |
| Outil **batch** : `Course_Search(["A","B","C"])` | 3 appels → 1 |
| Opération `sum` sur une liste dans Calculator | 2 additions → 1 |
| Outil composé `Course_Hours(cours)` (recherche + calcul) | 2 appels → 1 par cours |
| `Schedule_Checker` sur toute la semaine en un appel | 2 appels → 1 |
| Planification préalable (plan complet avant exécution) | supprime les appels exploratoires d'un LLM |
| Ne vérifier que les jours ayant au moins 2 cours | mardi (1 seul cours) n'a pas besoin d'être vérifié |

Avec batch + sum + semaine, le rapport passerait de 11 à environ 4 appels.
"""},
        {"id": "Q25", "exercice": "Exercice 6", "titre": "Validation humaine",
         "contenu": """# Q25 — Quand exiger une validation humaine ?

Une validation humaine (*human-in-the-loop*) est nécessaire avant toute action **irréversible, à fort
impact ou ambiguë** :
- **modifier l'emploi du temps** pour résoudre un conflit (déplacer, annuler, supprimer un cours) ;
- **envoyer** un rapport ou une notification aux enseignants/étudiants, ou le publier ;
- **écrire dans la base** (ajout/suppression de cours, modification des séances) ;
- décision **administrative ou pédagogique** (réaffectation de salles, d'enseignants, impact sur les notes) ;
- **demande ambiguë** (cours introuvable avec plusieurs suggestions, jour non précisé pour une modification) ;
- résultats **incohérents ou partiels** (erreur d'outil, limite d'itérations atteinte) avant de diffuser un rapport ;
- coût élevé (nombreux appels payants, traitement massif).

Les actions de **lecture et de calcul** (recherche, calcul, détection de conflits, génération d'un brouillon
de rapport) peuvent rester automatiques. En pratique : l'agent propose l'action, affiche son impact, et
attend une confirmation explicite avant de l'exécuter.
"""},
        {"id": "Bonus", "exercice": "Compléments", "titre": "Agent Gemini (function calling)",
         "contenu": f"""# Complément — Agent piloté par Gemini

Le même catalogue est fourni à Gemini sous forme de déclarations de fonctions ; le modèle décide
quels outils appeler, l'application les exécute et renvoie les résultats, jusqu'à la réponse finale.

```python
{src(GeminiToolAgent.run)}
```

Comparaison des deux moteurs :
| Critère | Moteur à règles | Moteur Gemini |
|---|---|---|
| Prévisibilité | totale (déterministe) | variable selon le modèle |
| Compréhension des paraphrases | limitée aux mots-clés | très bonne |
| Coût / hors-ligne | gratuit, hors-ligne | appels API, connexion requise |
| Explicabilité | règles lisibles | trace des appels seulement |
| Risque d'erreur | demandes mal classées | appels inutiles, calcul « de tête » (interdit par le prompt) |
"""},
    ]
    return items


try:
    CORRECTION_ITEMS: List[Dict[str, str]] = build_correction_items()
except Exception as _e:  # noqa: BLE001 — ne doit jamais empêcher l'application de démarrer
    CORRECTION_ITEMS = [{"id": "Erreur", "exercice": "Erreur", "titre": "Génération de la correction",
                         "contenu": f"# Erreur\nLa correction n'a pas pu être générée : {_e}"}]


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


# --- Export du script Python exécutable de l'agent ---------------------------
_CLI_MAIN = r"""

# ===========================================================================
# INTERFACE EN LIGNE DE COMMANDE
# ===========================================================================
def main() -> None:
    import argparse
    p = argparse.ArgumentParser(description="TP 8 — Agent multi-outils (Course_Search, Calculator, "
                                            "Schedule_Checker, Report_Generator)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--demo", action="store_true", help="Exécuter les 4 demandes de l'exercice 5 (défaut)")
    g.add_argument("--tests", action="store_true", help="Tests unitaires des outils (exercice 1)")
    g.add_argument("--catalog", action="store_true", help="Afficher le catalogue d'outils (exercice 2)")
    g.add_argument("--ask", help="Poser une demande à l'agent")
    p.add_argument("--gemini", action="store_true", help="Utiliser Gemini (function calling) au lieu des règles")
    p.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    p.add_argument("--max-iterations", type=int, default=15)
    a = p.parse_args()
    if a.tests:
        print(tool_tests_markdown())
        return
    if a.catalog:
        print(json.dumps(CATALOG.describe(), ensure_ascii=False, indent=2))
        return
    if a.gemini:
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            sys.exit("Définissez GEMINI_API_KEY pour utiliser --gemini.")
        svc = GeminiService()
        svc.configure(key, a.model)
        agent = GeminiToolAgent(svc, max_iterations=a.max_iterations)
    else:
        agent = MultiToolAgent(max_iterations=a.max_iterations)
    demandes = [a.ask] if a.ask else [t["request"] for t in EVAL_TESTS]
    try:
        for d in demandes:
            res = agent.run(d)
            print(res.trace_markdown())
            print("\nRÉPONSE :\n" + res.answer + "\n" + "=" * 80)
    except GeminiError as e:
        sys.exit(f"Erreur Gemini : {e}")


if __name__ == "__main__":
    main()
"""

_SEG_START = "# TP 8 — DONNÉES, OUTILS, CATALOGUE, DÉCISION ET AGENT MULTI-OUTILS"
_SEG_END = "# CORRECTION COMPLÈTE DU TP 8"


def build_agent_script() -> str:
    """Génère TP8_agent.py : outils + catalogue + décision + agents, extraits du code de cette application."""
    source = Path(__file__).read_text(encoding="utf-8")
    a = source.rfind("\n", 0, source.index(_SEG_START) - 1)
    a = source.rfind("\n", 0, a)            # inclut la ligne « ==== » au-dessus du titre
    b = source.rfind("\n", 0, source.index(_SEG_END) - 1)
    b = source.rfind("\n", 0, b)
    segment = source[a:b]
    head = (f'#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""TP8_agent.py — Agent intelligent multi-outils (TP 8)\n'
            f"Généré par TP8-correction.py ({STUDENT_NAME}) le {datetime.now():%d/%m/%Y %H:%M}.\n\n"
            "Aucune dépendance pour le moteur à règles. Pour --gemini : pip install google-genai\n"
            "Exemples :\n  python TP8_agent.py --demo\n  python TP8_agent.py --tests\n  python TP8_agent.py --catalog\n"
            "  python TP8_agent.py --ask \"Combien d'heures comporte le cours Deep Learning ?\"\n"
            "  GEMINI_API_KEY=... python TP8_agent.py --gemini --demo\n\"\"\"\n"
            "from __future__ import annotations\n\nimport copy\nimport difflib\nimport json\nimport math\nimport os\n"
            "import re\nimport sys\nimport threading\nimport time\nimport unicodedata\n"
            "from dataclasses import dataclass, field\nfrom datetime import datetime\n"
            "from typing import Any, Callable, Dict, List, Optional, Tuple\n\n"
            f"DEFAULT_MODEL = {DEFAULT_MODEL!r}\nDEFAULT_MODELS = {DEFAULT_MODELS!r}\n")
    return head + segment + _CLI_MAIN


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
        self.src = ctk.CTkSegmentedButton(bar, values=["TP 8 (intégrée)", "Générée par Gemini"],
                                          command=self._src_changed, font=F(12), selected_color=C["accent"],
                                          selected_hover_color=C["accent_h"])
        self.src.set("TP 8 (intégrée)")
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
        return CORRECTION_ITEMS if self.source == "builtin" else self.app.generated_items

    def _src_changed(self, v):
        self.set_source("builtin" if v.startswith("TP 8") else "gen")

    def set_source(self, s):
        if s == "gen" and not self.app.generated_items:
            self.src.set("TP 8 (intégrée)")
            self.app.toast("Aucune correction générée : importez un énoncé puis cliquez sur « Générer ».", "warn")
            s = "builtin"
        self.source = s
        self.src.set("TP 8 (intégrée)" if s == "builtin" else "Générée par Gemini")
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
            path = filedialog.asksaveasfilename(defaultextension=".py", initialfile="TP8_agent.py",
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
    subtitle = "Outils, catalogue, décision et agent multi-outils du TP 8 — moteur à règles (hors-ligne) ou Gemini"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.log_md: List[str] = []
        left = ctk.CTkScrollableFrame(self, width=340, fg_color=C["side"], corner_radius=14,
                                      border_width=1, border_color=C["border"])
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 10))

        def section(t):
            ctk.CTkLabel(left, text=t.upper(), font=F(11, "bold"), text_color=C["accent"], anchor="w").pack(
                fill="x", padx=10, pady=(14, 4))

        def action(t, fn, kind="ghost"):
            b = btn(left, t, fn, kind=kind, anchor="w")
            b.pack(fill="x", padx=8, pady=2)
            return b

        section("Moteur de décision")
        self.engine_sel = ctk.CTkSegmentedButton(left, values=["Règles (hors-ligne)", "Gemini"],
                                                 selected_color=C["accent"], selected_hover_color=C["accent_h"])
        self.engine_sel.set("Règles (hors-ligne)")
        self.engine_sel.pack(fill="x", padx=8, pady=(2, 6))
        r = ctk.CTkFrame(left, fg_color="transparent")
        r.pack(fill="x", padx=8)
        ctk.CTkLabel(r, text="Itérations max (Q19)", font=F(12), text_color=C["muted"]).pack(side="left", padx=2)
        self.max_it = ctk.CTkOptionMenu(r, values=["3", "5", "8", "12", "15", "20"], width=70, fg_color=C["card2"],
                                        button_color=C["border"], font=F(12))
        self.max_it.set("15")
        self.max_it.pack(side="right")
        self.cache_sw = ctk.CTkSwitch(left, text="Cache des résultats (Q24)", progress_color=C["accent"], font=F(12))
        self.cache_sw.pack(anchor="w", padx=10, pady=6)
        self.rule_agent = MultiToolAgent()

        section("Données")
        action("Voir les données actives", self.show_data)
        action("Charger un jeu de données (JSON)", self.load_data)
        action("Rétablir les données du TP", self.reset)

        section("Exercice 1 — Outils")
        action("Q1-5 · Tester les 4 outils", lambda: self.append("---\n# Tests unitaires des outils\n" + tool_tests_markdown()))
        self.tool_sel = ctk.CTkOptionMenu(left, values=CATALOG.names(), command=self._tool_changed,
                                          fg_color=C["card2"], button_color=C["border"], font=F(12))
        self.tool_sel.pack(fill="x", padx=8, pady=(6, 2))
        self.args_entry = ctk.CTkEntry(left, font=(FONT_MONO, 12))
        self.args_entry.pack(fill="x", padx=8, pady=2)
        self._tool_changed(CATALOG.names()[0])
        action("Appeler l'outil avec ces arguments", self.call_tool)

        section("Exercice 2 — Catalogue")
        action("Q6-8 · Afficher le catalogue", self.show_catalog)
        section("Exercice 3 — Décision")
        action("Q9-10 · Analyser les demandes", self.show_analysis)
        section("Exercices 4 et 5 — Agent")
        for t in EVAL_TESTS:
            action(f"{t['id']} · {t['request'][:42]}…", lambda t=t: self.run_request(t["request"]))
        action("Évaluation complète (4 tests)", self.evaluate, kind="primary")
        action("Q19 · Démo limite d'itérations (3)", lambda: self.run_request(EVAL_TESTS[3]["request"], limit=3))
        section("Exercice 6 — Cas particuliers")
        action("Q22 · Cours inexistant", lambda: self.run_request(EXTRA_TESTS[0]))
        action("Q23 · Erreur d'outil (division par zéro)", lambda: self.run_request(EXTRA_TESTS[2]))
        action("Q20 · Demande hors périmètre", lambda: self.run_request(EXTRA_TESTS[3]))
        section("Demande libre")
        self.q_entry = ctk.CTkTextbox(left, height=70, font=F(12), fg_color=C["card2"], border_width=1,
                                      border_color=C["border"])
        self.q_entry.insert("1.0", "Combien d'heures comporte le cours Deep Learning ?")
        self.q_entry.pack(fill="x", padx=8, pady=2)
        btn(left, "Exécuter l'agent", self.ask).pack(fill="x", padx=8, pady=(4, 14))
        # journal
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(bar, text="Journal d'exécution", font=F(13, "bold"), text_color=C["muted"]).pack(side="left")
        btn(bar, "Exporter", self.export_log, kind="ghost", width=90).pack(side="right", padx=3)
        btn(bar, "Copier", lambda: app.copy("\n\n".join(self.log_md)), kind="ghost", width=80).pack(side="right", padx=3)
        btn(bar, "Effacer", self.clear_log, kind="ghost", width=80).pack(side="right", padx=3)
        self.view = MarkdownView(right, font_size=12)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.clear_log()

    # -- utilitaires journal ----------------------------------------------------
    def clear_log(self):
        self.log_md = []
        self.view.clear()
        self.view.render("## Labo Agent — TP 8\nChoisissez une action à gauche.\n\n"
                         "- **Règles (hors-ligne)** : décision déterministe par analyse de la demande, sans clé API.\n"
                         "- **Gemini** : le modèle choisit lui-même les outils du catalogue (appel de fonctions natif) ; "
                         "les outils restent exécutés localement par l'application.\n\n"
                         "Chaque exécution affiche l'analyse, les outils appelés, leurs arguments, les observations "
                         "et la réponse finale.")

    def append(self, md: str):
        self.log_md.append(md)
        self.view.render(md + "\n")
        self.view.see_end()

    def limit(self) -> int:
        return int(self.max_it.get())

    def gemini_mode(self) -> bool:
        return self.engine_sel.get().startswith("Gemini")

    # -- actions --------------------------------------------------------------------
    def _tool_changed(self, name):
        ex = {"Course_Search": {"course_name": "AI Agentic"}, "Calculator": {"operation": "divide", "a": 10, "b": 0},
              "Schedule_Checker": {"day": "lundi"},
              "Report_Generator": {"volumes": [{"course": "AI Agentic", "hours": 18}], "total_hours": 18}}
        self.args_entry.delete(0, "end")
        self.args_entry.insert(0, json.dumps(ex[name], ensure_ascii=False))

    def call_tool(self):
        name = self.tool_sel.get()
        try:
            args = json.loads(self.args_entry.get() or "{}")
            if not isinstance(args, dict):
                raise ValueError("objet JSON attendu")
        except Exception as e:  # noqa: BLE001
            self.app.toast(f"Arguments JSON invalides : {e}", "err")
            return
        r = CATALOG.call(name, args)
        body = r["result"] if r.get("ok") and name == "Report_Generator" else \
            "```json\n" + json.dumps(r, ensure_ascii=False, indent=2, default=str) + "\n```"
        self.append(f"---\n# Appel direct : {name}\n`{json.dumps(args, ensure_ascii=False)}`\n\n"
                    f"**{'Succès' if r.get('ok') else 'Erreur'}** — {summarize_obs(r)}\n\n{body}")

    def show_catalog(self):
        rows = ["| Outil | Description | Paramètres | Retour |", "|---|---|---|---|"]
        for t in CATALOG.describe():
            ps = ", ".join(f"{p}: {s['type']}{'' if s.get('required') else ' (opt.)'}" for p, s in t["parameters"].items())
            rows.append(f"| {t['name']} | {t['description']} | {ps} | {t['returns']['type']} |")
        self.append("---\n# Catalogue d'outils (Q6-Q8)\n" + "\n".join(rows) +
                    "\n\n**Schéma JSON transmis à Gemini (Course_Search) :**\n```json\n" +
                    json.dumps(CATALOG.json_schema("Course_Search"), ensure_ascii=False, indent=2) + "\n```")

    def show_analysis(self):
        rows = ["| Demande | Intention | Cours | Jours | Outils | Classement mots-clés |", "|---|---|---|---|---|---|"]
        for q in [t["request"] for t in EVAL_TESTS] + EXTRA_TESTS:
            a = analyze_request(q)
            kw = ", ".join(f"{n}({s})" for n, s in CATALOG.rank_by_keywords(q)) or "—"
            rows.append(f"| {q} | `{a.intent}` | {', '.join(a.courses + a.unknown_courses) or '—'} | "
                        f"{', '.join(a.days) or '—'} | {' → '.join(a.tools) or '—'} | {kw} |")
        self.append("---\n# Analyse des demandes et choix des outils (Q9-Q10)\n" + "\n".join(rows))

    def show_data(self):
        self.append("---\n# Données actives\n```json\n" + json.dumps({"courses": DATA["courses"],
                                                                     "schedule": DATA["schedule"]},
                                                                    ensure_ascii=False, indent=2) + "\n```")

    def load_data(self):
        p = filedialog.askopenfilename(title="Jeu de données JSON", filetypes=[("JSON", "*.json")])
        if not p:
            return
        try:
            msg = load_dataset(json.loads(Path(p).read_text(encoding="utf-8")))
            self.rule_agent = MultiToolAgent()
            self.app.toast(msg, "ok")
            self.show_data()
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Jeu de données invalide", str(e))

    def reset(self):
        reset_data()
        self.rule_agent = MultiToolAgent()
        self.app.toast("Données du TP rétablies.", "ok")

    def run_request(self, request: str, limit: Optional[int] = None):
        limit = limit or self.limit()
        if self.gemini_mode():
            if not self.app.require_key():
                return
            self.append(f"---\n# Agent Gemini — « {request} »\n*{datetime.now():%H:%M:%S} — modèle "
                        f"{self.app.service.model} — max {limit} itérations*")
            agent = GeminiToolAgent(self.app.service, max_iterations=limit)

            def log(md):
                self.app.post(lambda m=md: self.append(m))

            self.app.run_task(lambda: agent.run(request, log=log), self._show_result,
                              "Gemini raisonne et appelle les outils…",
                              on_error=lambda e: self.append(f"**Erreur :** {e}"))
        else:
            self.rule_agent.use_cache = bool(self.cache_sw.get())
            if not self.rule_agent.use_cache:
                self.rule_agent.cache.clear()
            self.append(f"---\n# Agent à règles — « {request} »")
            self._show_result(self.rule_agent.run(request, max_iterations=limit))

    def _show_result(self, res: AgentResult):
        self.append(res.trace_markdown())
        self.append("### Réponse finale\n" + res.answer)

    def evaluate(self):
        if self.gemini_mode():
            if not self.app.require_key():
                return
            agent = GeminiToolAgent(self.app.service, max_iterations=self.limit())
            self.append("---\n# Évaluation Exercice 5 — moteur Gemini")

            def work():
                rows = []
                for t in EVAL_TESTS:
                    res = agent.run(t["request"])
                    rows.append(evaluate_result(t, res))
                    self.app.post(lambda r=res: (self.append(f"### {r.request}"), self._show_result(r)))
                return rows

            self.app.run_task(work, lambda rows: self.append(evaluation_markdown(rows)),
                              "Évaluation avec Gemini (4 demandes)…", on_error=lambda e: self.append(f"**Erreur :** {e}"))
        else:
            agent = MultiToolAgent(max_iterations=self.limit(), use_cache=False)
            rows = []
            self.append("---\n# Évaluation Exercice 5 — moteur à règles")
            for t in EVAL_TESTS:
                res = agent.run(t["request"])
                rows.append(evaluate_result(t, res))
            self.append(evaluation_markdown(rows))

    def ask(self):
        q = self.q_entry.get("1.0", "end").strip()
        if not q:
            self.app.toast("Saisissez une demande.", "warn")
            return
        self.run_request(q)

    def export_log(self):
        if not self.log_md:
            self.app.toast("Le journal est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="TP8-journal-agent.md",
                                         filetypes=[("Markdown", "*.md"), ("PDF", "*.pdf"), ("Texte", "*.txt")])
        if not p:
            return
        md = f"# Journal du Labo Agent — TP 8\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + \
             "\n\n".join(self.log_md)
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Journal du Labo Agent — TP 8"),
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
        "Donne-moi un plan de rapport pour le TP 8",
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
    subtitle = "Importez PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG — utilisables par le chatbot Gemini"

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
            b = ctk.CTkFrame(acts, fg_color="transparent")
            b.grid(row=1, column=0, columnspan=2, pady=(4, 0))
            btn(b, "Voir", lambda dd=d: self.show(dd), kind="ghost", width=56, height=28).pack(side="left", padx=2)
            if d.needs_vision:
                btn(b, "OCR Gemini", lambda dd=d: self.ocr(dd), kind="success", width=96, height=28).pack(side="left", padx=2)
            btn(b, "Supprimer", lambda dd=d: self.delete(dd), kind="danger", width=84, height=28).pack(side="left", padx=2)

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
# AUTO-TEST HORS-LIGNE (python TP8-correction.py --selftest)
# ===========================================================================
def selftest() -> int:
    import py_compile
    import subprocess
    import tempfile
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'OK' if cond else 'ÉCHEC'}] {name}" + (f" — {detail}" if detail else ""))

    check("25 questions corrigées", len([i for i in CORRECTION_ITEMS if re.match(r"Q\d+$", i["id"])]) == 25)
    rows = run_tool_tests()
    check("Tests unitaires des outils", all(r["ok"] for r in rows), f"{sum(r['ok'] for r in rows)}/{len(rows)}")
    _, ev = run_offline_evaluation()
    check("Évaluation exercice 5 (règles)", all(r["ok"] for r in ev), f"{sum(r['ok'] for r in ev)}/{len(ev)}")
    r = MultiToolAgent().run(EVAL_TESTS[3]["request"], max_iterations=3)
    check("Limite d'itérations respectée", r.stopped == "max_iterations" and len(r.steps) == 3)
    r = MultiToolAgent().run(EXTRA_TESTS[0])
    check("Cours inexistant signalé", "n'existe pas" in r.answer and "Calculator" not in r.tools_used)
    check("Masquage de clé", "AIzaSy" + "A" * 30 not in redact_secrets("clé AIzaSy" + "A" * 30))
    with tempfile.TemporaryDirectory() as td:
        md = correction_markdown()
        for ext, fn in ((".md", export_markdown), (".txt", export_text)):
            p = os.path.join(td, "c" + ext)
            fn(md, p)
            check(f"Export {ext}", Path(p).stat().st_size > 10000)
        p = os.path.join(td, "c.pdf")
        try:
            export_pdf(md, p, "Correction TP 8")
            check("Export PDF", Path(p).read_bytes()[:4] == b"%PDF")
        except ValueError as e:
            check("Export PDF", False, str(e))
        p = os.path.join(td, "TP8_agent.py")
        export_agent_script(p)
        try:
            py_compile.compile(p, doraise=True)
            out = subprocess.run([sys.executable, p, "--demo"], capture_output=True, text=True, timeout=60)
            check("Script TP8_agent.py exécutable", out.returncode == 0 and "49" in out.stdout,
                  out.stderr.strip()[-200:])
        except Exception as e:  # noqa: BLE001
            check("Script TP8_agent.py exécutable", False, str(e))
        fp = os.path.join(td, "x.exe")
        Path(fp).write_bytes(b"MZ")
        try:
            load_document(fp)
            check("Refus format non pris en charge", False)
        except ValueError as e:
            check("Refus format non pris en charge", "non pris en charge" in str(e))
    svc = GeminiService()
    try:
        svc.generate("test")
        check("Erreur explicite sans clé", False)
    except GeminiError as e:
        check("Erreur explicite sans clé", "clé" in str(e).lower())
    print("\nRésultat :", "TOUT EST OK" if ok else "DES VÉRIFICATIONS ONT ÉCHOUÉ")
    return 0 if ok else 1


def demo() -> None:
    agent = MultiToolAgent()
    for t in EVAL_TESTS:
        res = agent.run(t["request"])
        print(res.trace_markdown())
        print("\nRÉPONSE :\n" + res.answer + "\n" + "=" * 80)


def main() -> None:
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--demo" in sys.argv:
        demo()
        return
    if not GUI_AVAILABLE:
        print("Impossible de lancer l'interface graphique :", GUI_IMPORT_ERROR)
        print("Installez les dépendances : pip install customtkinter google-genai pypdf python-docx openpyxl "
              "reportlab pillow")
        print("Sous Linux, installez aussi Tkinter : sudo apt install python3-tk")
        print("Mode console disponible : python TP8-correction.py --demo")
        sys.exit(1)
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
