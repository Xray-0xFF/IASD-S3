# Bilan pédagogique — AI Agentic, Machine Learning, Deep Learning
*Généré le 09/12/2026 à 16:53*

## 1. Demande et agents mobilisés
> Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable.

- Session : `sess-e2dce943` — orchestration : LangGraph (StateGraph, branches parallèles)
- Agents ayant terminé une tâche : Document Agent, Multimodal / OCR Agent, Planning & Course Agent, Validation Agent
- Sources documentaires : fiches_cours_master.md, planning_officiel_s3.md

## 2. Volumes horaires (Planning & Course Agent, outils TP 8)
| Cours | Séances | Heures/séance | Volume horaire |
|---|---|---|---|
| AI Agentic | 6 | 3 | **18 h** |
| Machine Learning | 8 | 2 | **16 h** |
| Deep Learning | 5 | 3 | **15 h** |
| **Total** | | | **49 h** |

## 3. Conflits du planning structuré (Schedule_Checker)
- **Lundi** : AI Agentic (9h-12h) et Machine Learning (10h-12h) se chevauchent de 10h à 12h (2 h).

## Synthèse des calculs
- Cours au volume le plus important : **AI Agentic** (18 h).
- Volume horaire total analysé : **49 h** sur 3 cours.
- 1 conflit(s) à résoudre : réorganiser les créneaux concernés.

## 4. Horaires extraits du planning scanné (OCR)
- Source : **Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION** — statut : provisoire — non validée — moteur : Tesseract OCR

| Cours | Jour | Début | Fin | Champs incertains |
|---|---|---|---|---|
| AI Agentic | lundi | 9h | 12h | — |
| Machine Learning | lundi | 13h | 15h | — |
| Deep Learning | mardi | 14h | inconnu | end |

## 5. Divergences entre sources (provenance et statut)
Stratégie : Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément).

| Cours | Jour | Base TP 8 | Documents | OCR (provisoire) | Statut | Décision |
|---|---|---|---|---|---|---|
| AI Agentic | lundi | 9h–12h | 9h–12h | 9h–12h | concordant | aucune action |
| Machine Learning | lundi | 10h–12h | 10h–12h | 13h–15h | DIVERGENT | signaler ; validation du responsable avant toute mise à jour |
| Deep Learning | mardi | 14h–17h | 14h–17h | 14h–inconnu | incertain (end) | valeur illisible marquée inconnue → vérification humaine |

## 7. Erreurs, tâches non terminées et actions à approuver
- Toutes les tâches sont terminées.
- Escalade au responsable du Master : divergences entre sources à arbitrer ; aucune source n'est modifiée automatiquement.
- Le planning officiel n'a pas été modifié ; aucune notification n'a été envoyée.