# Reporter Agent

**Responsabilité (énoncé, A.1) :** Réutilise Report_Generator ; produit un bilan lisible avec résultats, sources, anomalies et décisions en attente.

**Classe :** `ReporterAgent` — fichier `agents/reporter_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | résultats validés de l'état partagé (volumes, conflits, OCR, divergences, erreurs, approbations) |
| Sorties / livrables | rapport Markdown structuré (F.1) |
| Outils | Report_Generator du TP 8 |
| Limites | n'ajoute aucune donnée absente de l'état partagé ; n'envoie pas le rapport (approbation requise) |
| Critère de fin | rapport contenant les 6 rubriques de F.1 |

**Tâches acceptées :** report

**Offre Contract Net (B.3) :** coût 1 unités, délai 1 min, compétence « rédaction de rapports », capacités : reporting
