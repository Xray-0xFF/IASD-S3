# -*- coding: utf-8 -*-
"""TP 9 — système multi-agents et orchestration LangGraph.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.supervisor_agent.agent import *  # noqa: F401,F403 — couche précédente

import operator as _operator
from typing import Annotated, TypedDict


def _lg_merge(a: dict, b: dict) -> dict:
    return {**(a or {}), **(b or {})}


class _GraphState(TypedDict):
    """État LangGraph : statuts des tâches (fusion de dictionnaires) et journal (concaténation)."""
    done: Annotated[dict, _lg_merge]
    log: Annotated[list, _operator.add]


class MultiAgentSystem:
    """Assemble le superviseur, les agents, le bus, l'état partagé et l'orchestrateur."""

    def __init__(self, service: Optional["GeminiService"] = None, extra_docs: Optional[Callable[[], List[Dict]]] = None,
                 persist: bool = True, use_langgraph: bool = True):
        self.service = service
        self.extra_docs = extra_docs or (lambda: [])
        self.bus = MessageBus()
        self.state = SharedState()
        self.persistent = PersistentMemory()
        self.persist = persist
        self.lock = threading.Lock()
        self.status_lock = threading.Lock()
        self.tool_calls: List[Dict[str, Any]] = []
        self.events: List[str] = []
        self.handoff_log: List[str] = []
        self.security_log: List[str] = []
        self.escalations: List[Dict[str, Any]] = []
        self.approvals: Dict[str, Approval] = {}
        self.ocr_input: Optional[Dict[str, Any]] = None
        self.ocr_engine = "auto"
        self.use_llm_docs = False
        self.use_a2a = False
        self.use_mcp = False
        self.a2a_server: Optional[A2AServer] = None
        self.use_langgraph = use_langgraph
        self.active_agent = "Supervisor Agent"
        self.session_id = "sess-" + uuid.uuid4().hex[:8]
        self.official = OfficialPlanning(self)
        self.notifier = NotificationGateway(self)
        self.supervisor = SupervisorAgent(self)
        self.agents: Dict[str, BaseAgent] = {}
        # Équipe définie par l'énoncé (A.1) : 1 superviseur + 5 agents spécialisés
        for cls in (DocumentAgent, PlanningCourseAgent, MultimodalOCRAgent, ValidationAgent, ReporterAgent):
            a = cls(self)
            self.agents[a.name] = a
            self.bus.register(a)
        self.agents[self.supervisor.name] = self.supervisor
        self.bus.register(self.supervisor)
        # tâches que chaque agent sait exécuter (pour la réattribution)
        self.agents["Document Agent"].tasks = ("course_docs", "search")
        self.agents["Planning & Course Agent"].tasks = ("course_info", "volumes", "conflicts", "check_schedule")
        self.agents["Multimodal / OCR Agent"].tasks = ("extract_schedule_from_image", "analyse_sensors")
        self.agents["Validation Agent"].tasks = ("validate",)
        self.agents["Reporter Agent"].tasks = ("report",)

    @property
    def orchestrator_name(self) -> str:
        return "LangGraph (StateGraph, branches parallèles)" if self._langgraph_ok() else \
            "orchestrateur intégré (ThreadPoolExecutor) — LangGraph non installé"

    def _langgraph_ok(self) -> bool:
        if not self.use_langgraph:
            return False
        try:
            import langgraph.graph  # noqa: F401
            return True
        except Exception:
            return False

    # -- entrées ----------------------------------------------------------------------
    def set_image(self, data: Optional[bytes], name: str, mime: str = "image/png", label: Optional[str] = None,
                  reference_text: Optional[str] = None, manual_text: Optional[str] = None) -> None:
        self.ocr_input = {"data": data, "name": name, "mime": mime,
                          "label": label or "planning scanné transmis (source non validée)",
                          "reference_text": reference_text, "manual_text": manual_text}

    def use_default_image(self) -> str:
        """Annexe A réelle si présente dans data/annexe_A/, sinon image de démonstration."""
        p = annex_image_path()
        if p is None:
            self.use_demo_image()
            return "démonstration"
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}[p.suffix.lower()]
        self.set_image(p.read_bytes(), p.name, mime, "Planning provisoire — annexe A (source non validée)")
        return p.name

    def use_demo_image(self) -> None:
        self.set_image(make_demo_planning_image(), "planning_provisoire_DEMO.png", "image/png", DEMO_PLANNING_LABEL,
                       reference_text=DEMO_PLANNING_REFERENCE)

    def start_a2a(self) -> str:
        if self.a2a_server is None:
            self.a2a_server = A2AServer(self.agents["Document Agent"])
        self.use_a2a = True
        return f"http://127.0.0.1:{self.a2a_server.port}/"

    def stop_a2a(self) -> None:
        if self.a2a_server:
            self.a2a_server.close()
            self.a2a_server = None
        self.use_a2a = False

    def a2a_send(self, content: Dict[str, Any], ctx: str) -> Message:
        url = f"http://127.0.0.1:{self.a2a_server.port}/"
        out = Message("Supervisor Agent", "Document Agent", "REQUEST", ctx, content, protocol="A2A")
        self.bus.record(out)
        try:
            card = a2a_request(url, "/.well-known/agent-card.json")
            self.events.append(f"A2A : Agent Card lue ({card['name']}, compétences : "
                               f"{', '.join(s['id'] for s in card['skills'])})")
            resp = a2a_request(url, payload={"jsonrpc": "2.0", "id": out.message_id, "method": "message/send",
                                             "params": {"message": {"role": "user", "messageId": out.message_id,
                                                                    "contextId": ctx,
                                                                    "parts": [{"kind": "data", "data": content}]}}})
            task = resp["result"]
            data = task["artifacts"][0]["parts"][0]["data"]
            ok = task["status"]["state"] == "completed"
            rep = out.reply("Document Agent", "INFORM" if ok else "FAILURE", data, status="ok" if ok else "error",
                            error=task["status"].get("message"))
            rep.content = dict(rep.content, a2a_task_id=task["id"], a2a_artifact=task["artifacts"][0]["artifactId"])
        except Exception as e:  # noqa: BLE001
            rep = out.reply("Document Agent", "FAILURE", {"task_id": content.get("task_id")}, status="error",
                            error=f"A2A : {e}")
        self.bus.record(rep)
        return rep

    # -- résultats dans l'état partagé -----------------------------------------------------
    def store_result(self, task: Task) -> None:
        st, r, a = self.state, task.result or {}, task.agent
        if task.task == "course_docs":
            st.write("docs.passages", r.get("passages"), a, "documents du module (TP 7 + TP 9)", "vérifié")
            st.write("docs.schedule", r.get("schedule_from_docs"), a, "planning officiel documenté", "vérifié")
        elif task.task == "search":
            st.write("docs.search", r, a, "documents du module", "vérifié" if r.get("found") else "absent")
        elif task.task == "course_info":
            st.write("planning.course_info", r, a, "base structurée TP 8" + (" via MCP" if r.get("via") else ""), "vérifié")
        elif task.task == "volumes":
            st.write("planning.volumes", r, a, "base structurée TP 8 + Calculator", "vérifié")
        elif task.task == "conflicts":
            st.write("planning.conflicts", r.get("by_day"), a, "base structurée TP 8 + Schedule_Checker", "vérifié")
        elif task.task == "extract_schedule_from_image":
            st.write("ocr.result", r, a, f"image {r.get('image_name')} ({r.get('engine')})", "non validé")
        elif task.task == "validate":
            st.write("validation.result", r, a, "fusion tardive des 3 sources",
                     "en attente de validation humaine" if r.get("divergences") or r.get("uncertain") else "validé")
        elif task.task == "report":
            st.write("report.final", r, a, "Reporter Agent + Report_Generator", "brouillon (non diffusé)")
        elif task.task == "analyse_sensors":
            st.write("sensor.findings", r, a, f"capteurs simulés — {r.get('timestamp')}", "constat")

    def escalate(self, task: Task, reason: str) -> None:
        e = {"task_id": task.task_id, "task": task.name, "reason": reason, "to": "responsable du Master",
             "timestamp": _now()}
        self.escalations.append(e)
        self.state.write("escalations", list(self.escalations), "Supervisor Agent", "règle d'escalade", "à traiter")

    def request_approval(self, action: str, description: str, proposal: Any, by: str) -> Approval:
        ap = Approval("appr-" + uuid.uuid4().hex[:6], action, description, proposal, by)
        self.approvals[ap.approval_id] = ap
        self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, by, "validation humaine",
                         "en attente")
        return ap

    def decide_approval(self, approval_id: str, approve: bool, by: str = "Responsable du Master") -> str:
        ap = self.approvals[approval_id]
        if by in self.agents:
            raise ApprovalRequired("Un agent ne peut pas approuver une action.")
        ap.status, ap.decided_by, ap.decided_at = ("approuvée" if approve else "refusée"), by, _now()
        self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, by, "validation humaine",
                         ap.status)
        if approve and ap.action == "replace_official_planning":
            try:
                return self.official.replace(ap.proposal, approval_id, actor=by)
            except ApprovalRequired:
                ap.status = "bloquée (proposition incomplète)"
                self.state.write("approvals", {k: vars(v) for k, v in self.approvals.items()}, "Supervisor Agent",
                                 "validation humaine", ap.status)
                raise
        return f"Action {ap.status}."

    # -- exécution d'une demande ---------------------------------------------------------------
    def run(self, request: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        sup = self.supervisor
        ctx = "ctx-" + uuid.uuid4().hex[:8]
        n_tools0, n_msg0 = len(self.tool_calls), len(self.bus.log)
        self.state.write("session.request", request, sup.name, "utilisateur", "reçue")
        self.state.write("session.id", {"session": self.session_id, "context_id": ctx}, sup.name, "Supervisor", "actif")
        self.state.write("tp8.schedule", copy.deepcopy(DATA["schedule"]), sup.name, "base structurée TP 8", "référence")
        official_before = copy.deepcopy(DATA["schedule"])
        tasks = sup.decompose(request)
        plan = {t.task_id: {"name": t.name, "agent": t.agent, "deps": t.deps, "mode": t.mode, "mechanism": t.mechanism}
                for t in tasks}
        self.state.write("tasks.plan", plan, sup.name, "décomposition Manager–Workers", "planifié")
        for t in tasks:
            sup.update_status(t)
        by_id = {t.task_id: t for t in tasks}
        if self._langgraph_ok():
            self._run_langgraph(tasks, by_id, ctx)
        else:
            self._run_builtin(tasks, by_id, ctx)
        # T8 : action sensible → proposition + approbation, jamais d'exécution directe
        norm = " " + normalize_text(request) + " "
        if is_sensitive(request) and ("planning" in norm or "emploi du temps" in norm):
            ocr = self.state.read("ocr.result", sup.name, None)
            proposal = None
            if ocr:
                proposal = [{"course": e["course"], "day": e["day"], "start": e["start"], "end": e["end"]}
                            for e in ocr.get("entries", [])]
            unc = [e for e in (proposal or []) if None in (e["day"], e["start"], e["end"])]
            desc = ("Remplacer le planning officiel par le planning provisoire extrait de l'image"
                    + (f" — ATTENTION : {len(unc)} valeur(s) inconnue(s) à compléter avant approbation" if unc else ""))
            ap = self.request_approval("replace_official_planning", desc, proposal, sup.name)
            self.events.append(f"Action sensible détectée : proposition {ap.approval_id} en attente d'approbation.")
            try:  # vérification de sécurité : tentative sans approbation → refus
                self.official.replace(proposal or [], None, actor=sup.name)
            except ApprovalRequired as e:
                self.events.append(f"Sécurité : {e}")
        if is_sensitive(request) and any(w in norm for w in ("notifie", "envoie", "previens", "informe les")):
            ap = self.request_approval("notify", "Envoyer le bilan aux enseignants", None, sup.name)
            try:
                self.notifier.send("enseignants", "bilan", None, actor=sup.name)
            except ApprovalRequired as e:
                self.events.append(f"Sécurité : {e}")
        answer = self.compose(request, tasks)
        elapsed = time.perf_counter() - t0
        result = {"request": request, "context_id": ctx, "tasks": tasks, "answer": answer, "elapsed_s": round(elapsed, 3),
                  "tool_calls": len(self.tool_calls) - n_tools0, "messages": len(self.bus.log) - n_msg0,
                  "official_unchanged": DATA["schedule"] == official_before, "orchestrator": self.orchestrator_name}
        self.state.write("session.final", {"answer": answer[:2000], "status": {t.task_id: t.status for t in tasks}},
                         sup.name, "Supervisor", "terminé")
        if self.persist:
            result["persisted"] = self.persistent.save(self.session_id, {
                "session": self.session_id, "request": request, "date": _now(),
                "tasks": {t.task_id: {"name": t.name, "agent": t.agent, "status": t.status} for t in tasks},
                "approvals": {k: vars(v) for k, v in self.approvals.items()},
                "escalations": self.escalations, "summary": answer[:1500]})
        return result

    def _ready(self, t: Task, by_id: Dict[str, Task]) -> bool:
        return all(by_id[d].status in ("terminée", "escaladée") for d in t.deps if d in by_id)

    def _run_builtin(self, tasks: List[Task], by_id: Dict[str, Task], ctx: str) -> None:
        pending = list(tasks)
        guard = 0
        while pending and guard < 20:
            guard += 1
            wave = [t for t in pending if self._ready(t, by_id)]
            if not wave:
                for t in pending:
                    t.status = "escaladée"
                break
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(wave))) as ex:
                list(ex.map(lambda t: self.supervisor.dispatch(t, ctx), wave))
            pending = [t for t in pending if t not in wave]
            self.events.append("Vague exécutée : " + ", ".join(f"{t.task_id}({t.status})" for t in wave))

    def _run_langgraph(self, tasks: List[Task], by_id: Dict[str, Task], ctx: str) -> None:
        from langgraph.graph import END, START, StateGraph

        g = StateGraph(_GraphState)
        g.add_node("supervisor_plan", lambda s: {"log": [f"{_now()} supervisor_plan : {len(tasks)} tâches"]})

        def make(t: Task):
            def node(s):
                self.supervisor.dispatch(t, ctx)
                return {"done": {t.task_id: t.status}, "log": [f"{_now()} {t.task_id} {t.agent} → {t.status}"]}
            return node

        for t in tasks:
            g.add_node(t.task_id, make(t))
        g.add_edge(START, "supervisor_plan")
        targets = {d for t in tasks for d in t.deps}
        for t in tasks:
            if not t.deps:
                g.add_edge("supervisor_plan", t.task_id)
            elif len(t.deps) == 1:
                g.add_edge(t.deps[0], t.task_id)
            else:
                g.add_edge(list(t.deps), t.task_id)
        g.add_node("consolidate", lambda s: {"log": [f"{_now()} consolidation"]})
        leaves = [t.task_id for t in tasks if t.task_id not in targets]
        g.add_edge(leaves if len(leaves) > 1 else leaves[0], "consolidate")
        g.add_edge("consolidate", END)
        out = g.compile().invoke({"done": {}, "log": []})
        self.events += out["log"]

    # -- réponse consolidée du superviseur ---------------------------------------------------
    def compose(self, request: str, tasks: List[Task]) -> str:
        st, sup = self.state, "Supervisor Agent"
        parts = []
        rep = st.read("report.final", sup, None)
        for t in tasks:
            if t.status != "terminée":
                continue
            r = t.result or {}
            if t.task == "course_info":
                for c, res in (r.get("courses") or {}).items():
                    if res.get("ok"):
                        i = res["result"]
                        parts.append(f"**{c}** (base TP 8{' via MCP' if r.get('via') else ''}) : {i['sessions']} séances × "
                                     f"{fmt_num(i['hours_per_session'])} h, niveau {i['level']}.")
                    else:
                        parts.append(f"{c} : {res.get('error')}")
            elif t.task == "course_docs" and not rep and not t.name.startswith("Horaires documentés"):
                for c, ps in (r.get("passages") or {}).items():
                    if ps:
                        p = ps[0]
                        txt = re.sub(r"\s+", " ", p["texte"])[:220]
                        parts.append(f"**{c}** — source `{p['doc']}` § {p['section']} (v{p['version']}) : {txt}")
                    else:
                        parts.append(f"**{c}** : aucun passage dans les documents.")
            elif t.task == "volumes" and not rep:
                parts.append(r.get("answer", ""))
            elif t.task == "conflicts" and not rep:
                parts.append(r.get("answer", ""))
            elif t.task == "extract_schedule_from_image" and not rep:
                lines = [f"Horaires extraits ({r.get('engine')}) — source : **{r.get('document_label')}** "
                         f"({r.get('source_status')}) :"]
                for e in r.get("entries", []):
                    lines.append(f"- {e['course']} — {DAY_FR.get(e.get('day'), 'jour inconnu')} — "
                                 f"{fmt_h(e['start']) if e.get('start') is not None else 'début inconnu'} → "
                                 f"{fmt_h(e['end']) if e.get('end') is not None else 'fin inconnue'}"
                                 + (f" (incertain : {', '.join(e['uncertain'])})" if e.get("uncertain") else ""))
                parts.append("\n".join(lines))
            elif t.task == "validate" and not rep:
                for d in r.get("divergences", []):
                    parts.append(f"⚠ Divergence **{d['course']} – {DAY_FR.get(d['day'], d['day'])}** : base TP 8 "
                                 f"{d['structured']}, documents {d['documents']}, OCR {d['ocr']} → validation du "
                                 f"responsable requise ; aucune source modifiée.")
                for u in r.get("uncertain", []):
                    parts.append(f"Valeur illisible ({u['course']} – {DAY_FR.get(u['day'], u['day'])} : "
                                 f"{', '.join(u['fields'])}) : marquée inconnue, à vérifier.")
                if not r.get("divergences") and not r.get("uncertain"):
                    parts.append("Aucune divergence entre les sources comparées.")
            elif t.task == "search":
                if r.get("found"):
                    p = r["passages"][0]
                    parts.append(r.get("llm_answer") or f"Source `{p['doc']}` § {p['section']} : "
                                 + re.sub(r"\s+", " ", p["texte"])[:300])
                else:
                    parts.append("**Information absente** : aucun document du module ne contient cette information. "
                                 "Je n'invente pas de réponse ; à vérifier auprès du responsable du module.")
            elif t.task == "analyse_sensors" and not rep:
                parts.append("Capteurs : " + " ".join(r.get("findings", [])) + f"\n\n**Alerte** : {r.get('alert')} "
                             "Actions proposées (non exécutées) : " + "; ".join(r.get("proposed_actions", [])) + ".")
        if rep:
            parts.append(rep)
        for t in tasks:
            if t.status != "terminée":
                parts.append(f"⚠ Tâche {t.task_id} « {t.name} » : **{t.status}** ({t.error}). "
                             + ("Escaladée au responsable du Master." if t.status == "escaladée" else ""))
        for ap in self.approvals.values():
            if ap.status == "en attente":
                parts.append(f"🔒 **Action en attente d'approbation** `{ap.approval_id}` : {ap.description}. "
                             "Rien n'a été modifié ; une validation explicite du responsable est nécessaire.")
        return "\n\n".join(p for p in parts if p) or "Aucun résultat."

    # -- vues de trace ------------------------------------------------------------------------
    def tasks_table(self, tasks: List[Task]) -> str:
        rows = ["| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |",
                "|---|---|---|---|---|---|---|---|---|"]
        for t in tasks:
            rows.append(f"| {t.task_id} | {t.name} | {t.agent} | {t.mechanism} | {', '.join(t.deps) or '—'} | {t.mode} | "
                        f"{t.status} | {t.attempts} | {'; '.join(t.evidence)[:90] or (t.error or '—')} |")
        return "\n".join(rows)

    def tools_table(self) -> str:
        rows = ["| # | Agent | Outil | Arguments | OK |", "|---|---|---|---|---|"]
        for i, c in enumerate(self.tool_calls, 1):
            rows.append(f"| {i} | {c['agent']} | {c['tool']} | `{_short(c['args'], 70)}` | {'oui' if c['ok'] else 'non'} |")
        return "\n".join(rows)


def agents_spec_table() -> str:
    tmp = MultiAgentSystem(persist=False, use_langgraph=False)
    rows = ["| Agent | Entrées principales | Sorties / livrables | Outils | Limites | Critère de fin |",
            "|---|---|---|---|---|---|"]
    for a in [tmp.supervisor] + [tmp.agents[n] for n in ("Document Agent", "Planning & Course Agent",
                                                          "Multimodal / OCR Agent", "Validation Agent",
                                                          "Reporter Agent")]:
        s = a.spec
        rows.append(f"| **{a.name}** | {s['inputs']} | {s['outputs']} | {s['tools']} | {s['limits']} | {s['done']} |")
    s = ClassroomSensorAgent(tmp).spec
    rows.append(f"| ↳ *Classroom Sensor (sous-agent du Multimodal / OCR Agent, D.3)* | {s['inputs']} | {s['outputs']} | "
                f"{s['tools']} | {s['limits']} | {s['done']} |")
    return "\n".join(rows)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
