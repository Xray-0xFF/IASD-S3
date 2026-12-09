# Livrable 1 — Architecture
*Kazdabi Nbark — généré le 09/12/2026 16:53*

## Schéma global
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

## Organisation
Hiérarchique centralisée : un Supervisor Agent (manager) coordonne des agents spécialisés (workers) qui communiquent uniquement via le superviseur et l'état partagé. Orchestration : LangGraph (repli : orchestrateur intégré).

## Fiches des agents
| Agent | Entrées principales | Sorties / livrables | Outils | Limites | Critère de fin |
|---|---|---|---|---|---|
| **Supervisor Agent** | demande du responsable, image éventuelle, état partagé | plan de sous-tâches, attributions (handoff / agent-as-a-tool / Contract Net), état des tâches, réponse consolidée, demandes d'approbation | bus de messages, état partagé, Contract Net, LangGraph ; aucun outil métier direct | n'exécute pas les tâches métier ; 2 tentatives max par tâche puis réattribution ou escalade ; aucune action sensible sans approbation | toutes les tâches terminées, réattribuées ou escaladées, et réponse finale consolidée |
| **Document Agent** | question ou liste de cours, documents de la base (TP 7 + TP 9 + documents importés) | passages pertinents avec document, section, version, statut ; horaires cités dans les documents ; mention « absent » si rien n'est trouvé | KnowledgeBase.search du TP 7 (recherche pondérée IDF) ; AgentTP7 (Gemini) si une clé est configurée | lecture seule ; n'invente rien ; ignore les versions obsolètes ; pas de calcul | chaque cours ou question a au moins un passage sourcé, ou est explicitement marqué absent |
| **Planning & Course Agent** | noms des cours, jours à contrôler, éventuellement un planning à vérifier | fiches des cours, volume par cours, total, conflits par jour (trace des appels d'outils) | Course_Search, Calculator, Schedule_Checker via l'agent multi-outils du TP 8 (ou via MCP) | lecture seule des données ; ne modifie jamais le planning ; pas d'OCR ; max 15 itérations | tous les volumes et le total calculés par Calculator, chaque jour demandé vérifié |
| **Multimodal / OCR Agent** | image (PNG/JPG) ou PDF scanné du planning, nature de la source | texte brut OCR, entrées structurées (cours, jour, début, fin), champs incertains, moteur utilisé | Gemini (vision) si clé ; sinon Tesseract si installé ; sinon transcription humaine / de référence ; sous-agent Classroom Sensor (capteurs de salle, D.3) | ne complète jamais une valeur illisible ; marque la source « non validée » ; ne modifie rien ; aucune commande physique | texte brut conservé + chaque ligne structurée ou marquée incertaine |
| **Validation Agent** | état partagé : planning structuré TP 8, horaires documentés, entrées OCR, conflits calculés | tableau de fusion (late fusion) avec provenance, conflits vs divergences, champs à vérifier, décisions en attente de validation humaine | fonctions de comparaison ; Schedule_Checker en lecture (via Planning Agent) | ne tranche pas à la place du responsable ; ne modifie aucune source ; signale toute preuve manquante | chaque élément comparé a un statut (concordant / divergent / incertain / absent) et une décision |
| **Reporter Agent** | résultats validés de l'état partagé (volumes, conflits, OCR, divergences, erreurs, approbations) | rapport Markdown structuré (F.1) | Report_Generator du TP 8 | n'ajoute aucune donnée absente de l'état partagé ; n'envoie pas le rapport (approbation requise) | rapport contenant les 6 rubriques de F.1 |
| ↳ *Classroom Sensor (sous-agent du Multimodal / OCR Agent, D.3)* | mesures simulées (occupation, capacité, CO2, bruit, projecteur), créneau observé, planning OCR | constats horodatés avec source, alerte contextualisée, actions PROPOSÉES (jamais exécutées) | lecture des capteurs simulés ; Topic / Service / Action ROS 2 (spécifiés) | aucune commande physique ; toute action est soumise au responsable | chaque mesure analysée (ou marquée « seuil non fourni ») et constat inscrit dans l'état partagé |

## Correspondance code ↔ agents
| Agent (énoncé A.1) | Dossier |
|---|---|
| Supervisor Agent | `agents/supervisor_agent/` |
| Document Agent | `agents/document_agent/` |
| Planning & Course Agent | `agents/planning_course_agent/` |
| Multimodal / OCR Agent | `agents/multimodal_ocr_agent/` |
| Validation Agent | `agents/validation_agent/` |
| Reporter Agent | `agents/reporter_agent/` |
| ↳ sous-agent Classroom Sensor (D.3) | `agents/multimodal_ocr_agent/classroom_sensor.py` |
| Orchestration (LangGraph) | `mas/system.py` |
