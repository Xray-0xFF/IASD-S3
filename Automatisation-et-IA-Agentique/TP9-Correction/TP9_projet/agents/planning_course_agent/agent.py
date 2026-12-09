# -*- coding: utf-8 -*-
"""TP 9 — Planning & Course Agent (outils du TP 8).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.document_agent.agent import *  # noqa: F401,F403 — couche précédente

class _CountingCatalog(ToolCatalog):
    def __init__(self, tools, system, agent_name):
        super().__init__(tools)
        self.system, self.agent_name = system, agent_name

    def call(self, name, args):
        r = super().call(name, args)
        with self.system.lock:
            self.system.tool_calls.append({"agent": self.agent_name, "tool": name, "args": args, "ok": r.get("ok")})
        return r


class PlanningCourseAgent(BaseAgent):
    name = "Planning & Course Agent"
    role = "Volumes horaires et contrôle des horaires (outils du TP 8)"
    capabilities = {"course_search", "calculation", "schedule_check"}
    bid = {"cost": 2, "delay_min": 1, "competence": "Calcul et contrôle des horaires ; pas d'OCR", "competence_score": 0}
    spec = {"inputs": "noms des cours, jours à contrôler, éventuellement un planning à vérifier",
            "outputs": "fiches des cours, volume par cours, total, conflits par jour (trace des appels d'outils)",
            "tools": "Course_Search, Calculator, Schedule_Checker via l'agent multi-outils du TP 8 (ou via MCP)",
            "limits": "lecture seule des données ; ne modifie jamais le planning ; pas d'OCR ; max 15 itérations",
            "done": "tous les volumes et le total calculés par Calculator, chaque jour demandé vérifié"}

    def agent(self) -> MultiToolAgent:
        return MultiToolAgent(_CountingCatalog(TOOL_CATALOG, self.system, self.name), max_iterations=15, use_cache=False)

    def perform(self, task, params, msg):
        if task == "course_info":
            courses = params.get("courses", [])
            if self.system.use_mcp:
                from mas.interop.mcp_tools import mcp_call_tools  # import tardif (couche supérieure)
                res = mcp_call_tools([("Course_Search", {"course_name": c}) for c in courses])
                with self.system.lock:
                    for c in courses:
                        self.system.tool_calls.append({"agent": self.name, "tool": "Course_Search (MCP)",
                                                       "args": {"course_name": c}, "ok": bool(res.get(c, {}).get("ok"))})
                return {"result": {"courses": res, "via": "MCP"}, "evidence": ["Course_Search via serveur MCP (TP 8)"]}
            cat = _CountingCatalog(TOOL_CATALOG, self.system, self.name)
            out = {c: cat.call("Course_Search", {"course_name": c}) for c in courses}
            return {"result": {"courses": out}, "evidence": ["Course_Search (base structurée du TP 8)"]}
        if task == "volumes":
            res = self.agent().run("Quel est le volume horaire total des trois cours ?")
            mem = res.memory
            return {"result": {"hours": mem["hours"], "total": mem["sum"], "courses": mem["courses"],
                               "missing": list(mem["missing"]), "trace": res.trace_markdown(),
                               "answer": res.answer, "tools": res.tools_used},
                    "evidence": ["base structurée du TP 8 (courses)", f"{len(res.tools_used)} appels d'outils"]}
        if task == "conflicts":
            days = params.get("days") or ["Monday", "Tuesday"]
            q = "Existe-t-il des conflits " + " et ".join(f"le {DAY_FR[d]}" for d in days) + " ?"
            res = self.agent().run(q)
            return {"result": {"by_day": res.memory["schedule"], "answer": res.answer, "trace": res.trace_markdown(),
                               "tools": res.tools_used},
                    "evidence": ["base structurée du TP 8 (schedule)"]}
        if task == "check_schedule":
            sched = params.get("schedule", [])
            cat = _CountingCatalog(TOOL_CATALOG, self.system, self.name)
            out = {}
            for d in sorted({s["day"] for s in sched if s.get("day")}, key=WEEK.index):
                usable = [s for s in sched if s.get("day") == d and s.get("start") is not None and s.get("end") is not None]
                out[d] = schedule_checker(d, usable)["result"]
                with self.system.lock:
                    self.system.tool_calls.append({"agent": self.name, "tool": "Schedule_Checker", "args": {"day": d},
                                                   "ok": True})
            return {"result": {"by_day": out}, "evidence": [params.get("provenance", "planning fourni")]}
        if task == "extract_schedule_from_image":
            raise AgentRefusal("Pas de capacité OCR / vision.")
        return super().perform(task, params, msg)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
