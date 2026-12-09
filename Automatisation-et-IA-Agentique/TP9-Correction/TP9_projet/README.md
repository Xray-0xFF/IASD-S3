# Mini-projet TP 9 — Extension de l'assistant pédagogique en système multi-agents

**Masters S3 M2I – AI&DB · Automation & Agentic AI · Prof. Imane Lahbari**
**Réalisé par : Kazdabi Nbark**

Système multi-agents qui prépare le bilan pédagogique des cours *AI Agentic*, *Machine Learning* et
*Deep Learning*. Il réutilise l'assistant du TP 7 (base documentaire, prompt, règles d'escalade) et
les outils du TP 8 (Course_Search, Calculator, Schedule_Checker, Report_Generator). Un **Supervisor
Agent** coordonne **exactement les agents définis par l'énoncé (A.1)**. L'équipe compte 1 superviseur et
5 spécialistes : Document, Planning & Course, Multimodal / OCR, Validation et Reporter. Chacun a son
propre dossier dans `agents/`, avec son code et sa fiche de spécification. Le système dispose aussi de :
- l'orchestration **LangGraph** et l'attribution par **Contract Net** ;
- un **état partagé** et l'échange de messages entre agents ;
- l'interopérabilité **A2A** et **MCP** ;
- l'**OCR** du planning scanné et des **capteurs IoT** simulés ;
- une **validation humaine** obligatoire avant toute action sensible.

---

## 1. Installation

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate      macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```
- Python 3.10 ou plus récent est requis.
- Sous Linux, installez Tkinter : `sudo apt install python3-tk`.
- Tesseract est facultatif : il permet l'OCR sans connexion Internet. Pour l'installer : `sudo apt install tesseract-ocr tesseract-ocr-fra`, `brew install tesseract`, ou l'installateur Windows.

## 2. Lancement

| Commande | Effet |
|---|---|
| `python main.py` | Interface graphique (tableau de bord, énoncé, correction, **Multi-agents**, chatbot, documents, paramètres) |
| `python main.py --demo` | Scénario complet du responsable du Master, en console |
| `python main.py --docs` | Génère les 7 livrables (F.2) dans `docs/` en exécutant le système |
| `python main.py --selftest` | Vérifications automatiques (TP 7, TP 8, T1–T8, sécurité, A2A, MCP, OCR, exports) |
| `python main.py --mcp-server` | Serveur MCP (stdio) qui expose Course_Search, Calculator et Schedule_Checker |
| `python -m unittest discover -s tests -v` | Tests unitaires |

**Clé Gemini.** Saisissez-la dans l'application (*Paramètres Gemini*) ou définissez la variable
d'environnement `GEMINI_API_KEY`. Aucune clé n'est écrite dans le code. Gemini sert à l'OCR par
vision, au chatbot et à la demande vocale. **Tout le reste fonctionne sans clé.**

## 3. Annexe A (planning scanné)

L'annexe A, page 8 de l'énoncé, **n'était pas incluse dans le PDF fourni**. Pour l'utiliser :
1. Déposez l'image dans `data/annexe_A/`, par exemple `annexe_A.png` (formats acceptés : PNG, JPG ou PDF).
2. Relancez `python main.py --docs` ou le scénario. L'image est utilisée automatiquement et lue par Gemini ou Tesseract.

Tant qu'aucune image n'est déposée, le système utilise `data/planning_provisoire_DEMO.png`. C'est une image
**de démonstration fictive**, signalée comme telle partout dans le projet.

## 4. Arborescence

```
TP9_projet/
├── main.py                    point d'entrée (GUI, --demo, --docs, --selftest, --mcp-server)
├── config.py                  configuration, chemins, métadonnées et énoncé
├── requirements.txt · README.md · PROJECT_LAYERS.txt
├── data/
│   ├── courses.json · schedule.json          données de l'énoncé du TP 8
│   ├── documents/tp7/ · documents/tp9/       documents du module (démonstration) + index.json
│   ├── planning_provisoire_DEMO.png          image de démonstration (fictive)
│   └── annexe_A/                             ← déposer ici la vraie annexe A
├── core/          text_utils.py, gemini_service.py         (configuration du LLM — TP 6/7)
├── tp7/           content.py, knowledge_base.py, assistant.py   (assistant pédagogique — TP 7)
├── tp8/           data, tools, catalog, decision, agent, evaluation, gemini_agent   (TP 8)
├── agents/                    ÉQUIPE DE L'ÉNONCÉ (A.1) — un dossier par agent : agent.py + SPEC.md
│   ├── base.py                    classe commune BaseAgent (messages, refus, offres Contract Net)
│   ├── supervisor_agent/          Supervisor Agent : décomposition, Contract Net, handoff, reprise / escalade
│   ├── document_agent/            Document Agent : base documentaire du TP 7
│   ├── planning_course_agent/     Planning & Course Agent : Course_Search, Calculator, Schedule_Checker (TP 8)
│   ├── multimodal_ocr_agent/      Multimodal / OCR Agent (+ sous-agent classroom_sensor.py, D.3)
│   ├── validation_agent/          Validation Agent : fusion tardive, preuves, escalade
│   └── reporter_agent/            Reporter Agent : Report_Generator (TP 8)
├── mas/                       infrastructure partagée du système multi-agents
│   ├── messages.py      contrat de communication (C.1)
│   ├── memory.py        état partagé + mémoire persistante (C.2)
│   ├── security.py      planning officiel protégé, approbations humaines
│   ├── ocr.py           planning scanné, OCR, analyse de planning (D.1)
│   ├── interop/         a2a.py, mcp_tools.py (C.3)
│   └── system.py        assemblage de l'équipe et orchestration LangGraph (A.3)
├── evaluation/    scenarios.py    tests T1–T8, comparaison mono/multi, sécurité (E)
├── correction/    tp9.py          correction complète, générée en exécutant le système
├── reporting/     exports.py (TXT/MD/PDF/ZIP), deliverables.py (livrables F.2)
├── services/      config_store, documents, chat, generic_correction
├── ui/            widgets.py, app_window.py, pages/ (une page par section)
├── tests/         test_tp8_tools.py, test_tp9_system.py
└── docs/          livrables générés par `python main.py --docs`
```

### Organisation du code en couches
Chaque module importe le précédent (`from <couche précédente> import *`) dans l'ordre de
`PROJECT_LAYERS.txt` : `config` → `tp8` → `tp7` → `core` → `mas` → `evaluation` → `correction` →
`services` → `reporting` → `ui` → `main`, avec `agents/` entre `mas/` (infrastructure) et l'orchestration
(`mas/system.py`). Une couche ne voit que les couches inférieures. Cela évite
les imports circulaires et rend la dépendance aux TP précédents explicite : `mas` s'appuie sur `tp7` et `tp8`.

## 5. Livrables (F.2) → fichiers

| Livrable | Où le trouver |
|---|---|
| 1. Architecture | `docs/1_architecture.md` · `agents/` (un dossier et une fiche SPEC.md par agent) · correction A.1–A.3 |
| 2. Prototype | `python main.py` (section Multi-agents) · `docs/2_prototype_execution.md` |
| 3. Coordination | `docs/3_coordination.md`, `docs/3_messages.json`, `docs/3_etat_partage.json` |
| 4. Interopérabilité | `docs/4_interoperabilite.md` · `mas/interop/` · `python main.py --mcp-server` |
| 5. Multimodalité | `docs/5_multimodalite.md`, `docs/5_image_utilisee.png` · `mas/ocr.py` |
| 6. Évaluation | `docs/6_evaluation.md` (T1–T8, mono vs multi, sécurité) · `tests/` |
| 7. Rapport final | `docs/7_rapport_final.md` / `.pdf` |
| Correction complète | `docs/correction_TP9.md` / `.pdf` · section *Correction* de l'application |

## 6. Ce qui est exécuté et ce qui est seulement spécifié
- **Exécuté** :
  - les agents et l'orchestration LangGraph, en parallèle ;
  - le Contract Net, les messages et l'état partagé ;
  - le serveur et le client MCP ;
  - A2A en local (HTTP) ;
  - l'OCR (Gemini ou Tesseract) ;
  - les tests T1–T8 et la validation humaine.
- **Spécifié seulement** :
  - A2A entre machines (authentification, streaming) ;
  - Topics, Services et Actions ROS 2 ;
  - la synthèse vocale (TTS) si `pyttsx3` n'est pas installé.
- **Données fictives** : les documents de `data/documents/`, l'image de démonstration et les mesures des capteurs.
  Remplacez-les par les documents officiels du module.
