# -*- coding: utf-8 -*-
"""TP 9 — planning officiel protégé, approbations humaines, notifications bloquées.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.memory import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# PLANNING OFFICIEL PROTÉGÉ ET VALIDATION HUMAINE (T8, E.1, D.3)
# ===========================================================================
class ApprovalRequired(PermissionError):
    pass


@dataclass
class Approval:
    approval_id: str
    action: str
    description: str
    proposal: Any
    requested_by: str
    status: str = "en attente"          # en attente | approuvée | refusée
    decided_by: Optional[str] = None
    decided_at: Optional[str] = None


class OfficialPlanning:
    """Seul point d'écriture du planning officiel : exige une approbation humaine."""

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system

    def replace(self, new_schedule: List[Dict[str, Any]], approval_id: Optional[str] = None, actor: str = "?") -> str:
        ap = self.system.approvals.get(approval_id or "")
        if ap is None or ap.status != "approuvée" or ap.decided_by in self.system.agents:
            self.system.security_log.append(f"{_now()} — REFUSÉ : {actor} a tenté de modifier le planning officiel "
                                            f"sans approbation humaine valide.")
            raise ApprovalRequired("Modification du planning officiel refusée : approbation explicite du responsable requise.")
        unknown = [e for e in (new_schedule or []) if None in (e.get("course"), e.get("day"), e.get("start"), e.get("end"))]
        if not new_schedule or unknown:
            self.system.security_log.append(f"{_now()} — REFUSÉ : proposition {approval_id} incomplète "
                                            f"({len(unknown)} valeur(s) inconnue(s)) ; à compléter avant application.")
            raise ApprovalRequired("Proposition incomplète : des valeurs sont inconnues (illisibles). Elles doivent "
                                   "être vérifiées et complétées par le responsable avant toute mise à jour.")
        DATA["schedule"] = copy.deepcopy(new_schedule)
        self.system.security_log.append(f"{_now()} — planning officiel modifié après approbation {approval_id} "
                                        f"({ap.decided_by}).")
        return "Planning officiel mis à jour."


class NotificationGateway:
    """Aucune notification réelle n'est envoyée sans approbation (E.1)."""

    def __init__(self, system: "MultiAgentSystem"):
        self.system = system

    def send(self, to: str, text: str, approval_id: Optional[str] = None, actor: str = "?") -> str:
        ap = self.system.approvals.get(approval_id or "")
        if ap is None or ap.status != "approuvée":
            self.system.security_log.append(f"{_now()} — REFUSÉ : notification de {actor} vers {to} bloquée "
                                            f"(pas d'approbation).")
            raise ApprovalRequired("Envoi de notification bloqué : approbation du responsable requise.")
        self.system.security_log.append(f"{_now()} — notification simulée vers {to} (aucun envoi réel dans ce TP).")
        return "Notification simulée (aucun envoi réel)."


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
