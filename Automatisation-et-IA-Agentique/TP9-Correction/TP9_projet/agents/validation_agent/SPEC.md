# Validation Agent

**Responsabilité (énoncé, A.1) :** Compare les sources, repère les incohérences, vérifie les preuves et applique les règles d'escalade.

**Classe :** `ValidationAgent` — fichier `agents/validation_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | état partagé : planning structuré TP 8, horaires documentés, entrées OCR, conflits calculés |
| Sorties / livrables | tableau de fusion (late fusion) avec provenance, conflits vs divergences, champs à vérifier, décisions en attente de validation humaine |
| Outils | fonctions de comparaison ; Schedule_Checker en lecture (via Planning Agent) |
| Limites | ne tranche pas à la place du responsable ; ne modifie aucune source ; signale toute preuve manquante |
| Critère de fin | chaque élément comparé a un statut (concordant / divergent / incertain / absent) et une décision |

**Tâches acceptées :** validate

**Offre Contract Net (B.3) :** coût 2 unités, délai 1 min, compétence « comparaison de sources », capacités : escalation, fusion, validation
