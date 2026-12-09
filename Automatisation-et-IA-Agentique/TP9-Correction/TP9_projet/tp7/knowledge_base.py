# -*- coding: utf-8 -*-
"""TP 7 — base documentaire et recherche de passages.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from core.gemini_service import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# BASE DOCUMENTAIRE ET OUTIL DE RECHERCHE (Q6, Q10, Q17)
# ===========================================================================
@dataclass
class Passage:
    doc: str
    section: str
    texte: str
    version: str = "?"
    date: str = "?"
    statut: str = "valide"
    tokens: List[str] = field(default_factory=list)
    title_tokens: List[str] = field(default_factory=list)

    @property
    def obsolete(self) -> bool:
        return "obsol" in normalize_text(self.statut)


def passages_from_doc(doc: Dict[str, str]) -> List[Passage]:
    """Découpe un document Markdown/texte en passages (une section ## = un passage)."""
    text = doc.get("contenu", "")
    nom = doc.get("nom", "document")
    out: List[Passage] = []
    section, buf = "Introduction", []

    def flush():
        body = "\n".join(buf).strip()
        if body and not body.startswith("[DOCUMENT DE DÉMONSTRATION"):
            out.append(Passage(nom, section, body, doc.get("version", "?"), doc.get("date", "?"),
                               doc.get("statut", "valide"), tokenize(section + " " + body), tokenize(section)))

    for line in text.splitlines():
        m = re.match(r"^\s{0,3}#{1,3}\s+(.*)", line)
        if m:
            flush()
            section, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    flush()
    # Documents sans titres : découpage en blocs de ~1200 caractères
    final: List[Passage] = []
    for p in out:
        if len(p.texte) <= 1500:
            final.append(p)
            continue
        paras, cur, n = re.split(r"\n\s*\n", p.texte), "", 1
        for para in paras:
            if len(cur) + len(para) > 1200 and cur:
                final.append(Passage(p.doc, f"{p.section} (partie {n})", cur.strip(), p.version, p.date,
                                     p.statut, tokenize(p.section + " " + cur), p.title_tokens))
                cur, n = "", n + 1
            cur += para + "\n\n"
        if cur.strip():
            final.append(Passage(p.doc, f"{p.section} (partie {n})", cur.strip(), p.version, p.date,
                                 p.statut, tokenize(p.section + " " + cur), p.title_tokens))
    return final


class KnowledgeBase:
    """Index lexical pondéré IDF ; c'est l'« outil de recherche dans les fichiers » de l'agent."""

    def __init__(self, docs: List[Dict[str, str]]):
        self.docs = docs
        self.passages: List[Passage] = []
        for d in docs:
            self.passages.extend(passages_from_doc(d))
        n = max(1, len(self.passages))
        df: Dict[str, int] = {}
        for p in self.passages:
            for t in set(p.tokens):
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}

    def score(self, q_tokens: List[str], p: Passage) -> float:
        ptoks, title = set(p.tokens), set(p.title_tokens)
        s = 0.0
        for t in set(q_tokens):
            if t in ptoks:
                s += self.idf.get(t, 0.5) * (1.5 if t in title else 1.0)
        if p.obsolete:
            s *= 0.5      # pénalité des versions obsolètes (Q8)
        return round(s, 3)

    def search(self, query: str, k: int = 4, rel_threshold: float = 0.35) -> List[Tuple[float, Passage]]:
        q = tokenize(query)
        scored = [(self.score(q, p), p) for p in self.passages]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(key=lambda x: x[0], reverse=True)
        if not scored:
            return []
        top = scored[0][0]
        return [(s, p) for s, p in scored[:k] if s >= rel_threshold * top]

    def full_context(self) -> str:
        return "\n\n".join(format_passage(p) for p in self.passages)


def format_passage(p: Passage, score: Optional[float] = None) -> str:
    sc = f" | score: {score}" if score is not None else ""
    return (f"[document: {p.doc} | section: {p.section} | version: {p.version} | date: {p.date} | "
            f"statut: {p.statut}{sc}]\n{p.texte}")


def format_passages(results: List[Tuple[float, Passage]]) -> str:
    if not results:
        return "(aucun passage pertinent trouvé dans la base documentaire)"
    return "\n\n".join(format_passage(p, s) for s, p in results)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
