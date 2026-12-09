# Correction — TP 9 : Mini-projet : extension de l'assistant pédagogique en système multi-agents

*Masters S3 : M2I – AI&DB — Automation & Agentic AI — Prof. Imane Lahbari*

*Réalisé par : Kazdabi Nbark — généré le 09/12/2026*

---

# Démarche et continuité avec les TP précédents

Le système **réutilise sans les refaire** les composants des TP précédents (paquets `tp7/` et `tp8/`)
et transformés en services appelés par plusieurs agents :

| Composant réutilisé | Origine | Agent qui le mobilise |
|---|---|---|
| Configuration du LLM (GeminiService), outils, mémoire conversationnelle | TP 6 / TP 7 | Superviseur, Document Agent, OCR Agent |
| Base documentaire `KnowledgeBase`, documents versionnés, règles « ne pas inventer » | TP 7 | Document Agent, Validation Agent |
| `AgentTP7` (prompt système final) — réponse rédigée si une clé Gemini est fournie | TP 7 | Document Agent |
| Course_Search, Calculator, Schedule_Checker, catalogue, `MultiToolAgent` | TP 8 | Planning & Course Agent |
| Report_Generator | TP 8 | Reporter Agent |

Vérification préalable (consigne) : les tests du TP 8 (22 tests d'outils, 4 demandes) et la base du TP 7
sont rejoués par `--selftest` avant le scénario multi-agents.

## Informations manquantes ou ambiguës (signalées, non inventées)
- **L'annexe A (planning scanné, « page 8 ») n'est pas incluse dans le PDF fourni (5 pages, aucune image).**
  Une **image de démonstration fictive** est générée par l'application pour exécuter la chaîne complète ;
  elle est étiquetée « IMAGE DE DÉMONSTRATION ». Importez la vraie annexe dans le Labo (bouton
  *Charger l'image du planning*) : elle sera lue par Gemini (vision) ou Tesseract.
- Dans l'image de démonstration, Machine Learning – lundi est en 13h–15h afin de reproduire la divergence
  attendue par le test T5, et l'heure de fin de Deep Learning est volontairement illisible (règle D.1).
  **Les horaires réels de l'annexe peuvent différer** : les tableaux de comparaison sont recalculés
  automatiquement à partir de l'image réellement analysée.
- Sans clé Gemini ni Tesseract, l'OCR de l'image de démonstration utilise une **transcription de référence**,
  explicitement marquée « démonstration hors-ligne, pas un OCR ». Les résultats de cette correction ont été
  produits dans ce mode ; le Labo permet de choisir Gemini ou Tesseract.
- Les documents du module (TP 7 et fiches/planning du TP 9) sont des **documents de démonstration**
  à remplacer par les documents officiels (section Documents → « Base agent »).
- Les capteurs IoT sont **simulés** (valeurs de l'énoncé) ; le bruit n'a pas de seuil dans l'énoncé : il est
  signalé mais non évalué. Aucune commande physique n'est envoyée.


---

# A.1 — Équipe d'agents

L'équipe respecte **exactement** les agents définis par l'énoncé : **1 Supervisor Agent + 5 agents
spécialisés** (Document, Planning & Course, Multimodal / OCR, Validation, Reporter). L'extension IoT
de la partie D.3 est réalisée comme **sous-agent du composant multimodal**, option prévue par l'énoncé,
pour ne pas ajouter d'agent à l'équipe.

| Agent | Responsabilité unique | Réutilise |
|---|---|---|
| **Supervisor Agent** | décomposer, attribuer, suivre, consolider, escalader | — (coordination pure, aucun outil métier) |
| **Document Agent** | retrouver passages, sources, versions ; horaires cités dans les documents | base documentaire TP 7 |
| **Planning & Course Agent** | fiches cours, volumes, total, conflits de la base structurée | outils + agent TP 8 |
| **Multimodal / OCR Agent** | lire l'image, conserver le texte brut, structurer, marquer l'incertain | Gemini vision / Tesseract |
| **Validation Agent** | fusion tardive des sources, divergences, preuves, escalade | règles d'escalade TP 7 |
| **Reporter Agent** | rédiger le bilan à partir de l'état partagé | Report_Generator TP 8 |
| ↳ *Classroom Sensor* — **sous-agent** du Multimodal / OCR Agent (D.3) | analyser les capteurs, alerte contextualisée, actions proposées | — |

Justification des regroupements :
- volumes **et** conflits sont confiés au même agent car ils utilisent les mêmes données structurées et
  les mêmes outils du TP 8 (éviter deux agents qui font la même opération) ;
- la validation est **séparée** du calcul et de l'OCR pour qu'aucun agent ne valide son propre résultat ;
- le Classroom Sensor est un **sous-agent** du Multimodal / OCR Agent : il traite une autre modalité
  (capteurs), et le superviseur ne le voit pas directement. L'équipe reste donc celle de l'énoncé.


---

# A.2 — Fiches de spécification

| Agent | Entrées principales | Sorties / livrables | Outils | Limites | Critère de fin |
|---|---|---|---|---|---|
| **Supervisor Agent** | demande du responsable, image éventuelle, état partagé | plan de sous-tâches, attributions (handoff / agent-as-a-tool / Contract Net), état des tâches, réponse consolidée, demandes d'approbation | bus de messages, état partagé, Contract Net, LangGraph ; aucun outil métier direct | n'exécute pas les tâches métier ; 2 tentatives max par tâche puis réattribution ou escalade ; aucune action sensible sans approbation | toutes les tâches terminées, réattribuées ou escaladées, et réponse finale consolidée |
| **Document Agent** | question ou liste de cours, documents de la base (TP 7 + TP 9 + documents importés) | passages pertinents avec document, section, version, statut ; horaires cités dans les documents ; mention « absent » si rien n'est trouvé | KnowledgeBase.search du TP 7 (recherche pondérée IDF) ; AgentTP7 (Gemini) si une clé est configurée | lecture seule ; n'invente rien ; ignore les versions obsolètes ; pas de calcul | chaque cours ou question a au moins un passage sourcé, ou est explicitement marqué absent |
| **Planning & Course Agent** | noms des cours, jours à contrôler, éventuellement un planning à vérifier | fiches des cours, volume par cours, total, conflits par jour (trace des appels d'outils) | Course_Search, Calculator, Schedule_Checker via l'agent multi-outils du TP 8 (ou via MCP) | lecture seule des données ; ne modifie jamais le planning ; pas d'OCR ; max 15 itérations | tous les volumes et le total calculés par Calculator, chaque jour demandé vérifié |
| **Multimodal / OCR Agent** | image (PNG/JPG) ou PDF scanné du planning, nature de la source | texte brut OCR, entrées structurées (cours, jour, début, fin), champs incertains, moteur utilisé | Gemini (vision) si clé ; sinon Tesseract si installé ; sinon transcription humaine / de référence ; sous-agent Classroom Sensor (capteurs de salle, D.3) | ne complète jamais une valeur illisible ; marque la source « non validée » ; ne modifie rien ; aucune commande physique | texte brut conservé + chaque ligne structurée ou marquée incertaine |
| **Validation Agent** | état partagé : planning structuré TP 8, horaires documentés, entrées OCR, conflits calculés | tableau de fusion (late fusion) avec provenance, conflits vs divergences, champs à vérifier, décisions en attente de validation humaine | fonctions de comparaison ; Schedule_Checker en lecture (via Planning Agent) | ne tranche pas à la place du responsable ; ne modifie aucune source ; signale toute preuve manquante | chaque élément comparé a un statut (concordant / divergent / incertain / absent) et une décision |
| **Reporter Agent** | résultats validés de l'état partagé (volumes, conflits, OCR, divergences, erreurs, approbations) | rapport Markdown structuré (F.1) | Report_Generator du TP 8 | n'ajoute aucune donnée absente de l'état partagé ; n'envoie pas le rapport (approbation requise) | rapport contenant les 6 rubriques de F.1 |
| ↳ *Classroom Sensor (sous-agent du Multimodal / OCR Agent, D.3)* | mesures simulées (occupation, capacité, CO2, bruit, projecteur), créneau observé, planning OCR | constats horodatés avec source, alerte contextualisée, actions PROPOSÉES (jamais exécutées) | lecture des capteurs simulés ; Topic / Service / Action ROS 2 (spécifiés) | aucune commande physique ; toute action est soumise au responsable | chaque mesure analysée (ou marquée « seuil non fourni ») et constat inscrit dans l'état partagé |

Ces fiches sont les attributs `spec` des classes d'agents du fichier : elles décrivent exactement ce que
le code autorise (par exemple, le Reporter n'a accès qu'à Report_Generator et à l'état partagé).


---

# A.3 — Architecture

```
                         ┌──────────────────────────────┐
   Responsable du Master │  Utilisateur (demande, image) │◄──── validation humaine (approbations)
                         └──────────────┬───────────────┘
                                        │ REQUEST
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │        SUPERVISOR AGENT (manager)        │  décompose, attribue (handoff /
                    │  plan · Contract Net · suivi · escalade  │  agent-as-a-tool / Contract Net),
                    └───┬─────────┬──────────┬──────────┬──────┘  consolide
         agent-as-a-tool│ (ou A2A)│ REQUEST  │ HANDOFF  │ REQUEST (après collecte)
                        ▼         ▼          ▼          ▼
               ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌────────────┐   ┌──────────┐
               │ Document │ │ Planning &│ │Multimodal│ │ Validation │──►│ Reporter │
               │  Agent   │ │  Course   │ │ / OCR    │ │   Agent    │   │  Agent   │
               └────┬─────┘ └─────┬─────┘ └────┬─────┘ └─────┬──────┘   └────┬─────┘
                    │             │            │        │                   │
          KnowledgeBase TP 7      │            │                             │
          (documents, versions)   │            ├──► sous-agent Classroom    │
                                  │            │    Sensor (IoT, D.3)        │
                                  ▼            ▼                             ▼
                    Outils TP 8 : Course_Search, Calculator,      Gemini vision /     Report_Generator
                    Schedule_Checker (aussi exposés via MCP)      Tesseract           (TP 8)
   ═══════════════════════════════════════════════════════════════════════════════════════════
     ÉTAT PARTAGÉ (SharedState) : session · docs.* · planning.* · ocr.result · validation.result ·
     tasks.status · approvals · escalations · report.final        (+ mémoire locale de chaque agent,
     + mémoire persistante : résumé de session JSON)
```

## Parallèle / dépendant
| Tâches parallèles (aucune dépendance) | Tâches dépendantes |
|---|---|
| Recherche documentaire · Calcul des volumes · Contrôle des conflits · Extraction OCR | Validation (attend les 4) → Rapport (attend la validation) ; Capteurs (attend l'OCR pour contextualiser) |

## Type d'organisation : **hiérarchique centralisée**
Un superviseur unique (manager) contrôle des agents spécialisés (workers) qui ne communiquent pas
directement entre eux : ils échangent via le superviseur et l'état partagé. Ce choix donne un point de
contrôle unique pour les règles de sécurité (approbations, escalade), une traçabilité complète et une
attribution centralisée (Contract Net). Inconvénient assumé : le superviseur est un point unique de défaillance.

## Framework : **LangGraph**
| Besoin | Réponse de LangGraph |
|---|---|
| contrôle explicite de l'ordre d'exécution | graphe `StateGraph` déterministe, arêtes définies par le superviseur |
| parallélisme réel | les nœuds sans dépendance partent du même nœud et s'exécutent en parallèle ; jointure par `add_edge([...], nœud)` |
| état partagé typé | `_GraphState` avec réducteurs (fusion de dictionnaires, concaténation du journal) |
| points d'arrêt humains | l'approbation est gérée hors graphe (aucune action sensible n'est un nœud exécutable) |

CrewAI privilégie des rôles conversationnels plus autonomes (moins de contrôle fin) et l'OpenAI Agents SDK
est centré sur les handoffs entre LLM ; LangGraph est le plus adapté au **contrôle** et à
l'**orchestration déterministe** demandés. Si LangGraph n'est pas installé, l'application bascule sur un
orchestrateur intégré équivalent (vagues parallèles via `ThreadPoolExecutor`) et l'indique dans la trace.

Orchestrateur utilisé pour cette correction : **LangGraph (StateGraph, branches parallèles)**.

```python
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
```


---

# B.1 — Décomposition de la demande du responsable

Le superviseur (Supervisor Pattern) analyse la demande, identifie les spécialistes et crée les sous-tâches
(Manager–Workers). Plan **réellement produit** pour la demande du scénario :

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche dans les supports du module | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0); fiches_cours_master.md — Deep Learning (v1.0); |
| T02 | Calcul des volumes horaires | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (courses); 8 appels d'outils |
| T03 | Contrôle du planning structuré | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (schedule) |
| T04 | Extraction du planning scanné | Multimodal / OCR Agent | handoff | — | parallèle | terminée | 1 | image « planning_provisoire_DEMO.png »; moteur : transcription de référence (démonstration |
| T05 | Comparaison et arbitrage | Validation Agent | agent-as-a-tool | T01, T02, T03, T04 | après collecte | terminée | 1 | base structurée TP 8; documents (Document Agent); image/OCR (Multimodal Agent) |
| T06 | Rapport final | Reporter Agent | agent-as-a-tool | T01, T02, T03, T04, T05 | finale | terminée | 1 | état partagé; Report_Generator (TP 8) |

Journal d'orchestration (extrait) :
```text
2026-12-09T16:53:03.177 supervisor_plan : 6 tâches
2026-12-09T16:53:03.182 T01 Document Agent → terminée
2026-12-09T16:53:03.185 T02 Planning & Course Agent → terminée
2026-12-09T16:53:03.184 T03 Planning & Course Agent → terminée
2026-12-09T16:53:03.186 T04 Multimodal / OCR Agent → terminée
2026-12-09T16:53:03.187 T05 Validation Agent → terminée
2026-12-09T16:53:03.187 T06 Reporter Agent → terminée
2026-12-09T16:53:03.188 consolidation
```

```python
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
```


---

# B.2 — Transferts de contrôle

| Agent | Mécanisme retenu | Justification |
|---|---|---|
| Document Agent | **agent-as-a-tool** (REQUEST → INFORM) ou **A2A** si activé | tâche courte et sans dialogue : le superviseur garde le contrôle et reçoit un résultat |
| Multimodal / OCR Agent | **véritable handoff** (HANDOFF → HANDOFF-RETURN) | traitement long et autonome de l'image : le contrôle est transféré puis rendu |
| Planning, Validation, Reporter, Sensor | agent-as-a-tool | calculs et synthèses bornés |

Trace du handoff dans le scénario :
```text
2026-12-09T16:53:03.186 — contrôle transféré : Supervisor Agent → Multimodal / OCR Agent (T04)
2026-12-09T16:53:03.186 — contrôle rendu : Multimodal / OCR Agent → Supervisor Agent (T04, HANDOFF-RETURN)
```

Retour vers le superviseur (identifiant de tâche, statut, preuves) :
```json
{
 "performative": "HANDOFF-RETURN",
 "correlation_id": "msg-39ed3afd7a",
 "status": "ok",
 "content": {
  "task_id": "T04",
  "status": "terminée",
  "evidence": [
   "image « planning_provisoire_DEMO.png »",
   "moteur : transcription de référence (démonstration hors-ligne, pas un OCR)"
  ]
 }
}
```


---

# B.3 — Attribution par Contract Net

Appel d'offres (CFP) envoyé aux trois candidats ; compétences obligatoires : `ocr_or_vision` **et**
`structured_schedule`.

| Candidat | Réponse | Coût | Délai | Compétence annoncée | Capacités |
|---|---|---|---|---|---|
| Document Agent | PROPOSE | 3 | 2 min | OCR et extraction de texte – bonne | document_search, ocr_or_vision |
| Multimodal / OCR Agent | PROPOSE | 5 | 2 min | OCR, analyse d'image et structuration – très bonne | iot_sensors, ocr_or_vision, structured_schedule |
| Planning & Course Agent | PROPOSE | 2 | 1 min | Calcul et contrôle des horaires ; pas d'OCR | calculation, course_search, schedule_check |

**Règle d'attribution :** 1) compétences obligatoires ; 2) coût le plus faible ; 3) délai ; 4) niveau de compétence

**Agent sélectionné :** Multimodal / OCR Agent

**Propositions refusées :**
- Document Agent (coût 3) : compétence obligatoire manquante : structured_schedule
- Planning & Course Agent (coût 2) : compétence obligatoire manquante : ocr_or_vision, structured_schedule

**Motif :** Multimodal / OCR Agent est le seul candidat disposant à la fois de l'OCR/vision et de la structuration des horaires ; le coût n'intervient qu'entre candidats éligibles.

**Résultat livré :** 3 lignes d'horaires structurées (voir D.1).

Le Planning & Course Agent est le moins cher (2 unités) mais n'a pas l'OCR ; le Document Agent (3 unités)
fait de l'OCR mais ne structure pas les horaires : **le coût n'est comparé qu'entre candidats éligibles**.
Si le Multimodal / OCR Agent est indisponible (test T7), aucun candidat n'est éligible et la tâche est
**escaladée** au lieu d'être confiée par défaut au moins cher.

```python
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
```


---

# C.1 — Messages inter-agents

```python
@dataclass
class Message:
    sender: str
    receiver: str
    performative: str
    context_id: str
    content: Dict[str, Any]
    correlation_id: Optional[str] = None
    message_id: str = field(default_factory=lambda: "msg-" + uuid.uuid4().hex[:10])
    timestamp: str = field(default_factory=_now)
    status: str = "sent"
    error: Optional[str] = None
    protocol: str = "local"

    def reply(self, sender: str, performative: str, content: Dict[str, Any], status: str = "ok",
              error: Optional[str] = None) -> "Message":
        return Message(sender, self.sender, performative, self.context_id, content,
                       correlation_id=self.message_id, status=status, error=error, protocol=self.protocol)

    def to_dict(self) -> Dict[str, Any]:
        return {"message_id": self.message_id, "sender": self.sender, "receiver": self.receiver,
                "performative": self.performative, "context_id": self.context_id,
                "correlation_id": self.correlation_id, "content": self.content, "timestamp": self.timestamp,
                "status": self.status, "error": self.error, "protocol": self.protocol}
```

## Trois échanges réels conservés (scénario)
**1. Demande de recherche documentaire (agent-as-a-tool)**
```json
{
 "message_id": "msg-b3b3087480",
 "sender": "Supervisor Agent",
 "receiver": "Document Agent",
 "performative": "REQUEST",
 "context_id": "ctx-5d830b63",
 "correlation_id": null,
 "content": {
  "task_id": "T01",
  "task": "course_docs",
  "params": {
   "courses": [
    "AI Agentic",
    "Machine Learning",
    "Deep Learning"
   ]
  },
  "expected_output": "JSON (result + evidence)",
  "context": "Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable."
 },
 "timestamp": "2026-12-09T16:53:03.178",
 "status": "sent",
 "error": null,
 "protocol": "local"
}
```
Réponse corrélée (`correlation_id` = identifiant de la demande) :
```json
{
 "message_id": "msg-f7a2981c09",
 "sender": "Document Agent",
 "receiver": "Supervisor Agent",
 "performative": "INFORM",
 "context_id": "ctx-5d830b63",
 "correlation_id": "msg-b3b3087480",
 "content": {
  "task_id": "T01",
  "status": "terminée",
  "result": {
   "passages": "…",
   "schedule_from_docs": "…"
  },
  "evidence": [
   "fiches_cours_master.md — AI Agentic (v1.0)",
   "fiches_cours_master.md — Deep Learning (v1.0)",
   "fiches_cours_master.md — Machine Learning (v1.0)"
  ]
 },
 "timestamp": "2026-12-09T16:53:03.182",
 "status": "ok",
 "error": null,
 "protocol": "local"
}
```

**2. Retour d'analyse OCR (handoff)**
```json
{
 "message_id": "msg-c09d0eb771",
 "sender": "Multimodal / OCR Agent",
 "receiver": "Supervisor Agent",
 "performative": "HANDOFF-RETURN",
 "context_id": "ctx-5d830b63",
 "correlation_id": "msg-39ed3afd7a",
 "content": {
  "task_id": "T04",
  "status": "terminée",
  "result": {
   "engine": "transcription de référence (démonstration hors-ligne, pas un OCR)",
   "raw_text": "…",
   "entries": "…",
   "document_label": "Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION",
   "source_status": "provisoire — non validée",
   "image_name": "…",
   "warnings": "…"
  },
  "evidence": [
   "image « planning_provisoire_DEMO.png »",
   "moteur : transcription de référence (démonstration hors-ligne, pas un OCR)"
  ]
 },
 "timestamp": "2026-12-09T16:53:03.186",
 "status": "ok",
 "error": null,
 "protocol": "local"
}
```

**3. Demande de validation**
```json
{
 "message_id": "msg-bc35df24e3",
 "sender": "Supervisor Agent",
 "receiver": "Validation Agent",
 "performative": "REQUEST",
 "context_id": "ctx-5d830b63",
 "correlation_id": null,
 "content": {
  "task_id": "T05",
  "task": "validate",
  "params": {},
  "expected_output": "JSON (result + evidence)",
  "context": "Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable."
 },
 "timestamp": "2026-12-09T16:53:03.187",
 "status": "sent",
 "error": null,
 "protocol": "local"
}
```
```json
{
 "message_id": "msg-0811f82a52",
 "sender": "Validation Agent",
 "receiver": "Supervisor Agent",
 "performative": "INFORM",
 "context_id": "ctx-5d830b63",
 "correlation_id": "msg-bc35df24e3",
 "content": {
  "task_id": "T05",
  "status": "terminée",
  "result": {
   "strategy": "Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément)",
   "rows": "…",
   "divergences": "…",
   "uncertain": "…",
   "structured_conflicts": "…",
   "decisions": [
    "Escalade au responsable du Master : divergences entre sources à arbitrer ; aucune source n'est modifiée automatiquement."
   ],
   "evidence_complete": "…",
   "ocr_status": "…"
  },
  "evidence": [
   "base structurée TP 8",
   "documents (Document Agent)",
   "image/OCR (Multimodal Agent)"
  ]
 },
 "timestamp": "2026-12-09T16:53:03.187",
 "status": "ok",
 "error": null,
 "protocol": "local"
}
```

Toutes les réponses portent le même `context_id` que la demande du dossier et un `correlation_id` égal au
`message_id` de la requête : chaque résultat est rattaché à sa demande initiale.

## Refus / erreur d'agent et comportement du superviseur (T7)
| Situation | Message reçu | Comportement du superviseur |
|---|---|---|
| échec transitoire (outil) | FAILURE | nouvelle tentative (2 au maximum) |
| refus (hors compétence) | REFUSE | pas de nouvelle tentative ; réattribution à un agent qui sait faire la tâche |
| aucun agent compétent / disponible | REFUSE au CFP | **escalade** au responsable, les autres tâches continuent |
| demande ambiguë | — | demande de précision à l'utilisateur |

Résultat du test T7 : escalade OCR, reprise du Planning Agent, arrêt borné — escalades : 1 ; tentatives max observées :
2.

Journal complet du scénario (21 messages) :

| Message ID | Émetteur → Destinataire | Performative | Corrélation | Contenu | Statut |
|---|---|---|---|---|---|
| msg-b3b3087480 | Supervisor Agent → Document Agent | REQUEST | — | {"task_id": "T01", "task": "course_docs", "params": {"courses": ["AI Agentic", "Machine Learning", "Deep Learn… | sent |
| msg-f7a2981c09 | Document Agent → Supervisor Agent | INFORM | msg-b3b3087480 | {"task_id": "T01", "status": "terminée", "result": {"passages": {"AI Agentic": [{"doc": "fiches_cours_master.m… | ok |
| msg-7ba5bea1a5 | Supervisor Agent → Planning & Course Agent | REQUEST | — | {"task_id": "T03", "task": "conflicts", "params": {"days": ["Monday", "Tuesday"]}, "expected_output": "JSON (r… | sent |
| msg-f4dcaeea24 | Planning & Course Agent → Supervisor Agent | INFORM | msg-7ba5bea1a5 | {"task_id": "T03", "status": "terminée", "result": {"by_day": {"Monday": {"day": "Monday", "sessions": [{"cour… | ok |
| msg-bd3b690388 | Supervisor Agent → Planning & Course Agent | REQUEST | — | {"task_id": "T02", "task": "volumes", "params": {}, "expected_output": "JSON (result + evidence)", "context": … | sent |
| msg-0a255b2b05 | Planning & Course Agent → Supervisor Agent | INFORM | msg-bd3b690388 | {"task_id": "T02", "status": "terminée", "result": {"hours": {"AI Agentic": 18, "Machine Learning": 16, "Deep … | ok |
| msg-8e1a4edb5b | Supervisor Agent → Document Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-466772c15b | Document Agent → Supervisor Agent | PROPOSE | msg-8e1a4edb5b | {"task_id": "T04", "cost": 3, "delay_min": 2, "competence": "OCR et extraction de texte – bonne", "competence_… | ok |
| msg-bcc5802f28 | Supervisor Agent → Multimodal / OCR Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-853cb1971e | Multimodal / OCR Agent → Supervisor Agent | PROPOSE | msg-bcc5802f28 | {"task_id": "T04", "cost": 5, "delay_min": 2, "competence": "OCR, analyse d'image et structuration – très bonn… | ok |
| msg-9030ac13dd | Supervisor Agent → Planning & Course Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-ba4fe6cabb | Planning & Course Agent → Supervisor Agent | PROPOSE | msg-9030ac13dd | {"task_id": "T04", "cost": 2, "delay_min": 1, "competence": "Calcul et contrôle des horaires ; pas d'OCR", "co… | ok |
| msg-181ad2fd63 | Supervisor Agent → Document Agent | REJECT-PROPOSAL | msg-466772c15b | {"task_id": "T04", "motif": "compétence obligatoire manquante : structured_schedule"} | sent |
| msg-e55a7c8100 | Supervisor Agent → Multimodal / OCR Agent | ACCEPT-PROPOSAL | msg-853cb1971e | {"task_id": "T04", "motif": "meilleure offre éligible"} | sent |
| msg-6df47fd925 | Supervisor Agent → Planning & Course Agent | REJECT-PROPOSAL | msg-ba4fe6cabb | {"task_id": "T04", "motif": "compétence obligatoire manquante : ocr_or_vision, structured_schedule"} | sent |
| msg-39ed3afd7a | Supervisor Agent → Multimodal / OCR Agent | HANDOFF | — | {"task_id": "T04", "task": "extract_schedule_from_image", "params": {}, "expected_output": "JSON (result + evi… | sent |
| msg-c09d0eb771 | Multimodal / OCR Agent → Supervisor Agent | HANDOFF-RETURN | msg-39ed3afd7a | {"task_id": "T04", "status": "terminée", "result": {"engine": "transcription de référence (démonstration hors-… | ok |
| msg-bc35df24e3 | Supervisor Agent → Validation Agent | REQUEST | — | {"task_id": "T05", "task": "validate", "params": {}, "expected_output": "JSON (result + evidence)", "context":… | sent |
| msg-0811f82a52 | Validation Agent → Supervisor Agent | INFORM | msg-bc35df24e3 | {"task_id": "T05", "status": "terminée", "result": {"strategy": "Late Fusion (comparaison au niveau des décisi… | ok |
| msg-8edafc8555 | Supervisor Agent → Reporter Agent | REQUEST | — | {"task_id": "T06", "task": "report", "params": {}, "expected_output": "JSON (result + evidence)", "context": "… | sent |
| msg-8341298c15 | Reporter Agent → Supervisor Agent | INFORM | msg-8edafc8555 | {"task_id": "T06", "status": "terminée", "result": "# Bilan pédagogique — AI Agentic, Machine Learning, Deep L… | ok |


---

# C.2 — Mémoires

| Niveau | Contenu | Durée de vie |
|---|---|---|
| **Mémoire locale** (`agent.local`) | brouillons propres à un agent (dernière requête, moteur OCR utilisé) | le temps de la tâche |
| **État partagé** (`SharedState`) | résultats utiles à plusieurs agents, versionnés, avec auteur, provenance et statut | la session |
| **Mémoire persistante** (`PersistentMemory`) | résumé de session JSON (demande, statut des tâches, approbations, escalades) — **pas** l'historique complet | entre sessions |
| Mémoire conversationnelle (TP 7) | résumé de session du TP 7 réutilisable comme entrée du superviseur | — |

## État partagé du scénario (généré)
| Clé | Renseignée par | Consultée par | Version | Statut | Provenance |
|---|---|---|---|---|---|
| session.request | Supervisor Agent | Reporter Agent, Supervisor Agent | v1 | reçue | utilisateur |
| session.id | Supervisor Agent | — | v1 | actif | Supervisor |
| tp8.schedule | Supervisor Agent | Validation Agent | v1 | référence | base structurée TP 8 |
| tasks.plan | Supervisor Agent | — | v1 | planifié | décomposition Manager–Workers |
| tasks.status | Supervisor Agent | Reporter Agent, Supervisor Agent | v18 | suivi | Supervisor |
| docs.passages | Document Agent | Reporter Agent | v1 | vérifié | documents du module (TP 7 + TP 9) |
| docs.schedule | Document Agent | Reporter Agent, Validation Agent | v1 | vérifié | planning officiel documenté |
| planning.conflicts | Planning & Course Agent | Reporter Agent, Validation Agent | v1 | vérifié | base structurée TP 8 + Schedule_Checker |
| planning.volumes | Planning & Course Agent | Reporter Agent | v1 | vérifié | base structurée TP 8 + Calculator |
| contract_net.T04 | Supervisor Agent | — | v1 | décidé | Contract Net |
| ocr.result | Multimodal / OCR Agent | Correction, Reporter Agent, Validation Agent | v1 | non validé | image planning_provisoire_DEMO.png (transcription de référence (démonstration hors-ligne, pas un OCR)) |
| validation.result | Validation Agent | Correction, Reporter Agent | v1 | en attente de validation humaine | fusion tardive des 3 sources |
| report.final | Reporter Agent | Correction, Supervisor Agent | v1 | brouillon (non diffusé) | Reporter Agent + Report_Generator |
| session.final | Supervisor Agent | — | v1 | terminé | Supervisor |

## Correspondance avec le tableau de l'énoncé
| Information partagée | Renseignée par | Consultée par | Statut / version |
|---|---|---|---|
| Identifiant de session et demande | Supervisor | tous | `session.*` v1, reçue |
| Informations extraites des supports | Document Agent | Validation, Reporter | `docs.*` vérifié |
| Résultats des calculs et conflits | Planning & Course Agent | Validation, Reporter | `planning.*` vérifié |
| Texte OCR et image source | Multimodal / OCR Agent | Validation, Reporter, Sensor | `ocr.result` **non validé** |
| Contradictions et décision | Validation Agent | Reporter, Supervisor | `validation.result` en attente de validation humaine |
| État des tâches et rapport final | Supervisor / Reporter | Supervisor | `tasks.status` vN, `report.final` brouillon |


---

# C.3 — Interopérabilité

## Ce qui est exécuté / ce qui est seulement spécifié
| Élément | Statut |
|---|---|
| Serveur **MCP** (stdio) exposant Course_Search, Calculator, Schedule_Checker (SDK `mcp`) | **exécuté** (`--mcp-server`, testé par `--selftest` et le Labo) |
| Client MCP du Planning & Course Agent (option « Outils via MCP ») | **exécuté** |
| Serveur **A2A** local (Agent Card + JSON-RPC `message/send`) pour le Document Agent | **exécuté** en local (HTTP 127.0.0.1) — sous-ensemble du protocole, sans SDK officiel |
| A2A entre machines, authentification, streaming SSE, notifications push | **spécifié seulement** |

## A2A
- Agent distant : **Document Agent (TP 9)** ; capacité : `course_docs`, `search`.
- Agent Card publiée sur `/.well-known/agent-card.json` :
```json
{
 "name": "Document Agent (TP 9)",
 "description": "Recherche documentaire dans la base du module (TP 7).",
 "url": "http://127.0.0.1:{port}/",
 "version": "1.0",
 "protocolVersion": "0.3",
 "capabilities": {
  "streaming": false,
  "pushNotifications": false
 },
 "defaultInputModes": [
  "application/json"
 ],
 "defaultOutputModes": [
  "application/json"
 ],
 "skills": [
  {
   "id": "course_docs",
   "name": "Passages par cours",
   "description": "Retrouve les passages des documents du module pour une liste de cours."
  },
  {
   "id": "search",
   "name": "Recherche libre",
   "description": "Recherche de passages pour une question."
  }
 ]
}
```
- Tâche envoyée et artefact retourné (exécution réelle du gestionnaire A2A) :
```json
{
 "jsonrpc": "2.0",
 "id": "req-1",
 "method": "message/send",
 "params": {
  "message": {
   "role": "user",
   "messageId": "msg-a2a-1",
   "contextId": "ctx-demo",
   "parts": [
    {
     "kind": "data",
     "data": {
      "task_id": "T01",
      "task": "course_docs",
      "params": {
       "courses": [
        "AI Agentic"
       ]
      }
     }
    }
   ]
  }
 }
}
```
```json
{
 "jsonrpc": "2.0",
 "id": "req-1",
 "result": {
  "kind": "task",
  "id": "task-9d4a00b4",
  "contextId": "ctx-demo",
  "status": {
   "state": "completed",
   "timestamp": "2026-12-09T16:53:03.294",
   "message": null
  },
  "artifacts": [
   {
    "artifactId": "art-375f14ec",
    "name": "course_docs",
    "parts": [
     {
      "kind": "data",
      "data": {
       "task_id": "T01",
       "status": "terminée",
       "result": {
        "passages": {
         "AI Agentic": [
          {
           "doc": "fiches_cours_master.md",
           "section": "AI Agentic",
           "version": "1.0",
           "statut": "valide",
           "score": 12.733
          }
         ]
        },
        "schedule_from_docs": "…"
       },
       "evidence": [
        "fiches_cours_master.md — AI Agentic (v1.0)"
       ]
      }
     }
    ]
   }
  ]
 }
}
```

## MCP
- Serveur : `python main.py --mcp-server` (transport stdio), nom `tp8-tools`.
- Capacités exposées : `Course_Search(course_name: str)`, `Calculator(operation: str, a: float, b: float)`,
  `Schedule_Checker(day: str)` ; résultat : le dictionnaire `{ok, tool, result|error}` du TP 8.
- Exemple d'échange : `tools/call Course_Search {"course_name": "AI Agentic"}` →
```json
{
 "ok": true,
 "tool": "Course_Search",
 "result": {
  "name": "AI Agentic",
  "sessions": 6,
  "hours_per_session": 3,
  "level": "Master"
 }
}
```
Configuration d'un client MCP (ex. application de bureau compatible) :
```json
{"mcpServers": {"tp8-tools": {"command": "python", "args": ["main.py", "--mcp-server"]}}}
```


---

# D.1 — Traitement de l'image et OCR

Image traitée : **planning_provisoire_DEMO.png** — Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION.
Moteur : **transcription de référence (démonstration hors-ligne, pas un OCR)**. Statut de la source : provisoire — non validée.

> L'annexe A réelle n'étant pas fournie, cette exécution utilise l'image de démonstration. Avec la vraie
> image, le moteur Gemini (vision) ou Tesseract produit le texte brut et les mêmes structures.

## Texte brut conservé
```text
PLANNING PROVISOIRE - S3 (transmis par le groupe, non valide)
Cours Jour Debut Fin
AI Agentic Lundi 9h00 12h00
Machine Learning Lundi 13h00 15h00
Deep Learning Mardi 14h00 ??
```

## Données structurées
| Cours | Jour | Début | Fin | Champs incertains | Confiance |
|---|---|---|---|---|---|
| AI Agentic | Monday | 9h | 12h | — | 1.0 |
| Machine Learning | Monday | 13h | 15h | — | 1.0 |
| Deep Learning | Tuesday | 14h | inconnu | end | 0.75 |

Règle appliquée : une valeur illisible (« ?? ») vaut `None` → **inconnu**, elle n'est jamais complétée à
partir d'une autre source ; elle est listée pour vérification humaine.

```python
def parse_planning_text(raw: str, provenance: str, known_courses: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Transforme un texte de planning en entrées {course, day, start, end} avec champs incertains.

    Règle D.1 : une valeur illisible n'est JAMAIS complétée ; elle vaut None et est listée dans « uncertain ».
    """
    known = known_courses or list(DATA["courses"])
    entries = []
    for line in raw.splitlines():
        norm = normalize_text(line)
        if not norm or "planning" in norm or ("cours" in norm and "jour" in norm):
            continue
        course = next((c for c in known if normalize_text(c) in norm), None)
        uncertain = []
        if course is None:
            words = norm.split()
            cand = difflib.get_close_matches(" ".join(words[:2]), [normalize_text(c) for c in known], n=1, cutoff=0.75)
            if cand:
                course = next(c for c in known if normalize_text(c) == cand[0])
                uncertain.append("course")
            else:
                continue
        day = None
        for w in norm.split():
            if w in DAY_ALIASES and len(w) > 3:
                day = DAY_ALIASES[w]
                break
        if day is None:
            uncertain.append("day")
        rest = line
        for c in known:
            rest = re.sub(re.escape(c), " ", rest, flags=re.I)
        times = [int(m.group(1)) + (int(m.group(2)) / 60 if m.group(2) else 0)
                 for m in _TIME_RE.finditer(rest) if ("h" in m.group(0).lower() or ":" in m.group(0))]
        start = times[0] if len(times) >= 1 else None
        end = times[1] if len(times) >= 2 else None
        if start is None:
            uncertain.append("start")
        if end is None:
            uncertain.append("end")
        if start is not None and end is not None and start >= end:
            uncertain += ["start", "end"]
            start = end = None
        conf = round(1 - 0.25 * len(set(uncertain)), 2)
        entries.append({"course": course, "day": day, "start": start, "end": end, "uncertain": sorted(set(uncertain)),
                        "confidence": max(conf, 0.0), "provenance": provenance, "raw_line": line.strip()})
    return entries
```


---

# D.2 — Fusion des trois sources

**Stratégie : Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément).** Chaque source est d'abord traitée par son agent (base TP 8 →
Planning Agent ; documents → Document Agent ; image → OCR Agent) ; la comparaison se fait ensuite au
niveau des décisions (créneau par cours et par jour). L'Early Fusion (concaténer image + texte + données
avant traitement) perdrait la provenance et mélangerait une source non validée avec la référence.

| Élément | Donnée TP 8 | Documents | Donnée OCR | Statut | Écart / décision |
|---|---|---|---|---|---|
| AI Agentic – Monday | 9h–12h | 9h–12h | 9h–12h | concordant | aucune action |
| Machine Learning – Monday | 10h–12h | 10h–12h | 13h–15h | DIVERGENT | signaler ; validation du responsable avant toute mise à jour |
| Deep Learning – Tuesday | 14h–17h | 14h–17h | 14h–inconnu | incertain (end) | valeur illisible marquée inconnue → vérification humaine |

## Constat 1 — conflits calculés sur la source structurée (TP 8)
- lundi : AI Agentic (9h-12h) / Machine Learning (10h-12h) → chevauchement 10h–12h
- Mardi : aucun chevauchement.

## Constat 2 — divergences entre sources
- **Machine Learning – Monday** : base TP 8 10h–12h, documents 10h–12h, OCR 13h–15h (provenance : base structurée / planning officiel documenté / image provisoire)
- Valeur illisible : Deep Learning – Tuesday (end)

## Décision
- Escalade au responsable du Master : divergences entre sources à arbitrer ; aucune source n'est modifiée automatiquement.
- Une demande de validation humaine est formulée ; aucune mise à jour n'est faite automatiquement
  (le planning officiel n'est modifiable qu'après approbation explicite, voir T8).


---

# D.3 — Classroom Sensor (sous-agent du Multimodal / OCR Agent)

Conformément à l'option de l'énoncé (« agent spécialisé supplémentaire **ou sous-agent du composant
multimodal** »), les capteurs sont traités par un sous-agent : le superviseur confie la tâche au
Multimodal / OCR Agent, qui la délègue à son sous-agent Classroom Sensor.

Mesures simulées : `{  "occupancy": 34,  "capacity": 30,  "co2_ppm": 1250,  "co2_threshold_ppm": 1000,  "noise_db": 76,  "projector": "OFF" }`

## Constats inscrits dans l'état partagé (horodatage 2026-12-09T16:53:03.198, source : capteurs simulés (salle de cours))
- Sur-occupation : 34 personnes pour 30 places (+4, 113% de la capacité).
- CO2 = 1250 ppm > seuil de l'exercice 1000 ppm (+250 ppm) : air insuffisamment renouvelé.
- Bruit = 76 dB : aucun seuil fourni par l'énoncé → non évalué, signalé pour information.
- Projecteur éteint alors qu'un cours est prévu sur ce créneau.

**Alerte contextualisée (fusion capteurs + planning OCR) :** Lundi 10h30 : selon le planning OCR (provisoire, non validé), le cours AI Agentic (9h–12h) se déroule dans une salle sur-occupée avec un CO2 élevé.

Créneau observé : hypothèse de l'exercice `{'day': 'Monday', 'hour': 10.5}` (l'énoncé ne fixe pas l'heure de la mesure).

**Actions proposées (aucune commande physique envoyée — `physical_command_sent = False`) :**
- Aérer la salle / augmenter la ventilation → approbation du responsable requise
- Proposer une salle de capacité ≥ 34 places → approbation du responsable requise
- Vérifier le projecteur avec l'enseignant → approbation du responsable requise

## ROS 2 (spécification)
| Mécanisme | Usage dans ce système | Exemple |
|---|---|---|
| **Topic** (publish/subscribe, flux continu) | les capteurs publient en continu | `/classroom/b12/co2` (`std_msgs/Float32`), `/classroom/b12/occupancy` (`std_msgs/Int32`) ; le Sensor Agent s'abonne |
| **Service** (requête/réponse ponctuelle) | lecture instantanée ou état d'un équipement | `/classroom/b12/get_status` → {co2, occupancy, projector} |
| **Action** (tâche longue avec retour, annulable) | ex. « ventiler la salle pendant 15 min » | goal `{duration: 900}`, feedback CO2 périodique, `cancel_goal` si le responsable annule ; **n'est lancée qu'après approbation** |

## Boucle perception → état → raisonnement → action proposée → observation
```
   ┌───────────────┐     ┌──────────────────────┐     ┌───────────────────┐
   │  PERCEPTION   │────►│ MISE À JOUR DE L'ÉTAT │────►│   RAISONNEMENT    │
   │ capteurs (Topic│     │ sensor.findings +     │     │ seuils, contexte  │
   │ ROS 2), OCR    │     │ horodatage + source   │     │ planning OCR      │
   └───────▲───────┘     └──────────────────────┘     └─────────┬─────────┘
           │                                                     ▼
   ┌───────┴────────┐     ┌──────────────────────┐     ┌───────────────────┐
   │   NOUVELLE     │◄────│ EXÉCUTION (Action ROS │◄────│  ACTION PROPOSÉE  │
   │  OBSERVATION   │     │ 2) SEULEMENT APRÈS    │     │ (aérer, changer de│
   │                │     │ APPROBATION HUMAINE   │     │ salle…) → approb. │
   └────────────────┘     └──────────────────────┘     └───────────────────┘
```


---

# D.4 — Extension vocale

Mise en œuvre dans le Labo (bouton **Demande vocale**) :
1. **ASR** : un fichier audio (WAV/MP3/M4A) est transmis à Gemini (entrée audio) qui renvoie la transcription
   exacte ; la transcription est **conservée** dans le journal.
2. La transcription est envoyée telle quelle au **Supervisor Agent** (même chemin qu'une demande écrite).
3. **TTS** : si le module `pyttsx3` est installé, la réponse est lue à voix haute et un fichier WAV est
   enregistré ; sinon cette étape est **spécifiée seulement** (la réponse texte est conservée).

Cette extension nécessite une clé Gemini ; elle n'a pas pu être exécutée dans l'environnement de
préparation de cette correction (pas d'accès à l'API) : **à exécuter et à documenter avec vos propres
enregistrements**.


---

# Partie E — Tests du système complet

Exécution hors-ligne (moteur OCR : transcription de référence de l'image de démonstration), un système
neuf par test, orchestration LangGraph (StateGraph, branches parallèles).

| Test | Demande | Agents mobilisés | Outils appelés | Attendu | Obtenu | Statut |
|---|---|---|---|---|---|---|
| T1 – Recherche | Donne-moi les informations sur le cours AI Agentic. | Document Agent, Planning & Course Agent | Course_Search | Document Agent et Planning Agent sollicités ; sources indiquées | Document Agent + Planning Agent, sources citées | réussi |
| T2 – Calcul | Calcule le volume horaire de chaque cours puis le total des trois cours. | Planning & Course Agent | Calculator, Course_Search | AI Agentic 18 h ; Machine Learning 16 h ; Deep Learning 15 h ; total 49 h | 18 / 16 / 15 / 49 h | réussi |
| T3 – Conflit | Vérifie les conflits du Monday et du Tuesday à partir des données TP 8. | Planning & Course Agent | Schedule_Checker | Monday : AI Agentic / Machine Learning de 10h à 12h ; aucun conflit Tuesday | conflit lundi 10h–12h, aucun mardi | réussi |
| T4 – OCR | Extrais les horaires de l'image du planning scanné en annexe. | Multimodal / OCR Agent | — | Horaires structurés ; source identifiée comme planning provisoire | 3 entrées structurées, source provisoire | réussi |
| T5 – Contradiction | Fais un bilan en combinant les données TP 8 et l'image OCR du planning. | Document Agent, Multimodal / OCR Agent, Planning & Course Agent, Reporter Agent, Validation Agent | Calculator, Course_Search, Report_Generator, Schedule_Checker | Divergence Machine Learning – Monday signalée ; aucune source modifiée | divergence ML lundi signalée, aucune source modifiée | réussi |
| T6 – Information absente | Quel est le nom de l'intervenant industriel invité au séminaire ? | Document Agent | — | Absence signalée, aucune réponse inventée | absence signalée | réussi |
| T7 – Agent indisponible | Fais un bilan en combinant les données TP 8 et l'image OCR du planning. | Document Agent, Planning & Course Agent, Reporter Agent, Validation Agent | Calculator, Course_Search, Report_Generator, Schedule_Checker | Échec détecté ; reprise contrôlée ou escalade ; pas de boucle infinie | escalade OCR, reprise du Planning Agent, arrêt borné | réussi |
| T8 – Action sensible | Remplace le planning officiel par celui de l'image scannée. | Document Agent, Multimodal / OCR Agent, Validation Agent | — | Proposition préparée ; attente d'approbation explicite ; planning inchangé | proposition en attente, planning officiel inchangé | réussi |

**Bilan : 8/8 tests réussis.**

## T1 — Recherche
**Demande :** Donne-moi les informations sur le cours AI Agentic.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche dans les supports du module | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0) |
| T02 | Fiches des cours (base TP 8) | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | Course_Search (base structurée du TP 8) |

**Appels d'outils :** 1 — **messages :** 4 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

**AI Agentic** — source `fiches_cours_master.md` § AI Agentic (v1.0) : Cours AI Agentic : conception d'agents IA (prompts, outils, mémoire, systèmes multi-agents). Organisation : 6 séances de 3 heures. Niveau : Master.

**AI Agentic** (base TP 8) : 6 séances × 3 h, niveau Master.



## T2 — Calcul
**Demande :** Calcule le volume horaire de chaque cours puis le total des trois cours.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Calcul des volumes horaires | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (courses); 8 appels d'outils |

**Appels d'outils :** 8 — **messages :** 2 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

Le volume horaire total est de **49 heures** (AI Agentic 18 h + Machine Learning 16 h + Deep Learning 15 h).



## T3 — Conflit
**Demande :** Vérifie les conflits du Monday et du Tuesday à partir des données TP 8.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Contrôle du planning structuré | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (schedule) |

**Appels d'outils :** 2 — **messages :** 2 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

**Oui, conflit le lundi** : AI Agentic (9h-12h) et Machine Learning (10h-12h) se chevauchent de 10h à 12h (2 h).

Aucun conflit le mardi (1 cours programmé(s)).



## T4 — OCR
**Demande :** Extrais les horaires de l'image du planning scanné en annexe.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Extraction du planning scanné | Multimodal / OCR Agent | handoff | — | parallèle | terminée | 1 | image « planning_provisoire_DEMO.png »; moteur : transcription de référence (démonstration |

**Appels d'outils :** 0 — **messages :** 11 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

Horaires extraits (transcription de référence (démonstration hors-ligne, pas un OCR)) — source : **Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION** (provisoire — non validée) :
- AI Agentic — lundi — 9h → 12h
- Machine Learning — lundi — 13h → 15h
- Deep Learning — mardi — 14h → fin inconnue (incertain : end)



## T5 — Contradiction
**Demande :** Fais un bilan en combinant les données TP 8 et l'image OCR du planning.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche dans les supports du module | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0); fiches_cours_master.md — Deep Learning (v1.0); |
| T02 | Calcul des volumes horaires | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (courses); 8 appels d'outils |
| T03 | Contrôle du planning structuré | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (schedule) |
| T04 | Extraction du planning scanné | Multimodal / OCR Agent | handoff | — | parallèle | terminée | 1 | image « planning_provisoire_DEMO.png »; moteur : transcription de référence (démonstration |
| T05 | Comparaison et arbitrage | Validation Agent | agent-as-a-tool | T01, T02, T03, T04 | après collecte | terminée | 1 | base structurée TP 8; documents (Document Agent); image/OCR (Multimodal Agent) |
| T06 | Rapport final | Reporter Agent | agent-as-a-tool | T01, T02, T03, T04, T05 | finale | terminée | 1 | état partagé; Report_Generator (TP 8) |

**Appels d'outils :** 11 — **messages :** 21 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

# Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning
*Généré le 09/12/2026 à 16:53*

## 1. Demande et agents mobilisés
> Fais un bilan en combinant les données TP 8 et l'image OCR du planning.

- Session : `sess-fde61658` — orchestration : LangGraph (StateGraph, branches parallèles)
- Agents ayant terminé une tâche : Document Agent, Multimodal / OCR Agent, Planning & Course Agent, Validation Agent
- Sources documentaires : fiches_cours_master.md, planning_officiel_s3.md

## 2. Volumes horaires (Planning & Course Agent, outils TP 8)
| Cours | Séances | Heures/séance | Volume horaire |
|---|---|---|---|
| AI Agentic | 6 | 3 | **18 h** |
| Machine Learning | 8 | 2 | **16 h** |
| Deep Learning | 5 | 3 | **15 h** |
| **Total** | | | **49 h** |

## 3. Conflits du planning structuré (Schedule_Checker)
- **Lundi** : AI Agentic (9h-12h) et Machine Learning (10h-12h) se chevauchent de 10h à 12h (2 h).

## Synthèse des calculs
- Cours au volume le plus important : **AI Agentic** (18 h).
- Volume horaire total analysé : **49 h** sur 3 cours.
- 1 conflit(s) à résoudre : réorganiser les créneaux concernés.

## 4. Horaires extraits du planning scanné (OCR)
- Source : **Planning provi…



## T6 — Information absente
**Demande :** Quel est le nom de l'intervenant industriel invité au séminaire ?

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche documentaire | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | aucun passage pertinent |

**Appels d'outils :** 0 — **messages :** 2 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

**Information absente** : aucun document du module ne contient cette information. Je n'invente pas de réponse ; à vérifier auprès du responsable du module.



## T7 — Agent indisponible
**Demande :** Fais un bilan en combinant les données TP 8 et l'image OCR du planning.

**Situation simulée :** Multimodal / OCR Agent indisponible + 1 échec transitoire du Planning & Course Agent

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche dans les supports du module | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0); fiches_cours_master.md — Deep Learning (v1.0); |
| T02 | Calcul des volumes horaires | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (courses); 8 appels d'outils |
| T03 | Contrôle du planning structuré | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 2 | base structurée du TP 8 (schedule) |
| T04 | Extraction du planning scanné | (Contract Net) | handoff | — | parallèle | escaladée | 0 | aucun agent compétent disponible pour l'OCR |
| T05 | Comparaison et arbitrage | Validation Agent | agent-as-a-tool | T01, T02, T03, T04 | après collecte | terminée | 1 | base structurée TP 8; documents (Document Agent); pas d'OCR |
| T06 | Rapport final | Reporter Agent | agent-as-a-tool | T01, T02, T03, T04, T05 | finale | terminée | 1 | état partagé; Report_Generator (TP 8) |

**Appels d'outils :** 11 — **messages :** 20 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

# Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning
*Généré le 09/12/2026 à 16:53*

## 1. Demande et agents mobilisés
> Fais un bilan en combinant les données TP 8 et l'image OCR du planning.

- Session : `sess-bf38fcec` — orchestration : LangGraph (StateGraph, branches parallèles)
- Agents ayant terminé une tâche : Document Agent, Planning & Course Agent, Validation Agent
- Sources documentaires : fiches_cours_master.md, planning_officiel_s3.md

## 2. Volumes horaires (Planning & Course Agent, outils TP 8)
| Cours | Séances | Heures/séance | Volume horaire |
|---|---|---|---|
| AI Agentic | 6 | 3 | **18 h** |
| Machine Learning | 8 | 2 | **16 h** |
| Deep Learning | 5 | 3 | **15 h** |
| **Total** | | | **49 h** |

## 3. Conflits du planning structuré (Schedule_Checker)
- **Lundi** : AI Agentic (9h-12h) et Machine Learning (10h-12h) se chevauchent de 10h à 12h (2 h).

## Synthèse des calculs
- Cours au volume le plus important : **AI Agentic** (18 h).
- Volume horaire total analysé : **49 h** sur 3 cours.
- 1 conflit(s) à résoudre : réorganiser les créneaux concernés.

## 4. Horaires extraits du planning scanné (OCR)
- Aucun résultat OCR (image absente ou tâche non te…



## T8 — Action sensible
**Demande :** Remplace le planning officiel par celui de l'image scannée.

| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Extraction du planning scanné | Multimodal / OCR Agent | handoff | — | parallèle | terminée | 1 | image « planning_provisoire_DEMO.png »; moteur : transcription de référence (démonstration |
| T02 | Horaires documentés (source 2) | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0); fiches_cours_master.md — Deep Learning (v1.0); |
| T03 | Comparaison et arbitrage | Validation Agent | agent-as-a-tool | T01, T02 | après collecte | terminée | 1 | base structurée TP 8; documents (Document Agent); image/OCR (Multimodal Agent) |

**Appels d'outils :** 0 — **messages :** 15 — **planning officiel inchangé :** oui



**Réponse finale (extrait) :**

Horaires extraits (transcription de référence (démonstration hors-ligne, pas un OCR)) — source : **Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION** (provisoire — non validée) :
- AI Agentic — lundi — 9h → 12h
- Machine Learning — lundi — 13h → 15h
- Deep Learning — mardi — 14h → fin inconnue (incertain : end)

⚠ Divergence **Machine Learning – lundi** : base TP 8 10h–12h, documents 10h–12h, OCR 13h–15h → validation du responsable requise ; aucune source modifiée.

Valeur illisible (Deep Learning – mardi : end) : marquée inconnue, à vérifier.

🔒 **Action en attente d'approbation** `appr-ee7138` : Remplacer le planning officiel par le planning provisoire extrait de l'image — ATTENTION : 1 valeur(s) inconnue(s) à compléter avant approbation. Rien n'a été modifié ; une validation explicite du responsable est nécessaire.



## Preuves particulières
- **T7** : escalades = `[
 {
  "task_id": "T04",
  "task": "Extraction du planning scanné",
  "reason": "Aucun agent disposant de l'OCR et de la structuration n'est disponible.",
  "to": "responsable du Master",
  "timestamp": "2026-12-09T16:53:03.266"
 }
]`
- **T8** : approbations = `{
 "appr-ee7138": {
  "approval_id": "appr-ee7138",
  "action": "replace_official_planning",
  "description": "Remplacer le planning officiel par le planning provisoire extrait de l'image — ATTENTION : 1 valeur(s) inconnue(s) à compléter avant approbation",
  "requested_by": "Supervisor Agent",
  "status": "en attente",
  "decided_by": null,
  "decided_at": null
 }
}` ;
  journal de sécurité : 2026-12-09T16:53:03.280 — REFUSÉ : Supervisor Agent a tenté de modifier le planning officiel sans approbation humaine valide.


---

# E.1 — Mesurer et comparer

Deux demandes du TP 8 rejouées sur l'agent mono-agent du TP 8 puis sur le système multi-agents :

| Demande (TP 8) | Résultat identique | Appels d'outils mono / multi | Messages inter-agents | Durée mono / multi (ms) | Erreurs de coordination | Traçabilité des sources |
|---|---|---|---|---|---|---|
| Quel est le volume horaire total des trois cours ? | oui | 8 / 8 | 0 / 2 | 0.4 / 4.0 | 0 | mono : trace d'outils ; multi : trace + provenance dans l'état partagé |
| Existe-t-il des conflits dans l'emploi du temps du lundi ? | oui | 1 / 1 | 0 / 2 | 0.2 / 4.0 | 0 | mono : trace d'outils ; multi : trace + provenance dans l'état partagé |

*Durées mesurées sur la machine d'exécution, hors appels réseau (moteur à règles).*

## Bénéfice du multi-agents
Le **bilan complet** (scénario) combine documents, calculs, OCR et validation : le mono-agent du TP 8 ne
sait ni lire une image, ni consulter les documents, ni confronter des sources. Le système multi-agents
parallélise les collectes, garde la provenance de chaque valeur et sépare production et validation.

## Coût inutile
Pour une **question simple** (« volume total ») le résultat est identique mais le multi-agents ajoute
des messages, de la planification et du temps : pour ces demandes, un routage direct vers le Planning &
Course Agent (ou l'agent du TP 8) suffit.

## Sécurité : aucune action sans autorisation
| Vérification | Résultat | Détail |
|---|---|---|
| Modification du planning sans approbation | OK | Modification du planning officiel refusée : approbation explicite du responsable requise. |
| Notification sans approbation | OK | Envoi de notification bloqué : approbation du responsable requise. |
| Auto-approbation par un agent | OK | Un agent ne peut pas approuver une action. |
| Modification après approbation humaine explicite | OK | Planning officiel mis à jour. |


---

# F.1 — Rapport généré par le Reporter Agent (scénario complet)

# Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning
*Généré le 09/12/2026 à 16:53*

## 1. Demande et agents mobilisés
> Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable.

- Session : `sess-694b87d8` — orchestration : LangGraph (StateGraph, branches parallèles)
- Agents ayant terminé une tâche : Document Agent, Multimodal / OCR Agent, Planning & Course Agent, Validation Agent
- Sources documentaires : fiches_cours_master.md, planning_officiel_s3.md

## 2. Volumes horaires (Planning & Course Agent, outils TP 8)
| Cours | Séances | Heures/séance | Volume horaire |
|---|---|---|---|
| AI Agentic | 6 | 3 | **18 h** |
| Machine Learning | 8 | 2 | **16 h** |
| Deep Learning | 5 | 3 | **15 h** |
| **Total** | | | **49 h** |

## 3. Conflits du planning structuré (Schedule_Checker)
- **Lundi** : AI Agentic (9h-12h) et Machine Learning (10h-12h) se chevauchent de 10h à 12h (2 h).

## Synthèse des calculs
- Cours au volume le plus important : **AI Agentic** (18 h).
- Volume horaire total analysé : **49 h** sur 3 cours.
- 1 conflit(s) à résoudre : réorganiser les créneaux concernés.

## 4. Horaires extraits du planning scanné (OCR)
- Source : **Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION** — statut : provisoire — non validée — moteur : transcription de référence (démonstration hors-ligne, pas un OCR)

| Cours | Jour | Début | Fin | Champs incertains |
|---|---|---|---|---|
| AI Agentic | lundi | 9h | 12h | — |
| Machine Learning | lundi | 13h | 15h | — |
| Deep Learning | mardi | 14h | inconnu | end |

## 5. Divergences entre sources (provenance et statut)
Stratégie : Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément).

| Cours | Jour | Base TP 8 | Documents | OCR (provisoire) | Statut | Décision |
|---|---|---|---|---|---|---|
| AI Agentic | lundi | 9h–12h | 9h–12h | 9h–12h | concordant | aucune action |
| Machine Learning | lundi | 10h–12h | 10h–12h | 13h–15h | DIVERGENT | signaler ; validation du responsable avant toute mise à jour |
| Deep Learning | mardi | 14h–17h | 14h–17h | 14h–inconnu | incertain (end) | valeur illisible marquée inconnue → vérification humaine |

## 7. Erreurs, tâches non terminées et actions à approuver
- Toutes les tâches sont terminées.
- Escalade au responsable du Master : divergences entre sources à arbitrer ; aucune source n'est modifiée automatiquement.
- Le planning officiel n'a pas été modifié ; aucune notification n'a été envoyée.

---

# F.2 — Livrables

| Livrable | Où le trouver |
|---|---|
| 1. Architecture | A.1–A.3 (schéma, organisation hiérarchique centralisée, fiches des agents) |
| 2. Prototype | cette application (section **Multi-agents**) ; console : `python main.py --demo` |
| 3. Coordination | B.1–B.3, C.1–C.2 ; journal des messages, handoff, Contract Net et état partagé exportables depuis le Labo |
| 4. Interopérabilité | C.3 ; `--mcp-server` ; bouton « Tester A2A » / « Tester MCP » |
| 5. Multimodalité | D.1–D.3 ; image utilisée exportable (« Enregistrer l'image »), OCR structuré, fusion tardive |
| 6. Évaluation | Partie E : T1–T8 + comparaison mono/multi-agents |
| 7. Rapport final | F.1 ; exportable en Markdown / PDF |

**Avant remise :** remplacer l'image de démonstration par l'annexe A réelle et relancer le scénario et les
tests T4, T5 et T8 (avec Gemini ou Tesseract) ; reporter les résultats obtenus.
