# -*- coding: utf-8 -*-
"""TP 9 — Multimodal / OCR Agent.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.planning_course_agent.agent import *  # noqa: F401,F403 — couche précédente

class MultimodalOCRAgent(BaseAgent):
    name = "Multimodal / OCR Agent"
    role = "OCR / vision du planning scanné et structuration"
    capabilities = {"ocr_or_vision", "structured_schedule", "iot_sensors"}
    bid = {"cost": 5, "delay_min": 2, "competence": "OCR, analyse d'image et structuration – très bonne",
           "competence_score": 3}
    spec = {"inputs": "image (PNG/JPG) ou PDF scanné du planning, nature de la source",
            "outputs": "texte brut OCR, entrées structurées (cours, jour, début, fin), champs incertains, moteur utilisé",
            "tools": "Gemini (vision) si clé ; sinon Tesseract si installé ; sinon transcription humaine / de référence ; "
                     "sous-agent Classroom Sensor (capteurs de salle, D.3)",
            "limits": "ne complète jamais une valeur illisible ; marque la source « non validée » ; ne modifie rien ; "
                      "aucune commande physique",
            "done": "texte brut conservé + chaque ligne structurée ou marquée incertaine"}

    def perform(self, task, params, msg):
        if task == "analyse_sensors":
            # D.3 : les capteurs sont traités par un SOUS-AGENT du composant multimodal (pas un agent de l'équipe)
            sub = self.local.get("sensor_subagent")
            if sub is None:
                from agents.multimodal_ocr_agent.classroom_sensor import ClassroomSensorAgent  # sous-agent
                sub = self.local["sensor_subagent"] = ClassroomSensorAgent(self.system)
            out = sub.perform(task, params, msg)
            out["evidence"] = list(out.get("evidence", [])) + ["sous-agent Classroom Sensor du Multimodal / OCR Agent"]
            return out
        if task != "extract_schedule_from_image":
            return super().perform(task, params, msg)
        img = self.system.ocr_input
        if not img or not img.get("data") and not img.get("manual_text"):
            raise AgentRefusal("Aucune image de planning n'a été fournie.")
        label = img.get("label", "planning scanné (source non validée)")
        engine, raw, entries, doc_label = None, "", [], label
        errors = []
        pref = self.system.ocr_engine
        if img.get("manual_text"):
            engine, raw = img.get("manual_engine", "transcription humaine"), img["manual_text"]
        if engine is None and pref in ("auto", "gemini") and self.system.service is not None and self.system.service.has_key:
            try:
                svc = self.system.service
                out = svc.generate([svc.content("user", [svc.media_part(img["data"], img.get("mime", "image/png")),
                                                         svc.text_part(OCR_VISION_PROMPT)])], temperature=0, json_mode=True)
                data = extract_json(out)
                raw = data.get("raw_text", "")
                doc_label = data.get("document_label") or label
                for e in data.get("entries", []):
                    unc = set(e.get("uncertain") or [])
                    day = normalize_day(e.get("day") or "") if e.get("day") else None
                    st, en = _to_hour(e.get("start")), _to_hour(e.get("end"))
                    for f, v in (("day", day), ("start", st), ("end", en)):
                        if v is None:
                            unc.add(f)
                    course = course_search(e.get("course") or "")["result"]["name"] if course_search(
                        e.get("course") or "").get("ok") else e.get("course")
                    entries.append({"course": course, "day": day, "start": st, "end": en, "uncertain": sorted(unc),
                                    "confidence": e.get("confidence"), "provenance": f"image/OCR Gemini — {label}",
                                    "raw_line": ""})
                engine = f"Gemini vision ({svc.model})"
            except Exception as ex:  # noqa: BLE001
                errors.append(f"Gemini : {ex}")
        if engine is None and pref in ("auto", "tesseract"):
            try:
                raw = ocr_with_tesseract(img["data"])
                engine = "Tesseract OCR"
            except Exception as ex:  # noqa: BLE001
                errors.append(f"Tesseract : {ex}")
        if engine is None and img.get("reference_text") and pref in ("auto", "reference"):
            raw, engine = img["reference_text"], "transcription de référence (démonstration hors-ligne, pas un OCR)"
        if engine is None:
            raise RuntimeError("Aucun moteur OCR disponible (" + " ; ".join(errors) + ")")
        if not entries:
            entries = parse_planning_text(raw, f"image/OCR ({engine}) — {label}")
        self.local["last_engine"] = engine
        return {"result": {"engine": engine, "raw_text": raw, "entries": entries, "document_label": doc_label,
                           "source_status": "provisoire — non validée", "image_name": img.get("name"),
                           "warnings": errors},
                "evidence": [f"image « {img.get('name', '?')} »", f"moteur : {engine}"]}


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
