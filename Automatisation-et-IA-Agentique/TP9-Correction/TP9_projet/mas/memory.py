# -*- coding: utf-8 -*-
"""TP 9 — état partagé et mémoire persistante (C.2).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from mas.messages import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# C.2 — ÉTAT PARTAGÉ, MÉMOIRE LOCALE ET MÉMOIRE PERSISTANTE
# ===========================================================================
class SharedState:
    """Tableau noir commun : chaque entrée garde auteur, version, horodatage, provenance et statut."""

    def __init__(self):
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.access_log: List[Tuple[str, str, str, int]] = []   # (agent, opération, clé, version)
        self.lock = threading.Lock()

    def write(self, key: str, value: Any, author: str, provenance: str = "", status: str = "provisoire") -> int:
        with self.lock:
            old = self.entries.get(key)
            version = (old["version"] + 1) if old else 1
            self.entries[key] = {"value": value, "author": author, "version": version, "timestamp": _now(),
                                 "provenance": provenance, "status": status}
            self.access_log.append((author, "écrit", key, version))
            return version

    def read(self, key: str, reader: str, default: Any = None) -> Any:
        with self.lock:
            e = self.entries.get(key)
            self.access_log.append((reader, "lit", key, e["version"] if e else 0))
            return e["value"] if e else default

    def meta(self, key: str) -> Optional[Dict[str, Any]]:
        return self.entries.get(key)

    def readers(self, key: str) -> List[str]:
        return sorted({a for a, op, k, _ in self.access_log if k == key and op == "lit"})

    def table(self) -> str:
        rows = ["| Clé | Renseignée par | Consultée par | Version | Statut | Provenance |", "|---|---|---|---|---|---|"]
        for k, e in self.entries.items():
            rows.append(f"| {k} | {e['author']} | {', '.join(self.readers(k)) or '—'} | v{e['version']} | "
                        f"{e['status']} | {e['provenance'] or '—'} |")
        return "\n".join(rows)


class PersistentMemory:
    """Mémoire persistante : uniquement un résumé de session (pas l'historique complet)."""

    def __init__(self, directory: Optional[Path] = None):
        self.dir = directory or (CONFIG_DIR / "tp9_sessions")

    def save(self, session_id: str, summary: Dict[str, Any]) -> Optional[str]:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            p = self.dir / f"{session_id}.json"
            p.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            return str(p)
        except Exception:
            return None

    def last(self) -> Optional[Dict[str, Any]]:
        try:
            files = sorted(self.dir.glob("*.json"), key=lambda p: p.stat().st_mtime)
            return json.loads(files[-1].read_text(encoding="utf-8")) if files else None
        except Exception:
            return None


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
