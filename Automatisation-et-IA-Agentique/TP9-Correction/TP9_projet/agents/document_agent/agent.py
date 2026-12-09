# -*- coding: utf-8 -*-
"""TP 9 — Document Agent (base documentaire du TP 7).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.base import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
