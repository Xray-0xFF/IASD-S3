# -*- coding: utf-8 -*-
"""Correction d'un autre énoncé avec Gemini.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from services.chat import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
