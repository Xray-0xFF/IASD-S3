# Livrable 3 — Coordination
*Kazdabi Nbark — généré le 09/12/2026 16:53*

## Messages inter-agents
| Message ID | Émetteur → Destinataire | Performative | Corrélation | Contenu | Statut |
|---|---|---|---|---|---|
| msg-54a62b0fc2 | Supervisor Agent → Document Agent | REQUEST | — | {"task_id": "T01", "task": "course_docs", "params": {"courses": ["AI Agentic", "Machine Learning", "Deep Learn… | sent |
| msg-275891d885 | Document Agent → Supervisor Agent | INFORM | msg-54a62b0fc2 | {"task_id": "T01", "status": "terminée", "result": {"passages": {"AI Agentic": [{"doc": "fiches_cours_master.m… | ok |
| msg-030bde5fcb | Supervisor Agent → Planning & Course Agent | REQUEST | — | {"task_id": "T03", "task": "conflicts", "params": {"days": ["Monday", "Tuesday"]}, "expected_output": "JSON (r… | sent |
| msg-e54445a0db | Planning & Course Agent → Supervisor Agent | INFORM | msg-030bde5fcb | {"task_id": "T03", "status": "terminée", "result": {"by_day": {"Monday": {"day": "Monday", "sessions": [{"cour… | ok |
| msg-2bdff3042f | Supervisor Agent → Planning & Course Agent | REQUEST | — | {"task_id": "T02", "task": "volumes", "params": {}, "expected_output": "JSON (result + evidence)", "context": … | sent |
| msg-4e3278be50 | Planning & Course Agent → Supervisor Agent | INFORM | msg-2bdff3042f | {"task_id": "T02", "status": "terminée", "result": {"hours": {"AI Agentic": 18, "Machine Learning": 16, "Deep … | ok |
| msg-7825843fce | Supervisor Agent → Document Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-e32c77a3dc | Document Agent → Supervisor Agent | PROPOSE | msg-7825843fce | {"task_id": "T04", "cost": 3, "delay_min": 2, "competence": "OCR et extraction de texte – bonne", "competence_… | ok |
| msg-0bd624b4d3 | Supervisor Agent → Multimodal / OCR Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-b1441b0cba | Multimodal / OCR Agent → Supervisor Agent | PROPOSE | msg-0bd624b4d3 | {"task_id": "T04", "cost": 5, "delay_min": 2, "competence": "OCR, analyse d'image et structuration – très bonn… | ok |
| msg-e1039bc178 | Supervisor Agent → Planning & Course Agent | CFP | — | {"task_id": "T04", "task": "extract_schedule_from_image", "required_capabilities": ["ocr_or_vision", "structur… | sent |
| msg-565e3622ce | Planning & Course Agent → Supervisor Agent | PROPOSE | msg-e1039bc178 | {"task_id": "T04", "cost": 2, "delay_min": 1, "competence": "Calcul et contrôle des horaires ; pas d'OCR", "co… | ok |
| msg-e778b9cdc3 | Supervisor Agent → Document Agent | REJECT-PROPOSAL | msg-e32c77a3dc | {"task_id": "T04", "motif": "compétence obligatoire manquante : structured_schedule"} | sent |
| msg-99cce5ea1d | Supervisor Agent → Multimodal / OCR Agent | ACCEPT-PROPOSAL | msg-b1441b0cba | {"task_id": "T04", "motif": "meilleure offre éligible"} | sent |
| msg-8a404f9121 | Supervisor Agent → Planning & Course Agent | REJECT-PROPOSAL | msg-565e3622ce | {"task_id": "T04", "motif": "compétence obligatoire manquante : ocr_or_vision, structured_schedule"} | sent |
| msg-58acfe2a79 | Supervisor Agent → Multimodal / OCR Agent | HANDOFF | — | {"task_id": "T04", "task": "extract_schedule_from_image", "params": {}, "expected_output": "JSON (result + evi… | sent |
| msg-8a02aa8c0e | Multimodal / OCR Agent → Supervisor Agent | HANDOFF-RETURN | msg-58acfe2a79 | {"task_id": "T04", "status": "terminée", "result": {"engine": "Tesseract OCR", "raw_text": "PLANNING PROVISOIR… | ok |
| msg-9da9539ad8 | Supervisor Agent → Validation Agent | REQUEST | — | {"task_id": "T05", "task": "validate", "params": {}, "expected_output": "JSON (result + evidence)", "context":… | sent |
| msg-0b98c3448b | Validation Agent → Supervisor Agent | INFORM | msg-9da9539ad8 | {"task_id": "T05", "status": "terminée", "result": {"strategy": "Late Fusion (comparaison au niveau des décisi… | ok |
| msg-0a140ea7d3 | Supervisor Agent → Reporter Agent | REQUEST | — | {"task_id": "T06", "task": "report", "params": {}, "expected_output": "JSON (result + evidence)", "context": "… | sent |
| msg-effee30b49 | Reporter Agent → Supervisor Agent | INFORM | msg-0a140ea7d3 | {"task_id": "T06", "status": "terminée", "result": "# Bilan pédagogique — AI Agentic, Machine Learning, Deep L… | ok |

## Handoff
```text
2026-12-09T16:53:03.368 — contrôle transféré : Supervisor Agent → Multimodal / OCR Agent (T04)
2026-12-09T16:53:03.787 — contrôle rendu : Multimodal / OCR Agent → Supervisor Agent (T04, HANDOFF-RETURN)
```

## Contract Net
```json
{
  "contract_net.T04": {
    "task": "extraire les horaires du planning scanné (OCR/vision + horaires structurés)",
    "required": [
      "ocr_or_vision",
      "structured_schedule"
    ],
    "proposals": [
      {
        "agent": "Document Agent",
        "performative": "PROPOSE",
        "cost": 3,
        "delay_min": 2,
        "competence": "OCR et extraction de texte – bonne",
        "capabilities": [
          "document_search",
          "ocr_or_vision"
        ]
      },
      {
        "agent": "Multimodal / OCR Agent",
        "performative": "PROPOSE",
        "cost": 5,
        "delay_min": 2,
        "competence": "OCR, analyse d'image et structuration – très bonne",
        "capabilities": [
          "iot_sensors",
          "ocr_or_vision",
          "structured_schedule"
        ]
      },
      {
        "agent": "Planning & Course Agent",
        "performative": "PROPOSE",
        "cost": 2,
        "delay_min": 1,
        "competence": "Calcul et contrôle des horaires ; pas d'OCR",
        "capabilities": [
          "calculation",
          "course_search",
          "schedule_check"
        ]
      }
    ],
    "selected": "Multimodal / OCR Agent",
    "rejected": [
      {
        "agent": "Document Agent",
        "cost": 3,
        "motif": "compétence obligatoire manquante : structured_schedule"
      },
      {
        "agent": "Planning & Course Agent",
        "cost": 2,
        "motif": "compétence obligatoire manquante : ocr_or_vision, structured_schedule"
      }
    ],
    "rule": "1) compétences obligatoires ; 2) coût le plus faible ; 3) délai ; 4) niveau de compétence",
    "reason": "Multimodal / OCR Agent est le seul candidat disposant à la fois de l'OCR/vision et de la structuration des horaires ; le coût n'intervient qu'entre candidats éligibles."
  }
}
```

## État partagé
| Clé | Renseignée par | Consultée par | Version | Statut | Provenance |
|---|---|---|---|---|---|
| session.request | Supervisor Agent | Reporter Agent, Supervisor Agent | v1 | reçue | utilisateur |
| session.id | Supervisor Agent | — | v1 | actif | Supervisor |
| tp8.schedule | Supervisor Agent | Validation Agent | v1 | référence | base structurée TP 8 |
| tasks.plan | Supervisor Agent | — | v1 | planifié | décomposition Manager–Workers |
| tasks.status | Supervisor Agent | Reporter Agent, Supervisor Agent | v18 | suivi | Supervisor |
| docs.passages | Document Agent | Reporter Agent | v1 | vérifié | documents du module (TP 7 + TP 9) |
| docs.schedule | Document Agent | Reporter Agent, Validation Agent | v1 | vérifié | planning officiel documenté |
| planning.conflicts | Planning & Course Agent | Reporter Agent, Validation Agent | v1 | vérifié | base structurée TP 8 + Schedule_Checker |
| planning.volumes | Planning & Course Agent | Reporter Agent | v1 | vérifié | base structurée TP 8 + Calculator |
| contract_net.T04 | Supervisor Agent | — | v1 | décidé | Contract Net |
| ocr.result | Multimodal / OCR Agent | Reporter Agent, Validation Agent, docs | v1 | non validé | image planning_provisoire_DEMO.png (Tesseract OCR) |
| validation.result | Validation Agent | Reporter Agent | v1 | en attente de validation humaine | fusion tardive des 3 sources |
| report.final | Reporter Agent | Supervisor Agent | v1 | brouillon (non diffusé) | Reporter Agent + Report_Generator |
| session.final | Supervisor Agent | — | v1 | terminé | Supervisor |
