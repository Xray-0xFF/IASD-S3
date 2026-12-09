# -*- coding: utf-8 -*-
"""TP 8 — données (cours, emploi du temps) et fonctions utilitaires.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from config import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# TP 8 (réutilisé) — DONNÉES, OUTILS, CATALOGUE, DÉCISION ET AGENT MULTI-OUTILS
# (code Python pur : fonctionne sans Gemini ni interface graphique)
# ===========================================================================

TP8_AGENT_NAME = "Assistant pédagogique multi-outils"
TP8_AGENT_MISSION = ("Aider un responsable de formation à analyser les cours du Master : rechercher les cours, calculer "
                 "les volumes horaires, détecter les conflits d'emploi du temps et produire un rapport, en choisissant "
                 "et en enchaînant automatiquement les outils adaptés.")

# --- Données fournies par l'énoncé -----------------------------------------
def _load_json(name: str) -> Any:
    """Lit un fichier de données du dossier data/ (données fournies par l'énoncé du TP 8)."""
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


COURSES: Dict[str, Dict[str, Any]] = _load_json("courses.json")
SCHEDULE: List[Dict[str, Any]] = _load_json("schedule.json")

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
