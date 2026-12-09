# Supervisor Agent

**Responsabilité (énoncé, A.1) :** Reçoit la demande, identifie les sous-tâches, choisit les spécialistes, suit leur état et consolide les résultats.

**Classe :** `SupervisorAgent` — fichier `agents/supervisor_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | demande du responsable, image éventuelle, état partagé |
| Sorties / livrables | plan de sous-tâches, attributions (handoff / agent-as-a-tool / Contract Net), état des tâches, réponse consolidée, demandes d'approbation |
| Outils | bus de messages, état partagé, Contract Net, LangGraph ; aucun outil métier direct |
| Limites | n'exécute pas les tâches métier ; 2 tentatives max par tâche puis réattribution ou escalade ; aucune action sensible sans approbation |
| Critère de fin | toutes les tâches terminées, réattribuées ou escaladées, et réponse finale consolidée |

**Tâches acceptées :** décomposition, attribution, consolidation
