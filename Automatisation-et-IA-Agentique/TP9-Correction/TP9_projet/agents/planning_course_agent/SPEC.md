# Planning & Course Agent

**Responsabilité (énoncé, A.1) :** Réutilise Course_Search, Calculator et Schedule_Checker ; calcule les volumes et contrôle les horaires.

**Classe :** `PlanningCourseAgent` — fichier `agents/planning_course_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | noms des cours, jours à contrôler, éventuellement un planning à vérifier |
| Sorties / livrables | fiches des cours, volume par cours, total, conflits par jour (trace des appels d'outils) |
| Outils | Course_Search, Calculator, Schedule_Checker via l'agent multi-outils du TP 8 (ou via MCP) |
| Limites | lecture seule des données ; ne modifie jamais le planning ; pas d'OCR ; max 15 itérations |
| Critère de fin | tous les volumes et le total calculés par Calculator, chaque jour demandé vérifié |

**Tâches acceptées :** course_info, volumes, conflicts, check_schedule

**Offre Contract Net (B.3) :** coût 2 unités, délai 1 min, compétence « Calcul et contrôle des horaires ; pas d'OCR », capacités : calculation, course_search, schedule_check
