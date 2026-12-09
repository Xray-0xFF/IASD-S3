# -*- coding: utf-8 -*-
"""TP 9 — Validation Agent (fusion tardive, escalade).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.multimodal_ocr_agent.agent import *  # noqa: F401,F403 — couche précédente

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


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
