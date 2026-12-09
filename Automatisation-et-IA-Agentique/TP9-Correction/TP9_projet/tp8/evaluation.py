# -*- coding: utf-8 -*-
"""TP 8 — tests des outils et évaluation de l'agent.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.agent import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
