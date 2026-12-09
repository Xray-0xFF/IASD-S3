# Document Agent

**Responsabilité (énoncé, A.1) :** Réutilise la base documentaire du TP 7 ; retrouve les passages utiles, les sources et les versions des documents.

**Classe :** `DocumentAgent` — fichier `agents/document_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | question ou liste de cours, documents de la base (TP 7 + TP 9 + documents importés) |
| Sorties / livrables | passages pertinents avec document, section, version, statut ; horaires cités dans les documents ; mention « absent » si rien n'est trouvé |
| Outils | KnowledgeBase.search du TP 7 (recherche pondérée IDF) ; AgentTP7 (Gemini) si une clé est configurée |
| Limites | lecture seule ; n'invente rien ; ignore les versions obsolètes ; pas de calcul |
| Critère de fin | chaque cours ou question a au moins un passage sourcé, ou est explicitement marqué absent |

**Tâches acceptées :** course_docs, search

**Offre Contract Net (B.3) :** coût 3 unités, délai 2 min, compétence « OCR et extraction de texte – bonne », capacités : document_search, ocr_or_vision
