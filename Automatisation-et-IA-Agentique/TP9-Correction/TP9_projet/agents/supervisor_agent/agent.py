# -*- coding: utf-8 -*-
"""TP 9 — Supervisor Agent : décomposition, Contract Net, reprise, handoff.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.interop.mcp_tools import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# SUPERVISEUR, DÉCOMPOSITION, CONTRACT NET, ORCHESTRATION (LangGraph)
# ===========================================================================
@dataclass
class Task:
    task_id: str
    name: str
    agent: str
    task: str
    params: Dict[str, Any]
    deps: List[str] = field(default_factory=list)
    mode: str = "parallèle"
    mechanism: str = "agent-as-a-tool"
    required: List[str] = field(default_factory=list)
    status: str = "à faire"
    attempts: int = 0
    error: Optional[str] = None
    result: Any = None
    evidence: List[str] = field(default_factory=list)


SENSITIVE_WORDS = ("remplace", "modifie", "mets a jour", "mettre a jour", "supprime", "envoie", "notifie", "publie",
                   "ecrase", "annule le cours", "deplace")


def is_sensitive(text: str) -> bool:
    """Action sensible demandée ? (les tournures négatives « ne modifiez pas » sont ignorées)."""
    t = " " + normalize_text(text) + " "
    t = re.sub(r"\bn(?:e)?\s+(?:\w+\s+){0,2}?pas\b", " ", t)
    t = re.sub(r"\bsans\s+\w+", " ", t)
    return any(w in t for w in SENSITIVE_WORDS)


class SupervisorAgent(BaseAgent):
    name = "Supervisor Agent"
    role = "Décomposition, attribution, suivi et consolidation"
    capabilities = {"planning", "coordination"}
    spec = {"inputs": "demande du responsable, image éventuelle, état partagé",
            "outputs": "plan de sous-tâches, attributions (handoff / agent-as-a-tool / Contract Net), état des tâches, "
                       "réponse consolidée, demandes d'approbation",
            "tools": "bus de messages, état partagé, Contract Net, LangGraph ; aucun outil métier direct",
            "limits": "n'exécute pas les tâches métier ; 2 tentatives max par tâche puis réattribution ou escalade ; "
                      "aucune action sensible sans approbation",
            "done": "toutes les tâches terminées, réattribuées ou escaladées, et réponse finale consolidée"}
    MAX_ATTEMPTS = 2

    # -- B.1 décomposition (Manager–Workers) --------------------------------------
    def decompose(self, request: str) -> List[Task]:
        t = " " + normalize_text(request) + " "
        has = lambda *w: any(x in t for x in w)  # noqa: E731
        bilan = has("bilan", "rapport", "synthese")
        courses = [c for c in DATA["courses"] if normalize_text(c) in t] or list(DATA["courses"])
        tasks: List[Task] = []
        n = 0

        def add(**kw):
            nonlocal n
            n += 1
            tasks.append(Task(task_id=f"T{n:02d}", **kw))

        image = self.system.ocr_input is not None
        wants_ocr = has("scanne", "image", "annexe", "ocr", "provisoire", "photo") or (bilan and image)
        sensitive = is_sensitive(request)
        if bilan or has("document", "support", "information", "infos", "source", "renseigne", "fiche", "presente"):
            if has("information", "infos", "fiche", "presente", "renseigne") and not bilan and not has("volume", "conflit"):
                add(name="Recherche dans les supports du module", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
                add(name="Fiches des cours (base TP 8)", agent="Planning & Course Agent", task="course_info",
                    params={"courses": courses})
            elif bilan or has("document", "support"):
                add(name="Recherche dans les supports du module", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
        if bilan or has("volume", "heure", "horaire total", "total"):
            if not has("conflit") or bilan or has("volume"):
                add(name="Calcul des volumes horaires", agent="Planning & Course Agent", task="volumes", params={})
        if bilan or has("conflit", "chevauch"):
            days = [d for w, d in DAY_ALIASES.items() if len(w) > 3 and f" {w} " in t]
            add(name="Contrôle du planning structuré", agent="Planning & Course Agent", task="conflicts",
                params={"days": sorted(set(days), key=WEEK.index) or ["Monday", "Tuesday"]})
        if wants_ocr or (sensitive and image):
            add(name="Extraction du planning scanné", agent="(Contract Net)", task="extract_schedule_from_image",
                params={}, mechanism="handoff", required=["ocr_or_vision", "structured_schedule"])
        if has("capteur", "salle", "co2", "iot"):
            add(name="Analyse des capteurs de salle (sous-agent Classroom Sensor)", agent="Multimodal / OCR Agent",
                task="analyse_sensors",
                params={}, deps=[x.task_id for x in tasks if x.task == "extract_schedule_from_image"],
                mode="après OCR")
        if not tasks:   # question libre : recherche documentaire (T6)
            add(name="Recherche documentaire", agent="Document Agent", task="search",
                params={"query": request, "use_llm": bool(self.system.use_llm_docs)})
        collect = [x.task_id for x in tasks]
        compare = has("compar", "contradiction", "combin", "fusion", "diverg", "confront")
        has_ocr = any(x.task == "extract_schedule_from_image" for x in tasks)
        if bilan or (has_ocr and (sensitive or compare)):
            if not any(x.task == "course_docs" for x in tasks):
                add(name="Horaires documentés (source 2)", agent="Document Agent", task="course_docs",
                    params={"courses": courses})
                collect.append(tasks[-1].task_id)
            add(name="Comparaison et arbitrage", agent="Validation Agent", task="validate", params={},
                deps=collect, mode="après collecte")
        if bilan:
            add(name="Rapport final", agent="Reporter Agent", task="report", params={},
                deps=[x.task_id for x in tasks], mode="finale")
        return tasks

    # -- B.3 Contract Net -----------------------------------------------------------
    def contract_net(self, task: Task, ctx: str) -> Optional[str]:
        sysm = self.system
        cfp_content = {"task_id": task.task_id, "task": task.task, "required_capabilities": task.required,
                       "description": "extraire les horaires du planning scanné (OCR/vision + horaires structurés)"}
        proposals = []
        for cand in ("Document Agent", "Multimodal / OCR Agent", "Planning & Course Agent"):
            rep = sysm.bus.send(Message(self.name, cand, "CFP", ctx, cfp_content))
            proposals.append((cand, rep))
        eligible, rejected = [], []
        for cand, rep in proposals:
            if rep.performative != "PROPOSE":
                rejected.append({"agent": cand, "motif": f"pas de proposition ({rep.error or rep.performative})"})
                continue
            missing = [c for c in task.required if c not in rep.content.get("capabilities", [])]
            if missing:
                rejected.append({"agent": cand, "cost": rep.content.get("cost"), "motif":
                                 "compétence obligatoire manquante : " + ", ".join(missing)})
            else:
                eligible.append((cand, rep))
        eligible.sort(key=lambda x: (x[1].content.get("cost", 99), x[1].content.get("delay_min", 99),
                                     -x[1].content.get("competence_score", 0)))
        winner = eligible[0][0] if eligible else None
        for cand, rep in eligible[1:]:
            rejected.append({"agent": cand, "cost": rep.content.get("cost"), "motif": "éligible mais offre moins bonne"})
        for cand, rep in proposals:
            if rep.performative == "PROPOSE":
                perf = "ACCEPT-PROPOSAL" if cand == winner else "REJECT-PROPOSAL"
                motif = next((r["motif"] for r in rejected if r["agent"] == cand), "meilleure offre éligible")
                sysm.bus.record(Message(self.name, cand, perf, ctx, {"task_id": task.task_id, "motif": motif},
                                        correlation_id=rep.message_id))
        record = {"task": cfp_content["description"], "required": task.required,
                  "proposals": [{"agent": c, "performative": r.performative, **{k: r.content.get(k) for k in
                                 ("cost", "delay_min", "competence", "capabilities")}} for c, r in proposals],
                  "selected": winner, "rejected": rejected,
                  "rule": "1) compétences obligatoires ; 2) coût le plus faible ; 3) délai ; 4) niveau de compétence",
                  "reason": (f"{winner} est le seul candidat disposant à la fois de l'OCR/vision et de la structuration "
                             "des horaires ; le coût n'intervient qu'entre candidats éligibles.") if winner else
                            "Aucun candidat éligible : la tâche est escaladée (pas d'attribution par défaut au moins cher)."}
        sysm.state.write("contract_net." + task.task_id, record, self.name, "Contract Net", "décidé")
        return winner

    # -- exécution d'une tâche avec reprise contrôlée (T7) ---------------------------
    def dispatch(self, task: Task, ctx: str) -> Task:
        sysm = self.system
        if task.agent == "(Contract Net)":
            winner = self.contract_net(task, ctx)
            if winner is None:
                task.status, task.error = "escaladée", "aucun agent compétent disponible pour l'OCR"
                sysm.escalate(task, "Aucun agent disposant de l'OCR et de la structuration n'est disponible.")
                self.update_status(task)
                return task
            task.agent = winner
        tried = []
        while True:
            agent_name = task.agent
            while task.attempts < self.MAX_ATTEMPTS:
                task.attempts += 1
                task.status = "en cours"
                self.update_status(task)
                content = {"task_id": task.task_id, "task": task.task, "params": task.params,
                           "expected_output": "JSON (result + evidence)", "context": sysm.state.read(
                               "session.request", self.name, "")}
                if task.mechanism == "handoff":
                    sysm.handoff_log.append(f"{_now()} — contrôle transféré : {self.name} → {agent_name} ({task.task_id})")
                    sysm.active_agent = agent_name
                    rep = sysm.bus.send(Message(self.name, agent_name, "HANDOFF", ctx, content))
                    sysm.active_agent = self.name
                    sysm.handoff_log.append(f"{_now()} — contrôle rendu : {agent_name} → {self.name} "
                                            f"({task.task_id}, {rep.performative})")
                elif sysm.use_a2a and agent_name == "Document Agent" and sysm.a2a_server is not None:
                    rep = sysm.a2a_send(content, ctx)
                else:
                    rep = sysm.bus.send(Message(self.name, agent_name, "REQUEST", ctx, content))
                if rep.performative in ("INFORM", "HANDOFF-RETURN"):
                    task.status, task.result = "terminée", rep.content.get("result")
                    task.evidence, task.error = rep.content.get("evidence", []), None
                    self.update_status(task)
                    sysm.store_result(task)
                    return task
                task.error = rep.error or rep.performative
                if rep.performative == "REFUSE":
                    break          # un refus n'est pas transitoire : pas de nouvelle tentative
            tried.append(agent_name)
            alt = [a.name for a in sysm.agents.values() if a.name not in tried and a.name != self.name
                   and a.available and task.task in getattr(a, "tasks", ()) ]
            if alt:
                sysm.events.append(f"{task.task_id} réattribuée de {agent_name} à {alt[0]} ({task.error})")
                task.agent, task.attempts = alt[0], 0
                continue
            task.status = "escaladée"
            self.update_status(task)
            sysm.escalate(task, f"Échec après {len(tried)} agent(s) et {self.MAX_ATTEMPTS} tentative(s) max : {task.error}")
            return task

    def update_status(self, task: Task) -> None:
        st = self.system.state
        with self.system.status_lock:
            cur = dict(st.read("tasks.status", self.name, {}) or {})
            cur[task.task_id] = {"name": task.name, "agent": task.agent, "status": task.status,
                                 "attempts": task.attempts, "mechanism": task.mechanism, "error": task.error}
            st.write("tasks.status", cur, self.name, "Supervisor", "suivi")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
