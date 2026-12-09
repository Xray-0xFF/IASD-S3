# -*- coding: utf-8 -*-
"""TP 8 — les quatre outils (Course_Search, Calculator, Schedule_Checker, Report_Generator).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.data import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
