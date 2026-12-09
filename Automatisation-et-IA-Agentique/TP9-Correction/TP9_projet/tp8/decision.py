# -*- coding: utf-8 -*-
"""TP 8 — analyse de la demande et choix des outils.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.catalog import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
