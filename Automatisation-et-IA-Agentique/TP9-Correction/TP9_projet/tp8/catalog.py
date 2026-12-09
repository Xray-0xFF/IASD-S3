# -*- coding: utf-8 -*-
"""TP 8 — catalogue d'outils consultable par les agents.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.tools import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
