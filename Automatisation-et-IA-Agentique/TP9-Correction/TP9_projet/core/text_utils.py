# -*- coding: utf-8 -*-
"""Outils texte communs (tokenisation, JSON, masquage des clés).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp7.content import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# OUTILS TEXTE
# ===========================================================================
STOPWORDS = set("""a à au aux avec ce ces cet cette dans de des du elle en et est être il ils je la le les
leur lui ma mais me mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta te
tes toi ton tu un une vos votre vous y d l j m n s t c qu quel quelle quels quelles est-ce faut
the of and to in is for on it this that what are be with how""".split())


def tokenize(s: str) -> List[str]:
    """Tokens normalisés (minuscules, sans accents, sans mots vides, longueur ≥ 2)."""
    toks = re.findall(r"[a-z0-9]+", normalize_text(s))
    return [t for t in toks if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


def redact_secrets(text: str, secret: Optional[str] = None) -> str:
    """Retire toute clé API d'un message (protection contre l'exposition involontaire)."""
    text = str(text)
    if secret:
        text = text.replace(secret, "••••••")
    return _KEY_PATTERN.sub("AIza••••••", text)


def extract_json(text: str) -> Any:
    """Extrait le premier objet/liste JSON d'un texte (gère les blocs ```json)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I | re.M).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        a, b = t.find(opener), t.rfind(closer)
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except Exception:
                continue
    raise ValueError("Aucun JSON valide trouvé dans la réponse.")


def check_test(test: Dict[str, Any], answer: str) -> Tuple[bool, str]:
    """Critère automatique de réussite d'un test de la série finale (Q25)."""
    chk = test.get("check", {})
    if chk.get("json"):
        try:
            data = extract_json(answer)
        except Exception as e:
            return False, f"JSON invalide : {e}"
        if not isinstance(data, dict):
            return False, "Le JSON n'est pas un objet"
        missing = [k for k in JSON_KEYS if k not in data]
        if missing:
            return False, "Clés manquantes : " + ", ".join(missing)
        return True, "JSON valide, 5 clés présentes"
    low = normalize_text(answer)
    for w in chk.get("all", []):
        if normalize_text(w) not in low:
            return False, f"Élément attendu absent : « {w} »"
    anys = chk.get("any", [])
    if anys and not any(normalize_text(w) in low for w in anys):
        return False, "Aucune des formulations attendues : " + ", ".join(anys[:4]) + "…"
    return True, "Critères satisfaits"


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
