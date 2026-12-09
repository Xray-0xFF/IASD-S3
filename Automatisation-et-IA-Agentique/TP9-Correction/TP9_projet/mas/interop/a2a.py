# -*- coding: utf-8 -*-
"""TP 9 — A2A : Agent Card et JSON-RPC message/send (C.3).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from agents.multimodal_ocr_agent.classroom_sensor import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# INTEROPÉRABILITÉ : A2A (local) ET MCP
# ===========================================================================
A2A_AGENT_CARD = {
    "name": "Document Agent (TP 9)", "description": "Recherche documentaire dans la base du module (TP 7).",
    "url": "http://127.0.0.1:{port}/", "version": "1.0", "protocolVersion": "0.3",
    "capabilities": {"streaming": False, "pushNotifications": False},
    "defaultInputModes": ["application/json"], "defaultOutputModes": ["application/json"],
    "skills": [{"id": "course_docs", "name": "Passages par cours",
                "description": "Retrouve les passages des documents du module pour une liste de cours."},
               {"id": "search", "name": "Recherche libre", "description": "Recherche de passages pour une question."}],
}


def a2a_handle_jsonrpc(req: Dict[str, Any], agent: BaseAgent) -> Dict[str, Any]:
    """Traite une requête JSON-RPC A2A « message/send » et renvoie une Task avec un artefact."""
    rid = req.get("id")
    if req.get("method") != "message/send":
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "méthode inconnue"}}
    m = req.get("params", {}).get("message", {})
    data = next((p.get("data") for p in m.get("parts", []) if p.get("kind") == "data"), {}) or {}
    inner = Message("Supervisor Agent", agent.name, "REQUEST", m.get("contextId", "ctx"), data, protocol="A2A")
    rep = agent.handle(inner)
    state = "completed" if rep.performative in ("INFORM", "HANDOFF-RETURN") else "failed"
    return {"jsonrpc": "2.0", "id": rid, "result": {
        "kind": "task", "id": "task-" + uuid.uuid4().hex[:8], "contextId": m.get("contextId"),
        "status": {"state": state, "timestamp": _now(), "message": rep.error},
        "artifacts": [{"artifactId": "art-" + uuid.uuid4().hex[:8], "name": data.get("task", "result"),
                       "parts": [{"kind": "data", "data": rep.content}]}]}}


class A2AServer:
    """Petit serveur HTTP A2A (Agent Card + JSON-RPC message/send) sur 127.0.0.1."""

    def __init__(self, agent: BaseAgent):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj, code=200):
                b = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path.startswith("/.well-known/agent-card.json") or self.path.startswith("/.well-known/agent.json"):
                    card = json.loads(json.dumps(A2A_AGENT_CARD).replace("{port}", str(outer.port)))
                    self._send(card)
                else:
                    self._send({"error": "not found"}, 404)

            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                try:
                    req = json.loads(self.rfile.read(n).decode("utf-8"))
                except Exception:
                    return self._send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
                self._send(a2a_handle_jsonrpc(req, outer.agent))

        self.agent = agent
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def a2a_request(url: str, path: str = "", payload: Optional[dict] = None, timeout: float = 30) -> Dict[str, Any]:
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if payload is None:
        with opener.open(url.rstrip("/") + path, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
