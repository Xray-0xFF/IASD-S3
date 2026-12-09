# -*- coding: utf-8 -*-
"""Préférences et stockage de la clé API.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from correction.tp9 import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# CONFIGURATION ET STOCKAGE DE LA CLÉ
# ===========================================================================
class ConfigStore:
    """Préférences (modèle, version d'API...) + stockage optionnel de la clé.

    La clé n'est mémorisée que si l'utilisateur coche « Mémoriser ». On utilise alors le
    trousseau du système (module keyring) s'il est installé ; sinon un fichier
    ~/.tp_correction_studio/secret.json avec des permissions restreintes (0600).
    """

    def __init__(self) -> None:
        self.data: Dict[str, Any] = {"model": DEFAULT_MODEL, "api_version": "auto", "temperature": 0.7,
                                     "remember_key": False}
        try:
            if CONFIG_FILE.exists():
                self.data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass

    def save(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _keyring():
        try:
            import keyring  # type: ignore
            keyring.get_keyring()
            return keyring
        except Exception:
            return None

    def key_backend(self) -> str:
        return "trousseau système (keyring)" if self._keyring() else "fichier local protégé (0600)"

    def load_key(self) -> Optional[str]:
        env = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if env:
            return env.strip()
        if not self.data.get("remember_key"):
            return None
        kr = self._keyring()
        if kr:
            try:
                k = kr.get_password(KEYRING_SERVICE, KEYRING_USER)
                if k:
                    return k
            except Exception:
                pass
        try:
            if SECRET_FILE.exists():
                return json.loads(SECRET_FILE.read_text(encoding="utf-8")).get("key")
        except Exception:
            return None
        return None

    def store_key(self, key: Optional[str]) -> str:
        """Mémorise (ou oublie si key=None) la clé. Renvoie le support utilisé."""
        self.forget_key()
        if not key:
            return "aucun"
        kr = self._keyring()
        if kr:
            try:
                kr.set_password(KEYRING_SERVICE, KEYRING_USER, key)
                return "trousseau système"
            except Exception:
                pass
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        SECRET_FILE.write_text(json.dumps({"key": key}), encoding="utf-8")
        try:
            os.chmod(SECRET_FILE, 0o600)
        except Exception:
            pass
        return "fichier local protégé"

    def forget_key(self) -> None:
        kr = self._keyring()
        if kr:
            try:
                kr.delete_password(KEYRING_SERVICE, KEYRING_USER)
            except Exception:
                pass
        try:
            if SECRET_FILE.exists():
                SECRET_FILE.unlink()
        except Exception:
            pass


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
