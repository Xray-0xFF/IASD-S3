# -*- coding: utf-8 -*-
"""TP 9 — serveur et client MCP des outils du TP 8 (C.3).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.interop.a2a import *  # noqa: F401,F403 — couche précédente

# --- MCP : serveur exposant les outils du TP 8, client stdio -----------------
def run_mcp_server() -> None:
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:
        try:
            from mcp.server.fastmcp import FastMCP as MCPServer  # SDK MCP 1.x
        except ImportError:
            sys.exit("Le paquet « mcp » n'est pas installé : pip install mcp")
    server = MCPServer("tp8-tools")

    @server.tool(description=TOOL_CATALOG["Course_Search"]["description"])
    def Course_Search(course_name: str) -> dict:
        return CATALOG.call("Course_Search", {"course_name": course_name})

    @server.tool(description=TOOL_CATALOG["Calculator"]["description"])
    def Calculator(operation: str, a: float, b: float) -> dict:
        return CATALOG.call("Calculator", {"operation": operation, "a": a, "b": b})

    @server.tool(description=TOOL_CATALOG["Schedule_Checker"]["description"])
    def Schedule_Checker(day: str) -> dict:
        return CATALOG.call("Schedule_Checker", {"day": day})

    server.run("stdio")


def mcp_call_tools(calls: List[Tuple[str, Dict[str, Any]]], list_tools: bool = False) -> Any:
    """Lance le serveur MCP (ce fichier avec --mcp-server) et appelle les outils via le protocole MCP."""
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        raise RuntimeError("Le paquet « mcp » n'est pas installé : pip install mcp")
    script = str(PROJECT_ROOT / "main.py")

    async def _run():
        params = StdioServerParameters(command=sys.executable, args=[script, "--mcp-server"])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                out: Dict[str, Any] = {}
                if list_tools:
                    tl = await s.list_tools()
                    out["_tools"] = [{"name": t.name, "description": t.description} for t in tl.tools]
                for name, args in calls:
                    res = await s.call_tool(name, args)
                    sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
                    if not sc:
                        txt = "".join(getattr(c, "text", "") for c in res.content)
                        try:
                            sc = json.loads(txt)
                        except Exception:
                            sc = {"text": txt}
                    if isinstance(sc, dict) and "result" in sc and isinstance(sc["result"], dict) and "ok" in sc["result"]:
                        sc = sc["result"]
                    key = args.get("course_name") or args.get("day") or name
                    out[key] = sc
                return out

    return asyncio.run(_run())


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
