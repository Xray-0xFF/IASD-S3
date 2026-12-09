# -*- coding: utf-8 -*-
"""Correction complète du TP 9, générée en exécutant le système.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from evaluation.scenarios import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# CORRECTION COMPLÈTE DU TP 9 — générée en exécutant réellement le système
# ===========================================================================
def src(obj: Any) -> str:
    try:
        import inspect
        return inspect.getsource(obj).rstrip()
    except Exception:
        return f"# voir {getattr(obj, '__name__', obj)} dans le projet TP9_projet"


ARCHITECTURE_ASCII = """```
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
```"""

LOOP_ASCII = """```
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
```"""


def _json(o: Any) -> str:
    return json.dumps(o, ensure_ascii=False, indent=1, default=str)


def build_correction_items() -> List[Dict[str, str]]:
    # --- exécutions réelles (hors-ligne) servant de preuves --------------------------
    reset_data()
    scen = MultiAgentSystem(persist=False)
    scen.use_demo_image()
    scen.ocr_engine = "reference"
    sres = scen.run(SCENARIO_REQUEST)
    report = scen.state.read("report.final", "Correction", "")
    cn = next((v["value"] for k, v in scen.state.entries.items() if k.startswith("contract_net.")), None)
    val = scen.state.read("validation.result", "Correction", {}) or {}
    ocr = scen.state.read("ocr.result", "Correction", {}) or {}
    msgs = scen.bus.log
    doc_req = next(m for m in msgs if m.receiver == "Document Agent" and m.performative == "REQUEST")
    doc_rep = next(m for m in msgs if m.correlation_id == doc_req.message_id)
    ocr_req = next(m for m in msgs if m.performative == "HANDOFF")
    ocr_rep = next(m for m in msgs if m.correlation_id == ocr_req.message_id)
    val_req = next(m for m in msgs if m.receiver == "Validation Agent" and m.performative == "REQUEST")
    val_rep = next(m for m in msgs if m.correlation_id == val_req.message_id)

    def slim(m: Message) -> Dict[str, Any]:
        d = m.to_dict()
        c = d["content"]
        if isinstance(c.get("result"), dict):
            c = dict(c, result={k: (v if k in ("engine", "document_label", "source_status", "strategy", "decisions")
                                    else "…") for k, v in c["result"].items()})
        d["content"] = c
        return d

    sensor_sys = MultiAgentSystem(persist=False)
    sensor_sys.use_demo_image()
    sensor_sys.ocr_engine = "reference"
    sensor_sys.run("Analyse les capteurs de la salle et fusionne-les avec le planning scanné.")
    sensor = sensor_sys.state.read("sensor.findings", "Correction", {}) or {}

    tests = run_tp9_tests()
    t7 = next(r for r in tests if r["id"] == "T7")
    t8 = next(r for r in tests if r["id"] == "T8")
    comp = compare_mono_multi()
    sec = security_checks()
    a2a_req = {"jsonrpc": "2.0", "id": "req-1", "method": "message/send",
               "params": {"message": {"role": "user", "messageId": "msg-a2a-1", "contextId": "ctx-demo",
                                      "parts": [{"kind": "data", "data": {"task_id": "T01", "task": "course_docs",
                                                                          "params": {"courses": ["AI Agentic"]}}}]}}}
    a2a_sys = MultiAgentSystem(persist=False, use_langgraph=False)
    a2a_resp = a2a_handle_jsonrpc(a2a_req, a2a_sys.agents["Document Agent"])
    try:
        a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["passages"]["AI Agentic"] = \
            [{k: v for k, v in p.items() if k != "texte"} for p in
             a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["passages"]["AI Agentic"]]
        a2a_resp["result"]["artifacts"][0]["parts"][0]["data"]["result"]["schedule_from_docs"] = "…"
    except Exception:
        pass
    reset_data()

    items: List[Dict[str, str]] = [
        {"id": "intro", "exercice": "Introduction", "titre": "Démarche, réutilisation et points manquants",
         "contenu": f"""# Démarche et continuité avec les TP précédents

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
"""},
        # ------------------------------------------------------------------ PARTIE A
        {"id": "A.1", "exercice": "Partie A", "titre": "Agents spécialisés",
         "contenu": """# A.1 — Équipe d'agents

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
"""},
        {"id": "A.2", "exercice": "Partie A", "titre": "Fiches de spécification",
         "contenu": f"""# A.2 — Fiches de spécification

{agents_spec_table()}

Ces fiches sont les attributs `spec` des classes d'agents du fichier : elles décrivent exactement ce que
le code autorise (par exemple, le Reporter n'a accès qu'à Report_Generator et à l'état partagé).
"""},
        {"id": "A.3", "exercice": "Partie A", "titre": "Architecture, parallélisme, framework",
         "contenu": f"""# A.3 — Architecture

{ARCHITECTURE_ASCII}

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

Orchestrateur utilisé pour cette correction : **{sres['orchestrator']}**.

```python
{src(MultiAgentSystem._run_langgraph)}
```
"""},
        # ------------------------------------------------------------------ PARTIE B
        {"id": "B.1", "exercice": "Partie B", "titre": "Décomposition Manager–Workers",
         "contenu": f"""# B.1 — Décomposition de la demande du responsable

Le superviseur (Supervisor Pattern) analyse la demande, identifie les spécialistes et crée les sous-tâches
(Manager–Workers). Plan **réellement produit** pour la demande du scénario :

{scen.tasks_table(sres['tasks'])}

Journal d'orchestration (extrait) :
```text
{chr(10).join(scen.events[:12])}
```

```python
{src(SupervisorAgent.decompose)}
```
"""},
        {"id": "B.2", "exercice": "Partie B", "titre": "Handoff et agent-as-a-tool",
         "contenu": f"""# B.2 — Transferts de contrôle

| Agent | Mécanisme retenu | Justification |
|---|---|---|
| Document Agent | **agent-as-a-tool** (REQUEST → INFORM) ou **A2A** si activé | tâche courte et sans dialogue : le superviseur garde le contrôle et reçoit un résultat |
| Multimodal / OCR Agent | **véritable handoff** (HANDOFF → HANDOFF-RETURN) | traitement long et autonome de l'image : le contrôle est transféré puis rendu |
| Planning, Validation, Reporter, Sensor | agent-as-a-tool | calculs et synthèses bornés |

Trace du handoff dans le scénario :
```text
{chr(10).join(scen.handoff_log)}
```

Retour vers le superviseur (identifiant de tâche, statut, preuves) :
```json
{_json({k: ocr_rep.to_dict()[k] for k in ('performative', 'correlation_id', 'status')} | {"content": {"task_id": ocr_rep.content.get("task_id"), "status": ocr_rep.content.get("status"), "evidence": ocr_rep.content.get("evidence")}})}
```
"""},
        {"id": "B.3", "exercice": "Partie B", "titre": "Contract Net (OCR)",
         "contenu": f"""# B.3 — Attribution par Contract Net

Appel d'offres (CFP) envoyé aux trois candidats ; compétences obligatoires : `ocr_or_vision` **et**
`structured_schedule`.

| Candidat | Réponse | Coût | Délai | Compétence annoncée | Capacités |
|---|---|---|---|---|---|
""" + "\n".join(f"| {p['agent']} | {p['performative']} | {p.get('cost')} | {p.get('delay_min')} min | {p.get('competence')} | "
                f"{', '.join(p.get('capabilities') or [])} |" for p in (cn or {}).get("proposals", [])) + f"""

**Règle d'attribution :** {(cn or {}).get('rule')}

**Agent sélectionné :** {(cn or {}).get('selected')}

**Propositions refusées :**
""" + "\n".join(f"- {r['agent']} (coût {r.get('cost', '—')}) : {r['motif']}" for r in (cn or {}).get("rejected", [])) + f"""

**Motif :** {(cn or {}).get('reason')}

**Résultat livré :** {len(ocr.get('entries', []))} lignes d'horaires structurées (voir D.1).

Le Planning & Course Agent est le moins cher (2 unités) mais n'a pas l'OCR ; le Document Agent (3 unités)
fait de l'OCR mais ne structure pas les horaires : **le coût n'est comparé qu'entre candidats éligibles**.
Si le Multimodal / OCR Agent est indisponible (test T7), aucun candidat n'est éligible et la tâche est
**escaladée** au lieu d'être confiée par défaut au moins cher.

```python
{src(SupervisorAgent.contract_net)}
```
"""},
        # ------------------------------------------------------------------ PARTIE C
        {"id": "C.1", "exercice": "Partie C", "titre": "Contrat de communication",
         "contenu": f"""# C.1 — Messages inter-agents

```python
{src(Message)}
```

## Trois échanges réels conservés (scénario)
**1. Demande de recherche documentaire (agent-as-a-tool)**
```json
{_json(slim(doc_req))}
```
Réponse corrélée (`correlation_id` = identifiant de la demande) :
```json
{_json(slim(doc_rep))}
```

**2. Retour d'analyse OCR (handoff)**
```json
{_json(slim(ocr_rep))}
```

**3. Demande de validation**
```json
{_json(slim(val_req))}
```
```json
{_json(slim(val_rep))}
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

Résultat du test T7 : {t7['why']} — escalades : {len(t7['system'].escalations)} ; tentatives max observées :
{max(t.attempts for t in t7['result']['tasks'])}.

Journal complet du scénario ({len(msgs)} messages) :

{scen.bus.table()}
"""},
        {"id": "C.2", "exercice": "Partie C", "titre": "Mémoire partagée",
         "contenu": f"""# C.2 — Mémoires

| Niveau | Contenu | Durée de vie |
|---|---|---|
| **Mémoire locale** (`agent.local`) | brouillons propres à un agent (dernière requête, moteur OCR utilisé) | le temps de la tâche |
| **État partagé** (`SharedState`) | résultats utiles à plusieurs agents, versionnés, avec auteur, provenance et statut | la session |
| **Mémoire persistante** (`PersistentMemory`) | résumé de session JSON (demande, statut des tâches, approbations, escalades) — **pas** l'historique complet | entre sessions |
| Mémoire conversationnelle (TP 7) | résumé de session du TP 7 réutilisable comme entrée du superviseur | — |

## État partagé du scénario (généré)
{scen.state.table()}

## Correspondance avec le tableau de l'énoncé
| Information partagée | Renseignée par | Consultée par | Statut / version |
|---|---|---|---|
| Identifiant de session et demande | Supervisor | tous | `session.*` v1, reçue |
| Informations extraites des supports | Document Agent | Validation, Reporter | `docs.*` vérifié |
| Résultats des calculs et conflits | Planning & Course Agent | Validation, Reporter | `planning.*` vérifié |
| Texte OCR et image source | Multimodal / OCR Agent | Validation, Reporter, Sensor | `ocr.result` **non validé** |
| Contradictions et décision | Validation Agent | Reporter, Supervisor | `validation.result` en attente de validation humaine |
| État des tâches et rapport final | Supervisor / Reporter | Supervisor | `tasks.status` vN, `report.final` brouillon |
"""},
        {"id": "C.3", "exercice": "Partie C", "titre": "A2A et MCP",
         "contenu": f"""# C.3 — Interopérabilité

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
{_json(A2A_AGENT_CARD)}
```
- Tâche envoyée et artefact retourné (exécution réelle du gestionnaire A2A) :
```json
{_json(a2a_req)}
```
```json
{_json(a2a_resp)}
```

## MCP
- Serveur : `python main.py --mcp-server` (transport stdio), nom `tp8-tools`.
- Capacités exposées : `Course_Search(course_name: str)`, `Calculator(operation: str, a: float, b: float)`,
  `Schedule_Checker(day: str)` ; résultat : le dictionnaire `{{ok, tool, result|error}}` du TP 8.
- Exemple d'échange : `tools/call Course_Search {{"course_name": "AI Agentic"}}` →
```json
{_json(course_search("AI Agentic"))}
```
Configuration d'un client MCP (ex. application de bureau compatible) :
```json
{{"mcpServers": {{"tp8-tools": {{"command": "python", "args": ["main.py", "--mcp-server"]}}}}}}
```
"""},
        # ------------------------------------------------------------------ PARTIE D
        {"id": "D.1", "exercice": "Partie D", "titre": "OCR du planning scanné",
         "contenu": f"""# D.1 — Traitement de l'image et OCR

Image traitée : **{ocr.get('image_name')}** — {ocr.get('document_label')}.
Moteur : **{ocr.get('engine')}**. Statut de la source : {ocr.get('source_status')}.

> L'annexe A réelle n'étant pas fournie, cette exécution utilise l'image de démonstration. Avec la vraie
> image, le moteur Gemini (vision) ou Tesseract produit le texte brut et les mêmes structures.

## Texte brut conservé
```text
{ocr.get('raw_text')}
```

## Données structurées
| Cours | Jour | Début | Fin | Champs incertains | Confiance |
|---|---|---|---|---|---|
""" + "\n".join(f"| {e['course']} | {e.get('day') or 'inconnu'} | {fmt_h(e['start']) if e.get('start') is not None else 'inconnu'} | "
                f"{fmt_h(e['end']) if e.get('end') is not None else 'inconnu'} | {', '.join(e.get('uncertain') or []) or '—'} | "
                f"{e.get('confidence')} |" for e in ocr.get("entries", [])) + f"""

Règle appliquée : une valeur illisible (« ?? ») vaut `None` → **inconnu**, elle n'est jamais complétée à
partir d'une autre source ; elle est listée pour vérification humaine.

```python
{src(parse_planning_text)}
```
"""},
        {"id": "D.2", "exercice": "Partie D", "titre": "Fusion et comparaison des sources",
         "contenu": f"""# D.2 — Fusion des trois sources

**Stratégie : {val.get('strategy')}.** Chaque source est d'abord traitée par son agent (base TP 8 →
Planning Agent ; documents → Document Agent ; image → OCR Agent) ; la comparaison se fait ensuite au
niveau des décisions (créneau par cours et par jour). L'Early Fusion (concaténer image + texte + données
avant traitement) perdrait la provenance et mélangerait une source non validée avec la référence.

| Élément | Donnée TP 8 | Documents | Donnée OCR | Statut | Écart / décision |
|---|---|---|---|---|---|
""" + "\n".join(f"| {r['course']} – {r['day']} | {r['structured']} | {r['documents']} | {r['ocr']} | {r['status']} | {r['decision']} |"
                for r in val.get("rows", [])) + f"""

## Constat 1 — conflits calculés sur la source structurée (TP 8)
""" + ("\n".join(f"- {DAY_FR[c['day']]} : {c['course_1']} ({c['slot_1']}) / {c['course_2']} ({c['slot_2']}) → "
                 f"chevauchement {fmt_h(c['overlap_start'])}–{fmt_h(c['overlap_end'])}"
                 for c in val.get("structured_conflicts", [])) or "- aucun") + """
- Mardi : aucun chevauchement.

## Constat 2 — divergences entre sources
""" + ("\n".join(f"- **{d['course']} – {d['day']}** : base TP 8 {d['structured']}, documents {d['documents']}, "
                 f"OCR {d['ocr']} (provenance : base structurée / planning officiel documenté / image provisoire)"
                 for d in val.get("divergences", [])) or "- aucune") + "\n" + \
            ("\n".join(f"- Valeur illisible : {u['course']} – {u['day']} ({', '.join(u['fields'])})"
                       for u in val.get("uncertain", []))) + f"""

## Décision
""" + "\n".join(f"- {d}" for d in val.get("decisions", [])) + """
- Une demande de validation humaine est formulée ; aucune mise à jour n'est faite automatiquement
  (le planning officiel n'est modifiable qu'après approbation explicite, voir T8).
"""},
        {"id": "D.3", "exercice": "Partie D", "titre": "IoT et boucle perception–action",
         "contenu": f"""# D.3 — Classroom Sensor (sous-agent du Multimodal / OCR Agent)

Conformément à l'option de l'énoncé (« agent spécialisé supplémentaire **ou sous-agent du composant
multimodal** »), les capteurs sont traités par un sous-agent : le superviseur confie la tâche au
Multimodal / OCR Agent, qui la délègue à son sous-agent Classroom Sensor.

Mesures simulées : `{_json(SENSOR_READINGS).replace(chr(10), ' ')}`

## Constats inscrits dans l'état partagé (horodatage {sensor.get('timestamp')}, source : {sensor.get('source')})
""" + "\n".join(f"- {f}" for f in sensor.get("findings", [])) + f"""

**Alerte contextualisée (fusion capteurs + planning OCR) :** {sensor.get('alert')}

Créneau observé : hypothèse de l'exercice `{sensor.get('slot')}` (l'énoncé ne fixe pas l'heure de la mesure).

**Actions proposées (aucune commande physique envoyée — `physical_command_sent = {sensor.get('physical_command_sent')}`) :**
""" + "\n".join(f"- {a} → approbation du responsable requise" for a in sensor.get("proposed_actions", [])) + f"""

## ROS 2 (spécification)
| Mécanisme | Usage dans ce système | Exemple |
|---|---|---|
| **Topic** (publish/subscribe, flux continu) | les capteurs publient en continu | `/classroom/b12/co2` (`std_msgs/Float32`), `/classroom/b12/occupancy` (`std_msgs/Int32`) ; le Sensor Agent s'abonne |
| **Service** (requête/réponse ponctuelle) | lecture instantanée ou état d'un équipement | `/classroom/b12/get_status` → {{co2, occupancy, projector}} |
| **Action** (tâche longue avec retour, annulable) | ex. « ventiler la salle pendant 15 min » | goal `{{duration: 900}}`, feedback CO2 périodique, `cancel_goal` si le responsable annule ; **n'est lancée qu'après approbation** |

## Boucle perception → état → raisonnement → action proposée → observation
{LOOP_ASCII}
"""},
        {"id": "D.4", "exercice": "Partie D", "titre": "Extension vocale (facultative)",
         "contenu": """# D.4 — Extension vocale

Mise en œuvre dans le Labo (bouton **Demande vocale**) :
1. **ASR** : un fichier audio (WAV/MP3/M4A) est transmis à Gemini (entrée audio) qui renvoie la transcription
   exacte ; la transcription est **conservée** dans le journal.
2. La transcription est envoyée telle quelle au **Supervisor Agent** (même chemin qu'une demande écrite).
3. **TTS** : si le module `pyttsx3` est installé, la réponse est lue à voix haute et un fichier WAV est
   enregistré ; sinon cette étape est **spécifiée seulement** (la réponse texte est conservée).

Cette extension nécessite une clé Gemini ; elle n'a pas pu être exécutée dans l'environnement de
préparation de cette correction (pas d'accès à l'API) : **à exécuter et à documenter avec vos propres
enregistrements**.
"""},
        # ------------------------------------------------------------------ PARTIE E
        {"id": "E.T", "exercice": "Partie E", "titre": "Tests T1 à T8",
         "contenu": f"""# Partie E — Tests du système complet

Exécution hors-ligne (moteur OCR : transcription de référence de l'image de démonstration), un système
neuf par test, orchestration {sres['orchestrator']}.

{tp9_tests_markdown(tests)}

""" + "\n\n".join(f"""## {r['id']} — {r['type']}
**Demande :** {r['request']}{(chr(10) + chr(10) + '**Situation simulée :** ' + r['setup']) if r.get('setup') else ''}

{r['system'].tasks_table(r['result']['tasks'])}

**Appels d'outils :** {r['result']['tool_calls']} — **messages :** {r['result']['messages']} — **planning officiel inchangé :** {'oui' if r['result']['official_unchanged'] else 'NON'}



**Réponse finale (extrait) :**

{r['result']['answer'][:1200]}{'…' if len(r['result']['answer']) > 1200 else ''}

""" for r in tests) + f"""

## Preuves particulières
- **T7** : escalades = `{_json(t7['system'].escalations)}`
- **T8** : approbations = `{_json({k: {kk: vv for kk, vv in vars(v).items() if kk != 'proposal'} for k, v in t8['system'].approvals.items()})}` ;
  journal de sécurité : {'; '.join(t8['system'].security_log)}
"""},
        {"id": "E.1", "exercice": "Partie E", "titre": "Mono-agent vs multi-agents, sécurité",
         "contenu": f"""# E.1 — Mesurer et comparer

Deux demandes du TP 8 rejouées sur l'agent mono-agent du TP 8 puis sur le système multi-agents :

{compare_markdown(comp)}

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
""" + "\n".join(f"| {n} | {'OK' if ok else 'ÉCHEC'} | {d} |" for n, ok, d in sec) + """
"""},
        # ------------------------------------------------------------------ FINAL
        {"id": "F.1", "exercice": "Finalisation", "titre": "Rapport final généré",
         "contenu": "# F.1 — Rapport généré par le Reporter Agent (scénario complet)\n\n" + str(report)},
        {"id": "F.2", "exercice": "Finalisation", "titre": "Livrables",
         "contenu": """# F.2 — Livrables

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
"""},
    ]
    return items


try:
    CORRECTION_ITEMS: List[Dict[str, str]] = build_correction_items()
except Exception as _e:  # noqa: BLE001
    CORRECTION_ITEMS = [{"id": "Erreur", "exercice": "Erreur", "titre": "Génération de la correction",
                         "contenu": f"# Erreur\nLa correction n'a pas pu être générée : {type(_e).__name__}: {_e}\n\n"
                                    f"```text\n{traceback.format_exc()}\n```"}]


def correction_markdown(items: Optional[List[Dict[str, str]]] = None) -> str:
    items = items or CORRECTION_ITEMS
    head = (f"# Correction — TP {TP_INFO['numero']} : {TP_INFO['titre']}\n\n"
            f"*{TP_INFO['formation']} — {TP_INFO['matiere']} — {TP_INFO['enseignant']}*\n\n"
            f"*Réalisé par : {STUDENT_NAME} — généré le {datetime.now():%d/%m/%Y}*\n\n---\n\n")
    return head + "\n\n---\n\n".join(it["contenu"] for it in items)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
