# -*- coding: utf-8 -*-
"""TP 9 — Reporter Agent (Report_Generator du TP 8).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.validation_agent.agent import *  # noqa: F401,F403 — couche précédente

class ReporterAgent(BaseAgent):
    name = "Reporter Agent"
    role = "Rédaction du bilan (Report_Generator du TP 8)"
    capabilities = {"reporting"}
    bid = {"cost": 1, "delay_min": 1, "competence": "rédaction de rapports", "competence_score": 1}
    spec = {"inputs": "résultats validés de l'état partagé (volumes, conflits, OCR, divergences, erreurs, approbations)",
            "outputs": "rapport Markdown structuré (F.1)",
            "tools": "Report_Generator du TP 8",
            "limits": "n'ajoute aucune donnée absente de l'état partagé ; n'envoie pas le rapport (approbation requise)",
            "done": "rapport contenant les 6 rubriques de F.1"}

    def perform(self, task, params, msg):
        if task != "report":
            return super().perform(task, params, msg)
        st, sysm = self.system.state, self.system
        vol = st.read("planning.volumes", self.name, {}) or {}
        conflicts = st.read("planning.conflicts", self.name, {}) or {}
        ocr = st.read("ocr.result", self.name, None)
        val = st.read("validation.result", self.name, None)
        docs = st.read("docs.passages", self.name, {}) or {}
        sensor = st.read("sensor.findings", self.name, None)
        vols = [{"course": c, "hours": h, "sessions": vol.get("courses", {}).get(c, {}).get("sessions", "—"),
                 "hours_per_session": vol.get("courses", {}).get(c, {}).get("hours_per_session", "—")}
                for c, h in (vol.get("hours") or {}).items()]
        confs = [c for r in conflicts.values() for c in (r.get("conflicts", []) if isinstance(r, dict) else [])]
        cat = _CountingCatalog(TOOL_CATALOG, sysm, self.name)
        base = cat.call("Report_Generator", {"volumes": vols or [{"course": "(aucun calcul)", "hours": 0}],
                                             "total_hours": vol.get("total"), "conflicts": confs,
                                             "title": "Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning"})
        body = base["result"] if base.get("ok") else f"(Report_Generator en erreur : {base.get('error')})"
        body = body.replace("## 1. Volume horaire par cours", "## 2. Volumes horaires (Planning & Course Agent, outils TP 8)")
        body = body.replace("## 2. Conflits d'emploi du temps", "## 3. Conflits du planning structuré (Schedule_Checker)")
        body = body.replace("## 3. Synthèse", "## Synthèse des calculs")
        lines = body.split("\n")
        head = lines[:2]
        rest = lines[2:]
        req = st.read("session.request", self.name, "")
        tasks = st.read("tasks.status", self.name, {}) or {}
        agents = sorted({t["agent"] for t in tasks.values() if t["status"] == "terminée"})
        intro = ["", "## 1. Demande et agents mobilisés", f"> {req}", "",
                 f"- Session : `{sysm.session_id}` — orchestration : {sysm.orchestrator_name}",
                 f"- Agents ayant terminé une tâche : {', '.join(agents) or 'aucun'}"]
        dsched = st.read("docs.schedule", self.name, []) or []
        srcs = {p['doc'] for v in docs.values() for p in v} | {e["provenance"].split(" — ")[0].replace("document ", "")
                                                                for e in dsched}
        if srcs:
            intro.append("- Sources documentaires : " + ", ".join(sorted(srcs)))
        out = head + intro + rest
        out += ["", "## 4. Horaires extraits du planning scanné (OCR)"]
        if ocr:
            out.append(f"- Source : **{ocr.get('document_label')}** — statut : {ocr.get('source_status')} — "
                       f"moteur : {ocr.get('engine')}")
            out += ["", "| Cours | Jour | Début | Fin | Champs incertains |", "|---|---|---|---|---|"]
            for e in ocr.get("entries", []):
                out.append(f"| {e['course']} | {DAY_FR.get(e.get('day'), e.get('day') or 'inconnu')} | "
                           f"{fmt_h(e['start']) if e.get('start') is not None else 'inconnu'} | "
                           f"{fmt_h(e['end']) if e.get('end') is not None else 'inconnu'} | "
                           f"{', '.join(e.get('uncertain') or []) or '—'} |")
        else:
            out.append("- Aucun résultat OCR (image absente ou tâche non terminée).")
        out += ["", "## 5. Divergences entre sources (provenance et statut)"]
        if val:
            out.append(f"Stratégie : {val['strategy']}.")
            out += ["", "| Cours | Jour | Base TP 8 | Documents | OCR (provisoire) | Statut | Décision |",
                    "|---|---|---|---|---|---|---|"]
            for r in val["rows"]:
                out.append(f"| {r['course']} | {DAY_FR.get(r['day'], r['day'] or '?')} | {r['structured']} | "
                           f"{r['documents']} | {r['ocr']} | {r['status']} | {r['decision']} |")
            if not val["divergences"] and not val["uncertain"]:
                out.append("\nAucune divergence détectée entre les sources disponibles.")
        else:
            out.append("- Validation non effectuée.")
        if sensor:
            out += ["", "## 6. Capteurs de salle (sous-agent Classroom Sensor du Multimodal / OCR Agent)"] + [f"- {f}" for f in sensor.get("findings", [])]
            if sensor.get("alert"):
                out.append(f"- **Alerte contextualisée** : {sensor['alert']}")
        out += ["", "## 7. Erreurs, tâches non terminées et actions à approuver"]
        errs = [f"{tid} ({t['agent']}) : {t['status']}{' — ' + t['error'] if t.get('error') else ''}"
                for tid, t in tasks.items() if t["status"] != "terminée" and t["agent"] != self.name]
        out += [f"- {e}" for e in errs] or ["- Toutes les tâches sont terminées."]
        for ap in sysm.approvals.values():
            out.append(f"- **Approbation {ap.status}** `{ap.approval_id}` : {ap.description}")
        if val and val.get("decisions"):
            out += [f"- {d}" for d in val["decisions"]]
        out.append("- Le planning officiel n'a pas été modifié ; aucune notification n'a été envoyée.")
        return {"result": "\n".join(out), "evidence": ["état partagé", "Report_Generator (TP 8)"]}


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
