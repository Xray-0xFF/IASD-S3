# -*- coding: utf-8 -*-
"""Chatbot Gemini généraliste.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from services.documents import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
