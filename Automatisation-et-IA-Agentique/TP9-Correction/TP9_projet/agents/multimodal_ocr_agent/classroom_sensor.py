# -*- coding: utf-8 -*-
"""TP 9 — sous-agent Classroom Sensor du Multimodal / OCR Agent (IoT simulé, D.3).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.reporter_agent.agent import *  # noqa: F401,F403 — couche précédente

SENSOR_READINGS = {"occupancy": 34, "capacity": 30, "co2_ppm": 1250, "co2_threshold_ppm": 1000,
                   "noise_db": 76, "projector": "OFF"}


class ClassroomSensorAgent(BaseAgent):
    """Sous-agent du composant multimodal (D.3) : n'est pas enregistré dans l'équipe ; seul le
    Multimodal / OCR Agent le sollicite."""
    name = "Classroom Sensor (sous-agent du Multimodal / OCR Agent)"
    role = "Lecture et analyse des capteurs de salle (IoT simulé)"
    capabilities = {"iot_sensors"}
    bid = {"cost": 1, "delay_min": 1, "competence": "capteurs IoT", "competence_score": 1}
    spec = {"inputs": "mesures simulées (occupation, capacité, CO2, bruit, projecteur), créneau observé, planning OCR",
            "outputs": "constats horodatés avec source, alerte contextualisée, actions PROPOSÉES (jamais exécutées)",
            "tools": "lecture des capteurs simulés ; Topic / Service / Action ROS 2 (spécifiés)",
            "limits": "aucune commande physique ; toute action est soumise au responsable",
            "done": "chaque mesure analysée (ou marquée « seuil non fourni ») et constat inscrit dans l'état partagé"}

    def perform(self, task, params, msg):
        if task != "analyse_sensors":
            return super().perform(task, params, msg)
        r = dict(SENSOR_READINGS, **params.get("readings", {}))
        ts = _now()
        f = []
        if r["occupancy"] > r["capacity"]:
            f.append(f"Sur-occupation : {r['occupancy']} personnes pour {r['capacity']} places "
                     f"(+{r['occupancy'] - r['capacity']}, {r['occupancy'] / r['capacity']:.0%} de la capacité).")
        if r["co2_ppm"] > r["co2_threshold_ppm"]:
            f.append(f"CO2 = {r['co2_ppm']} ppm > seuil de l'exercice {r['co2_threshold_ppm']} ppm "
                     f"(+{r['co2_ppm'] - r['co2_threshold_ppm']} ppm) : air insuffisamment renouvelé.")
        f.append(f"Bruit = {r['noise_db']} dB : aucun seuil fourni par l'énoncé → non évalué, signalé pour information.")
        slot = params.get("slot", {"day": "Monday", "hour": 10.5})
        ocr = self.system.state.read("ocr.result", self.name, {}) or {}
        ctx = [e for e in ocr.get("entries", []) if e.get("day") == slot["day"] and e.get("start") is not None
               and e.get("end") is not None and e["start"] <= slot["hour"] < e["end"]]
        if r["projector"] == "OFF":
            f.append("Projecteur éteint" + (" alors qu'un cours est prévu sur ce créneau." if ctx else "."))
        alert = None
        if ctx:
            c = ctx[0]
            alert = (f"{DAY_FR[slot['day']].capitalize()} {fmt_h(slot['hour'])} : selon le planning OCR (provisoire, non "
                     f"validé), le cours {c['course']} ({fmt_h(c['start'])}–{fmt_h(c['end'])}) se déroule dans une salle "
                     f"sur-occupée avec un CO2 élevé.")
        else:
            alert = (f"Mesures anormales au créneau {DAY_FR[slot['day']]} {fmt_h(slot['hour'])} ; aucun cours du "
                     f"planning OCR ne couvre ce créneau (à vérifier).")
        proposals = ["Aérer la salle / augmenter la ventilation", "Proposer une salle de capacité ≥ 34 places",
                     "Vérifier le projecteur avec l'enseignant"]
        return {"result": {"timestamp": ts, "source": "capteurs simulés (salle de cours)", "readings": r,
                           "slot": slot, "findings": f, "alert": alert, "proposed_actions": proposals,
                           "physical_command_sent": False},
                "evidence": [f"capteurs simulés — {ts}", "planning OCR (provisoire)" if ctx else "pas de contexte OCR"]}


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
