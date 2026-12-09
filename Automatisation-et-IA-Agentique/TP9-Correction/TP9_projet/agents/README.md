# Équipe d'agents (conforme à l'énoncé, A.1)

**1 Supervisor Agent + 5 agents spécialisés** — un dossier par agent, avec son code (`agent.py`) et sa fiche de spécification (`SPEC.md`).

| Agent | Dossier | Responsabilité |
|---|---|---|
| **Supervisor Agent** | `agents/supervisor_agent/` | Reçoit la demande, identifie les sous-tâches, choisit les spécialistes, suit leur état et consolide les résultats. |
| **Document Agent** | `agents/document_agent/` | Réutilise la base documentaire du TP 7 ; retrouve les passages utiles, les sources et les versions des documents. |
| **Planning & Course Agent** | `agents/planning_course_agent/` | Réutilise Course_Search, Calculator et Schedule_Checker ; calcule les volumes et contrôle les horaires. |
| **Multimodal / OCR Agent** | `agents/multimodal_ocr_agent/` | Traite l'image du planning en annexe ; extrait les informations de texte et les structure. |
| **Validation Agent** | `agents/validation_agent/` | Compare les sources, repère les incohérences, vérifie les preuves et applique les règles d'escalade. |
| **Reporter Agent** | `agents/reporter_agent/` | Réutilise Report_Generator ; produit un bilan lisible avec résultats, sources, anomalies et décisions en attente. |

Sous-agent : **Classroom Sensor** (`agents/multimodal_ocr_agent/classroom_sensor.py`) — extension IoT de la partie D.3, rattachée au composant multimodal comme le permet l'énoncé.

`agents/base.py` : classe commune `BaseAgent` (protocole de messages, refus/échecs, propositions Contract Net).

L'infrastructure partagée (messages, état partagé, sécurité, OCR, A2A/MCP, orchestration LangGraph) est dans `mas/`.
