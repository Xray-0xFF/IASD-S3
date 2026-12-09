# -*- coding: utf-8 -*-
"""TP 8 — agent multi-outils (boucle raisonnement → action → observation).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.decision import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# EXERCICE 4 — AGENT MULTI-OUTILS (boucle raisonnement → action → observation)
# ===========================================================================
@dataclass
class Step:
    iteration: int
    thought: str
    tool: Optional[str] = None
    args: Dict[str, Any] = field(default_factory=dict)
    observation: Any = None
    cached: bool = False


@dataclass
class AgentResult:
    request: str
    answer: str
    analysis: Optional[Analysis]
    steps: List[Step]
    memory: Dict[str, Any]
    iterations: int
    stopped: str            # "final" | "max_iterations" | "error"
    engine: str = "règles"

    @property
    def tools_used(self) -> List[str]:
        return [s.tool for s in self.steps if s.tool]

    def trace_markdown(self) -> str:
        out = [f"**Demande :** {self.request}", ""]
        if self.analysis:
            a = self.analysis
            label = "Analyse" if self.engine == "règles" else "Analyse indicative (règles, Gemini décide seul)"
            out.append(f"**{label} :** intention = `{a.intent}` ({INTENT_LABELS[a.intent]}) — {a.reason}. "
                       f"Cours : {', '.join(a.courses + a.unknown_courses) or '—'} ; "
                       f"jours : {', '.join(a.days) or '—'} ; outils prévus : {', '.join(a.tools) or 'aucun'}.")
            out.append("")
        out += ["| It. | Raisonnement | Outil | Arguments | Observation |", "|---|---|---|---|---|"]
        for s in self.steps:
            obs = summarize_obs(s.observation)
            obs = re.sub(r"\s+", " ", str(obs)).replace("|", "/")
            obs = obs[:160] + ("…" if len(obs) > 160 else "")
            args = json.dumps(s.args, ensure_ascii=False) if s.args else ""
            args = args[:90] + ("…" if len(args) > 90 else "")
            out.append(f"| {s.iteration} | {s.thought} | {s.tool or '—'}{' (cache)' if s.cached else ''} | "
                       f"`{args}` | {obs} |" if args else
                       f"| {s.iteration} | {s.thought} | {s.tool or '—'} | | {obs} |")
        out += ["", f"*{len(self.tools_used)} appel(s) d'outils — {self.iterations} itération(s) — arrêt : {self.stopped} "
                    f"— moteur : {self.engine}*"]
        return "\n".join(out)


def summarize_obs(obs: Any) -> str:
    """Résumé court d'une observation d'outil (pour les traces)."""
    if not isinstance(obs, dict):
        return "—" if obs is None else str(obs)
    if not obs.get("ok"):
        s = "ERREUR : " + str(obs.get("error", ""))
        if obs.get("suggestions"):
            s += " Suggestions : " + ", ".join(obs["suggestions"])
        return s
    r, tool = obs.get("result"), obs.get("tool")
    if tool == "Calculator":
        return obs.get("expression", str(r))
    if tool == "Course_Search":
        return f"{r['name']} : {r['sessions']} séances × {fmt_num(r['hours_per_session'])} h ({r['level']})"
    if tool == "Schedule_Checker":
        if not r["conflicts"]:
            return f"{DAY_FR[r['day']]} : {len(r['sessions'])} cours, aucun conflit"
        return f"{DAY_FR[r['day']]} : " + "; ".join(
            f"conflit {c['course_1']} / {c['course_2']} de {fmt_h(c['overlap_start'])} à {fmt_h(c['overlap_end'])}"
            for c in r["conflicts"])
    if tool == "Report_Generator":
        return f"rapport Markdown ({len(str(r).splitlines())} lignes)"
    return json.dumps(r, ensure_ascii=False, default=str)[:160]


class MultiToolAgent:
    """Agent multi-outils à décision par règles (déterministe, sans LLM).

    À chaque itération, la politique `decide()` examine la demande analysée et la MÉMOIRE
    (résultats intermédiaires) puis choisit : appeler un outil du catalogue, ou répondre.
    """

    def __init__(self, catalog: ToolCatalog = CATALOG, max_iterations: int = 15, use_cache: bool = True):
        self.catalog = catalog
        self.max_iterations = max_iterations
        self.use_cache = use_cache
        self.cache: Dict[str, Dict[str, Any]] = {}

    # -- Q14 : fonction principale -------------------------------------------
    def run(self, request: str, max_iterations: Optional[int] = None) -> AgentResult:
        limit = max_iterations or self.max_iterations
        analysis = analyze_request(request)
        memory: Dict[str, Any] = {"courses": {}, "missing": {}, "hours": {}, "sum": None, "summed": [],
                                  "schedule": {}, "report": None, "errors": [], "calc": None}
        steps: List[Step] = []
        for it in range(1, limit + 1):
            decision = self.decide(analysis, memory)
            if decision[0] == "final":
                steps.append(Step(it, "Toutes les informations nécessaires sont disponibles → réponse finale."))
                return AgentResult(request, decision[1], analysis, steps, memory, it, "final")
            _, thought, tool, args = decision
            key = tool + json.dumps(args, sort_keys=True, ensure_ascii=False)
            cached = self.use_cache and key in self.cache
            obs = self.cache[key] if cached else self.catalog.call(tool, args)        # Q16 : exécution
            if self.use_cache and obs.get("ok"):
                self.cache[key] = obs
            self.remember(memory, tool, args, obs)                                     # Q17 : mémoire
            steps.append(Step(it, thought, tool, args, obs, cached))
        # Q19 : limite atteinte
        partial = self.compose(analysis, memory, partial=True)
        return AgentResult(request, f"⚠ Limite de {limit} itérations atteinte : arrêt de sécurité.\n\n"
                                    f"Résultat partiel :\n\n{partial}", analysis, steps, memory, limit, "max_iterations")

    # -- Q15 / Q18 : sélection dynamique de l'outil suivant --------------------
    def needed_courses(self, a: Analysis) -> List[str]:
        if a.intent in ("course_info", "course_hours"):
            return a.courses[:1] or a.unknown_courses[:1]
        if a.intent in ("total_hours", "report"):
            if len(a.courses) >= 2:
                return a.courses
            return list(DATA["courses"])        # « les trois cours » / rapport global = tous les cours
        return []

    def needed_days(self, a: Analysis) -> List[str]:
        if a.intent not in ("conflicts", "report"):
            return []
        if a.days:
            return a.days
        days = {normalize_day(s.get("day", "")) for s in DATA["schedule"]} - {None}
        return sorted(days, key=WEEK.index)

    def decide(self, a: Analysis, m: Dict[str, Any]):
        if a.intent == "unknown":
            return ("final", "Je n'ai pas identifié d'opération réalisable avec mes outils. Je peux : rechercher un cours, "
                             "calculer un volume horaire (d'un cours ou total), détecter les conflits d'une journée "
                             "ou générer un rapport global. Outils : " + ", ".join(self.catalog.names()) + ".")
        if a.intent == "calculation":
            if m["calc"] is None and a.calc:
                op, x, y = a.calc
                return ("call", f"Expression détectée → Calculator ({op})", "Calculator",
                        {"operation": op, "a": x, "b": y})
            return ("final", self.compose(a, m))
        # 1) informations des cours
        for c in self.needed_courses(a):
            if c not in m["courses"] and c not in m["missing"]:
                return ("call", f"Il me faut les données du cours « {c} » → Course_Search", "Course_Search",
                        {"course_name": c})
        # 2) volume de chaque cours = séances × heures/séance
        if a.intent in ("course_hours", "total_hours", "report"):
            for c, info in m["courses"].items():
                if c not in m["hours"]:
                    return ("call", f"Volume de {c} = séances × heures/séance → Calculator", "Calculator",
                            {"operation": "multiply", "a": info["sessions"], "b": info["hours_per_session"]})
        # 3) total = somme des volumes (additions successives)
        if a.intent in ("total_hours", "report") and len(m["hours"]) >= 1:
            names = [c for c in m["hours"] if c not in m["summed"]]
            if m["sum"] is None and names:
                m["sum"], m["summed"] = m["hours"][names[0]], [names[0]]    # initialisation (pas un appel d'outil)
                names = names[1:]
            if names:
                c = names[0]
                return ("call", f"Total partiel {fmt_num(m['sum'])} h + {c} ({fmt_num(m['hours'][c])} h) → Calculator",
                        "Calculator", {"operation": "add", "a": m["sum"], "b": m["hours"][c]})
        # 4) conflits par journée
        for d in self.needed_days(a):
            if d not in m["schedule"]:
                return ("call", f"Vérifier les chevauchements du {DAY_FR[d]} → Schedule_Checker", "Schedule_Checker",
                        {"day": d})
        # 5) rapport global à partir des résultats intermédiaires
        if a.intent == "report" and m["report"] is None:
            vols = [{"course": c, "hours": h, "sessions": m["courses"][c]["sessions"],
                     "hours_per_session": m["courses"][c]["hours_per_session"]} for c, h in m["hours"].items()]
            confs = [c for r in m["schedule"].values() for c in r.get("conflicts", [])]
            notes = [f"cours introuvable : {c}" for c in m["missing"]] + m["errors"]
            args = {"volumes": vols, "conflicts": confs, "notes": notes}
            if m["sum"] is not None:
                args["total_hours"] = m["sum"]
            return ("call", "Assembler volumes + total + conflits → Report_Generator", "Report_Generator", args)
        return ("final", self.compose(a, m))

    # -- Q17 : mise à jour de la mémoire ----------------------------------------
    def remember(self, m: Dict[str, Any], tool: str, args: Dict[str, Any], obs: Dict[str, Any]) -> None:
        if not obs.get("ok"):
            if tool == "Course_Search":
                m["missing"][args.get("course_name", "?")] = obs
            elif tool == "Calculator" and not m["courses"]:
                m["calc"] = obs          # calcul direct demandé par l'utilisateur : l'erreur EST la réponse
                return
            else:
                m["errors"].append(f"{tool} : {obs.get('error')}")
            if tool == "Calculator" and args.get("operation") == "multiply":
                # évite de redemander indéfiniment le même calcul : on marque le cours en échec
                for c, info in m["courses"].items():
                    if c not in m["hours"] and info["sessions"] == args.get("a"):
                        m["hours"][c] = float("nan")
                        break
            if tool == "Schedule_Checker":
                m["schedule"][args.get("day")] = {"conflicts": [], "error": obs.get("error")}
            if tool == "Report_Generator":
                m["report"] = "(échec de génération du rapport) " + obs.get("error", "")
            return
        r = obs["result"]
        if tool == "Course_Search":
            m["courses"][r["name"]] = r
        elif tool == "Calculator":
            if args["operation"] == "multiply" and any(c not in m["hours"] for c in m["courses"]):
                c = next(c for c, info in m["courses"].items() if c not in m["hours"]
                         and info["sessions"] == args["a"] and info["hours_per_session"] == args["b"])
                m["hours"][c] = r
            elif args["operation"] == "add" and m["sum"] is not None:
                c = next(c for c in m["hours"] if c not in m["summed"])
                m["sum"], m["summed"] = r, m["summed"] + [c]
            else:
                m["calc"] = obs
        elif tool == "Schedule_Checker":
            m["schedule"][r["day"]] = r
        elif tool == "Report_Generator":
            m["report"] = r

    # -- réponse finale ------------------------------------------------------------
    def compose(self, a: Analysis, m: Dict[str, Any], partial: bool = False) -> str:
        parts = []
        for name, err in m["missing"].items():
            sug = err.get("suggestions") or []
            parts.append(f"Le cours « {name} » n'existe pas dans la base"
                         + (f" (vouliez-vous dire : {', '.join(sug)} ?)" if sug else "")
                         + f". Cours disponibles : {', '.join(err.get('available', []))}.")
        if a.intent == "course_info":
            for c, info in m["courses"].items():
                parts.append(f"**{c}** : {info['sessions']} séances de {fmt_num(info['hours_per_session'])} h, "
                             f"niveau {info['level']}.")
        if a.intent == "course_hours":
            for c, h in m["hours"].items():
                i = m["courses"][c]
                parts.append(f"Le cours **{c}** comporte **{fmt_num(h)} heures** "
                             f"({i['sessions']} séances × {fmt_num(i['hours_per_session'])} h).")
        if a.intent == "total_hours":
            detail = " + ".join(f"{c} {fmt_num(h)} h" for c, h in m["hours"].items())
            if m["sum"] is not None and len(m["summed"]) == len(m["hours"]):
                parts.append(f"Le volume horaire total est de **{fmt_num(m['sum'])} heures** ({detail}).")
            elif detail:
                parts.append(f"Volumes calculés : {detail}" + (" (total incomplet)." if partial else "."))
        if a.intent == "conflicts":
            for d, r in m["schedule"].items():
                if r.get("error"):
                    parts.append(f"{DAY_FR.get(d, d).capitalize()} : vérification impossible ({r['error']}).")
                elif r["conflicts"]:
                    for c in r["conflicts"]:
                        parts.append(f"**Oui, conflit le {DAY_FR[d]}** : {c['course_1']} ({c['slot_1']}) et "
                                     f"{c['course_2']} ({c['slot_2']}) se chevauchent de {fmt_h(c['overlap_start'])} "
                                     f"à {fmt_h(c['overlap_end'])} ({c['overlap_hours']} h).")
                elif not r["sessions"]:
                    parts.append(f"Aucun cours n'est programmé le {DAY_FR[d]} : donc aucun conflit.")
                else:
                    parts.append(f"Aucun conflit le {DAY_FR[d]} ({len(r['sessions'])} cours programmé(s)).")
        if a.intent == "report":
            if m["report"]:
                parts.append(m["report"])
            else:
                parts.append("Rapport non généré (étapes incomplètes). Données déjà collectées : "
                             + (", ".join(f"{c} ({fmt_num(m['hours'][c])} h)" if c in m["hours"] else c for c in m["courses"])
                                or "aucune") + ".")
        if a.intent == "calculation" and m["calc"]:
            c = m["calc"]
            parts.append(f"Résultat : {c['expression']}" if c.get("ok") else f"Calcul impossible : {c.get('error')}")
        for e in m["errors"]:
            if a.intent != "report":
                parts.append(f"⚠ {e}")
        return "\n\n".join(parts) or "Aucun résultat."


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
