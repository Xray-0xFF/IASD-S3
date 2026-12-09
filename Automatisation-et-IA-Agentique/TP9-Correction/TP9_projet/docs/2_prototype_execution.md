# Livrable 2 — Prototype : exécution du scénario complet
*Kazdabi Nbark — généré le 09/12/2026 16:53*

Commande : `python main.py --demo` (console) ou `python main.py` (interface, section Multi-agents).

**Demande :** Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable.

**Planning scanné :** démonstration — **moteur OCR :** Tesseract OCR

**Orchestration :** LangGraph (StateGraph, branches parallèles) — 11 appels d'outils — 21 messages — 0.436 s

## Tâches
| Tâche | Sous-tâche | Agent | Mécanisme | Dépendances | Exécution | Statut | Tentatives | Preuves |
|---|---|---|---|---|---|---|---|---|
| T01 | Recherche dans les supports du module | Document Agent | agent-as-a-tool | — | parallèle | terminée | 1 | fiches_cours_master.md — AI Agentic (v1.0); fiches_cours_master.md — Deep Learning (v1.0); |
| T02 | Calcul des volumes horaires | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (courses); 8 appels d'outils |
| T03 | Contrôle du planning structuré | Planning & Course Agent | agent-as-a-tool | — | parallèle | terminée | 1 | base structurée du TP 8 (schedule) |
| T04 | Extraction du planning scanné | Multimodal / OCR Agent | handoff | — | parallèle | terminée | 1 | image « planning_provisoire_DEMO.png »; moteur : Tesseract OCR |
| T05 | Comparaison et arbitrage | Validation Agent | agent-as-a-tool | T01, T02, T03, T04 | après collecte | terminée | 1 | base structurée TP 8; documents (Document Agent); image/OCR (Multimodal Agent) |
| T06 | Rapport final | Reporter Agent | agent-as-a-tool | T01, T02, T03, T04, T05 | finale | terminée | 1 | état partagé; Report_Generator (TP 8) |

## Appels d'outils
| # | Agent | Outil | Arguments | OK |
|---|---|---|---|---|
| 1 | Planning & Course Agent | Schedule_Checker | `{"day": "Monday"}` | oui |
| 2 | Planning & Course Agent | Schedule_Checker | `{"day": "Tuesday"}` | oui |
| 3 | Planning & Course Agent | Course_Search | `{"course_name": "AI Agentic"}` | oui |
| 4 | Planning & Course Agent | Course_Search | `{"course_name": "Machine Learning"}` | oui |
| 5 | Planning & Course Agent | Course_Search | `{"course_name": "Deep Learning"}` | oui |
| 6 | Planning & Course Agent | Calculator | `{"operation": "multiply", "a": 6, "b": 3}` | oui |
| 7 | Planning & Course Agent | Calculator | `{"operation": "multiply", "a": 8, "b": 2}` | oui |
| 8 | Planning & Course Agent | Calculator | `{"operation": "multiply", "a": 5, "b": 3}` | oui |
| 9 | Planning & Course Agent | Calculator | `{"operation": "add", "a": 18, "b": 16}` | oui |
| 10 | Planning & Course Agent | Calculator | `{"operation": "add", "a": 34, "b": 15}` | oui |
| 11 | Reporter Agent | Report_Generator | `{"volumes": [{"course": "AI Agentic", "hours": 18, "sessions": 6, "hou…` | oui |

## Journal d'orchestration
```text
2026-12-09T16:53:03.360 supervisor_plan : 6 tâches
2026-12-09T16:53:03.365 T01 Document Agent → terminée
2026-12-09T16:53:03.367 T02 Planning & Course Agent → terminée
2026-12-09T16:53:03.366 T03 Planning & Course Agent → terminée
2026-12-09T16:53:03.787 T04 Multimodal / OCR Agent → terminée
2026-12-09T16:53:03.788 T05 Validation Agent → terminée
2026-12-09T16:53:03.789 T06 Reporter Agent → terminée
2026-12-09T16:53:03.790 consolidation
```
