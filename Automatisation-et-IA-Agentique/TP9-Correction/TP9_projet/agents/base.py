# -*- coding: utf-8 -*-
"""TP 9 — classe de base des agents.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.security import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# A.1 / A.2 — AGENTS SPÉCIALISÉS
# ===========================================================================
class AgentRefusal(Exception):
    pass


class BaseAgent:
    name = "Agent"
    role = ""
    capabilities: set = set()
    bid: Dict[str, Any] = {}
    spec: Dict[str, str] = {}

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system
        self.available = True
        self.fail_next = 0                 # T7 : nombre d'échecs à simuler
        self.local: Dict[str, Any] = {}    # mémoire locale (privée à l'agent)

    # -- protocole --------------------------------------------------------------
    def handle(self, msg: Message) -> Message:
        if msg.performative == "CFP":
            return self.propose(msg)
        if not self.available:
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error="agent indisponible")
        if msg.performative not in ("REQUEST", "HANDOFF"):
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused",
                             error=f"performative {msg.performative} non gérée")
        if self.fail_next > 0:
            self.fail_next -= 1
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error="échec transitoire simulé de l'outil")
        try:
            out = self.perform(msg.content.get("task", ""), msg.content.get("params", {}), msg)
        except AgentRefusal as e:
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused", error=str(e))
        except Exception as e:  # noqa: BLE001
            return msg.reply(self.name, "FAILURE", {"task_id": msg.content.get("task_id")}, status="error",
                             error=f"{type(e).__name__}: {e}")
        perf = "HANDOFF-RETURN" if msg.performative == "HANDOFF" else "INFORM"
        return msg.reply(self.name, perf, {"task_id": msg.content.get("task_id"), "status": "terminée",
                                           "result": out.get("result"), "evidence": out.get("evidence", [])})

    def propose(self, msg: Message) -> Message:
        if not self.available:
            return msg.reply(self.name, "REFUSE", {"task_id": msg.content.get("task_id")}, status="refused",
                             error="indisponible")
        return msg.reply(self.name, "PROPOSE", {"task_id": msg.content.get("task_id"), **self.bid,
                                                "capabilities": sorted(self.capabilities)})

    def perform(self, task: str, params: Dict[str, Any], msg: Message) -> Dict[str, Any]:
        raise AgentRefusal(f"Tâche « {task} » hors des compétences de {self.name}.")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
