# -*- coding: utf-8 -*-
"""Service Gemini (SDK google-genai).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from core.text_utils import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# SERVICE GEMINI (SDK officiel google-genai)
# ===========================================================================
class GeminiError(Exception):
    """Erreur Gemini avec un message lisible pour l'utilisateur."""


def friendly_error(exc: BaseException, secret: Optional[str] = None) -> str:
    """Transforme une exception du SDK / réseau en message explicite en français."""
    code = getattr(exc, "code", None)
    msg = redact_secrets(getattr(exc, "message", None) or str(exc), secret)
    low = msg.lower()
    name = type(exc).__name__
    if "api key not valid" in low or "api_key_invalid" in low or (code == 400 and "key" in low):
        return "Clé API invalide. Vérifiez la clé dans Paramètres Gemini (Google AI Studio → Get API key)."
    if code in (401, 403) or "permission" in low:
        return ("Accès refusé (401/403) : clé non autorisée, API non activée pour ce projet ou région "
                "non prise en charge. Détail : " + msg[:200])
    if code == 404 or "not found" in low:
        return ("Modèle introuvable (404). Choisissez un autre modèle ou cliquez sur « Actualiser les "
                "modèles ». Détail : " + msg[:200])
    if code == 429 or "resource_exhausted" in low or "quota" in low:
        return ("Quota dépassé ou trop de requêtes (429). Patientez une minute ou choisissez un modèle "
                "« flash-lite ». Détail : " + msg[:160])
    if code and int(code) >= 500:
        return f"Le service Gemini est momentanément indisponible ({code}). Réessayez plus tard."
    if code == 400:
        return "Requête refusée par Gemini (400) : " + msg[:300]
    if any(k in name.lower() for k in ("connect", "timeout", "network")) or \
            any(k in low for k in ("connection", "timed out", "name resolution", "unreachable", "ssl")):
        return "Problème réseau : impossible de joindre l'API Gemini. Vérifiez votre connexion Internet. (" + msg[:120] + ")"
    if "safety" in low or "blocked" in low:
        return "Réponse bloquée par les filtres de sécurité de Gemini."
    return f"Erreur Gemini ({name}) : {msg[:300]}"


class GeminiService:
    """Encapsule le client google-genai : configuration, test, génération, streaming."""

    MODEL_EXCLUDE = ("embedding", "tts", "image", "live", "native-audio", "transcribe", "aqa", "imagen", "veo", "lyria")

    def __init__(self) -> None:
        self._key: Optional[str] = None
        self.model: str = DEFAULT_MODEL
        self.api_version: str = "auto"      # auto = version par défaut du SDK
        self.temperature: float = 0.7
        self._client = None
        self.status: str = "non configuré"  # non configuré | configuré | connecté | erreur
        self.last_error: str = ""
        self.lock = threading.Lock()

    # -- configuration ------------------------------------------------------
    @property
    def has_key(self) -> bool:
        return bool(self._key)

    def masked_key(self) -> str:
        if not self._key:
            return "aucune"
        return self._key[:4] + "••••••••" + self._key[-4:]

    def configure(self, api_key: Optional[str], model: Optional[str] = None,
                  api_version: Optional[str] = None) -> None:
        if api_key is not None:
            self._key = api_key.strip() or None
        if model:
            self.model = model.strip()
        if api_version:
            self.api_version = api_version
        self._client = None
        self.status = "configuré" if self._key else "non configuré"
        self.last_error = ""

    def _get_client(self):
        if not self._key:
            raise GeminiError("Aucune clé API Gemini configurée. Ouvrez « Paramètres Gemini » pour l'ajouter.")
        if self._client is None:
            try:
                from google import genai
                from google.genai import types
            except ImportError:
                raise GeminiError("Le SDK Gemini n'est pas installé. Exécutez : pip install google-genai")
            opts: Dict[str, Any] = {"timeout": 120_000}
            if self.api_version and self.api_version != "auto":
                opts["api_version"] = self.api_version
            self._client = genai.Client(api_key=self._key, http_options=types.HttpOptions(**opts))
        return self._client

    # -- appels --------------------------------------------------------------
    def list_models(self) -> List[str]:
        client = self._get_client()
        try:
            names = []
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                name = (getattr(m, "name", "") or "").replace("models/", "")
                if not name or (actions and "generateContent" not in actions):
                    continue
                if any(x in name.lower() for x in self.MODEL_EXCLUDE):
                    continue
                names.append(name)
            return sorted(set(names), key=lambda n: (("flash" not in n), n))
        except Exception as e:  # noqa: BLE001
            raise GeminiError(friendly_error(e, self._key)) from None

    def test_connection(self) -> Tuple[List[str], str]:
        """Teste la clé (liste des modèles) puis un mini-appel sur le modèle choisi."""
        try:
            models = self.list_models()
            reply = self.generate("Réponds uniquement par le mot : OK", temperature=0, max_retries=0)
            self.status = "connecté"
            self.last_error = ""
            return models, reply.strip()[:40]
        except GeminiError as e:
            self.status = "erreur"
            self.last_error = str(e)
            raise

    def _config(self, system: Optional[str], temperature: Optional[float],
                json_schema: Optional[dict], json_mode: bool):
        from google.genai import types
        kw: Dict[str, Any] = {}
        if system:
            kw["system_instruction"] = system
        kw["temperature"] = self.temperature if temperature is None else temperature
        if json_schema is not None or json_mode:
            kw["response_mime_type"] = "application/json"
        if json_schema is not None:
            kw["response_json_schema"] = json_schema
        return types.GenerateContentConfig(**kw)

    def _call_with_retry(self, fn: Callable[[], Any], max_retries: int = 2) -> Any:
        delays = [3, 8, 15]
        switched = False
        attempt = 0
        while True:
            try:
                return fn()
            except GeminiError:
                raise
            except Exception as e:  # noqa: BLE001
                code = getattr(e, "code", None)
                low = str(e).lower()
                # Repli automatique vers v1beta si un champ n'est pas reconnu par l'API v1
                if (not switched and self.api_version == "auto" and code == 400
                        and ("unknown name" in low or "invalid json payload" in low)):
                    self.api_version, self._client, switched = "v1beta", None, True
                    continue
                if code in (429, 500, 503, 504) and attempt < max_retries:
                    time.sleep(delays[min(attempt, len(delays) - 1)])
                    attempt += 1
                    continue
                self.last_error = friendly_error(e, self._key)
                raise GeminiError(self.last_error) from None

    def generate(self, contents: Any, system: Optional[str] = None, temperature: Optional[float] = None,
                 json_schema: Optional[dict] = None, json_mode: bool = False,
                 model: Optional[str] = None, max_retries: int = 2) -> str:
        def _do():
            client = self._get_client()
            resp = client.models.generate_content(
                model=model or self.model, contents=contents,
                config=self._config(system, temperature, json_schema, json_mode))
            text = getattr(resp, "text", None)
            if not text:
                fb = getattr(resp, "prompt_feedback", None)
                if fb and getattr(fb, "block_reason", None):
                    raise GeminiError(f"Requête bloquée par Gemini ({fb.block_reason}).")
                raise GeminiError("Gemini a renvoyé une réponse vide.")
            return text
        out = self._call_with_retry(_do, max_retries)
        if self.status != "connecté":
            self.status = "connecté"
        return out

    def stream(self, contents: Any, system: Optional[str], on_chunk: Callable[[str], None],
               cancel: Optional[threading.Event] = None, temperature: Optional[float] = None) -> str:
        """Génération en streaming ; on_chunk est appelé pour chaque fragment de texte."""
        parts: List[str] = []

        def _do():
            client = self._get_client()
            for chunk in client.models.generate_content_stream(
                    model=self.model, contents=contents,
                    config=self._config(system, temperature, None, False)):
                if cancel is not None and cancel.is_set():
                    break
                t = getattr(chunk, "text", None)
                if t:
                    parts.append(t)
                    on_chunk(t)
            return "".join(parts)

        def _guarded():
            if parts:     # pas de nouvelle tentative si un début de réponse a déjà été affiché
                raise GeminiError("La connexion a été interrompue pendant la réponse.")
            return _do()
        out = self._call_with_retry(_guarded, 1)
        if not out and not (cancel is not None and cancel.is_set()):
            raise GeminiError("Gemini a renvoyé une réponse vide.")
        self.status = "connecté"
        return out

    def generate_raw(self, contents: Any, config: Any) -> Any:
        """Appel brut (utilisé par l'agent Gemini avec appel de fonctions)."""
        def _do():
            return self._get_client().models.generate_content(model=self.model, contents=contents, config=config)
        resp = self._call_with_retry(_do)
        self.status = "connecté"
        return resp

    def media_part(self, data: bytes, mime: str):
        from google.genai import types
        return types.Part.from_bytes(data=data, mime_type=mime)

    def text_part(self, text: str):
        from google.genai import types
        return types.Part.from_text(text=text)

    def content(self, role: str, parts: list):
        from google.genai import types
        return types.Content(role=role, parts=parts)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
