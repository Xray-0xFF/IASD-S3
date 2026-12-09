# -*- coding: utf-8 -*-
"""TP 9 — messages inter-agents (C.1).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.ocr import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# C.1 — CONTRAT DE COMMUNICATION (messages de type FIPA-ACL)
# ===========================================================================
PERFORMATIVES = ("REQUEST", "INFORM", "PROPOSE", "ACCEPT-PROPOSAL", "REJECT-PROPOSAL", "REFUSE", "FAILURE",
                 "CFP", "HANDOFF", "HANDOFF-RETURN", "QUERY")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]


@dataclass
class Message:
    sender: str
    receiver: str
    performative: str
    context_id: str
    content: Dict[str, Any]
    correlation_id: Optional[str] = None
    message_id: str = field(default_factory=lambda: "msg-" + uuid.uuid4().hex[:10])
    timestamp: str = field(default_factory=_now)
    status: str = "sent"
    error: Optional[str] = None
    protocol: str = "local"

    def reply(self, sender: str, performative: str, content: Dict[str, Any], status: str = "ok",
              error: Optional[str] = None) -> "Message":
        return Message(sender, self.sender, performative, self.context_id, content,
                       correlation_id=self.message_id, status=status, error=error, protocol=self.protocol)

    def to_dict(self) -> Dict[str, Any]:
        return {"message_id": self.message_id, "sender": self.sender, "receiver": self.receiver,
                "performative": self.performative, "context_id": self.context_id,
                "correlation_id": self.correlation_id, "content": self.content, "timestamp": self.timestamp,
                "status": self.status, "error": self.error, "protocol": self.protocol}


def _short(v: Any, n: int = 110) -> str:
    s = json.dumps(v, ensure_ascii=False, default=str) if not isinstance(v, str) else v
    s = re.sub(r"\s+", " ", s)
    return s[:n] + ("…" if len(s) > n else "")


class MessageBus:
    """Transporte les messages et en conserve le journal complet (traçabilité C.1)."""

    def __init__(self):
        self.log: List[Message] = []
        self.lock = threading.Lock()
        self.agents: Dict[str, "BaseAgent"] = {}

    def register(self, agent: "BaseAgent") -> None:
        self.agents[agent.name] = agent

    def record(self, msg: Message) -> None:
        with self.lock:
            self.log.append(msg)

    def send(self, msg: Message) -> Message:
        self.record(msg)
        agent = self.agents.get(msg.receiver)
        if agent is None:
            rep = msg.reply("Bus", "FAILURE", {}, status="error", error=f"destinataire inconnu {msg.receiver}")
        else:
            rep = agent.handle(msg)
        self.record(rep)
        return rep

    def table(self, limit: Optional[int] = None) -> str:
        rows = ["| Message ID | Émetteur → Destinataire | Performative | Corrélation | Contenu | Statut |",
                "|---|---|---|---|---|---|"]
        for m in (self.log[-limit:] if limit else self.log):
            rows.append(f"| {m.message_id} | {m.sender} → {m.receiver} | {m.performative} | "
                        f"{m.correlation_id or '—'} | {_short(m.content).replace('|', '/')} | "
                        f"{m.status}{(' : ' + m.error) if m.error else ''}{' [A2A]' if m.protocol == 'A2A' else ''} |")
        return "\n".join(rows)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
