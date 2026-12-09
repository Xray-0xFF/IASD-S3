# Livrable 5 — Multimodalité
*Kazdabi Nbark — généré le 09/12/2026 16:53*

**Image :** planning_provisoire_DEMO.png — Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION — moteur : Tesseract OCR

## Texte brut OCR
```text
PLANNING PROVISOIRE - S3 (transmis par le groupe, non valid:
Cours Jour Debut Fin

AI Agentic Lundi 9h00 12h00

Machine Learning Lundi 13h00 15h00

Deep Learning Mardi 14h00 (sis

Document de demonstration genere par le projet TP 9 (fictif)

```

## Données structurées
```json
[
  {
    "course": "AI Agentic",
    "day": "Monday",
    "start": 9.0,
    "end": 12.0,
    "uncertain": [],
    "confidence": 1.0,
    "provenance": "image/OCR (Tesseract OCR) — Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION",
    "raw_line": "AI Agentic Lundi 9h00 12h00"
  },
  {
    "course": "Machine Learning",
    "day": "Monday",
    "start": 13.0,
    "end": 15.0,
    "uncertain": [],
    "confidence": 1.0,
    "provenance": "image/OCR (Tesseract OCR) — Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION",
    "raw_line": "Machine Learning Lundi 13h00 15h00"
  },
  {
    "course": "Deep Learning",
    "day": "Tuesday",
    "start": 14.0,
    "end": null,
    "uncertain": [
      "end"
    ],
    "confidence": 0.75,
    "provenance": "image/OCR (Tesseract OCR) — Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION",
    "raw_line": "Deep Learning Mardi 14h00 (sis"
  }
]
```

## Fusion (Late Fusion (comparaison au niveau des décisions, chaque source traitée séparément))
| Cours | Jour | TP 8 | Documents | OCR | Statut | Décision |
|---|---|---|---|---|---|---|
| AI Agentic | Monday | 9h–12h | 9h–12h | 9h–12h | concordant | aucune action |
| Machine Learning | Monday | 10h–12h | 10h–12h | 13h–15h | DIVERGENT | signaler ; validation du responsable avant toute mise à jour |
| Deep Learning | Tuesday | 14h–17h | 14h–17h | 14h–inconnu | incertain (end) | valeur illisible marquée inconnue → vérification humaine |
