# -*- coding: utf-8 -*-
"""Import et lecture des documents.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from services.config_store import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# GESTION DES DOCUMENTS (PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG)
# ===========================================================================
@dataclass
class Document:
    name: str
    path: str
    ext: str
    kind: str
    size: int
    text: str = ""
    mime: str = "application/octet-stream"
    data: Optional[bytes] = None          # conservé pour images / PDF scannés (analyse multimodale)
    needs_vision: bool = False
    note: str = ""
    active: bool = True                   # utilisable comme contexte du chatbot
    in_kb: bool = False                   # ajouté à la base de connaissances de l'agent (Q6)
    added: str = field(default_factory=lambda: datetime.now().strftime("%d/%m %H:%M"))

    @property
    def size_label(self) -> str:
        s = float(self.size)
        for u in ("o", "Ko", "Mo"):
            if s < 1024 or u == "Mo":
                return f"{s:.0f} {u}" if u == "o" else f"{s:.1f} {u}"
            s /= 1024
        return f"{s:.1f} Mo"

    def as_kb_doc(self) -> Dict[str, str]:
        return {"nom": self.name, "type": self.kind, "version": "importé", "date": self.added,
                "statut": "valide", "contenu": self.text}


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _rows_to_text(rows: List[List[Any]], max_rows: int = 1000) -> str:
    out = []
    for i, r in enumerate(rows):
        if i >= max_rows:
            out.append(f"... ({len(rows) - max_rows} lignes supplémentaires non affichées)")
            break
        out.append(" | ".join("" if c is None else str(c) for c in r))
    return "\n".join(out)


def load_document(path_str: str) -> Document:
    """Charge un fichier et en extrait le texte. Lève ValueError avec un message clair."""
    path = Path(path_str)
    if not path.exists():
        raise ValueError(f"Fichier introuvable : {path}")
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXT:
        raise ValueError(f"Format non pris en charge : « {ext or 'sans extension'} ». Formats acceptés : "
                         + ", ".join(sorted({e.strip('.').upper() for e in SUPPORTED_EXT})))
    size = path.stat().st_size
    if size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"Fichier trop volumineux ({size / 1048576:.1f} Mo). Limite : {MAX_FILE_SIZE_MB} Mo.")
    if size == 0:
        raise ValueError("Le fichier est vide.")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    doc = Document(path.name, str(path), ext, SUPPORTED_EXT[ext], size, mime=mime)
    try:
        if ext in (".txt", ".md", ".markdown", ".py"):
            doc.text = _read_text_file(path)
        elif ext == ".json":
            raw = _read_text_file(path)
            try:
                doc.text = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
            except json.JSONDecodeError as e:
                doc.text, doc.note = raw, f"JSON invalide (ligne {e.lineno}) : contenu brut conservé."
        elif ext == ".csv":
            raw = _read_text_file(path)
            try:
                dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.reader(io.StringIO(raw), dialect))
            ncol = max((len(r) for r in rows), default=0)
            doc.text = f"CSV : {len(rows)} lignes × {ncol} colonnes\n" + _rows_to_text(rows)
        elif ext == ".xlsx":
            try:
                import openpyxl
            except ImportError:
                raise ValueError("Lecture XLSX impossible : installez openpyxl (pip install openpyxl).")
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            parts = []
            for ws in wb.worksheets:
                rows = [list(r) for r in ws.iter_rows(values_only=True, max_row=1001)]
                parts.append(f"## Feuille « {ws.title} »\n" + _rows_to_text(rows))
            wb.close()
            doc.text = "\n\n".join(parts)
        elif ext == ".docx":
            try:
                import docx  # python-docx
            except ImportError:
                raise ValueError("Lecture DOCX impossible : installez python-docx (pip install python-docx).")
            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs if p.text.strip()]
            for t in d.tables:
                for row in t.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
            doc.text = "\n".join(parts)
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                raise ValueError("Lecture PDF impossible : installez pypdf (pip install pypdf).")
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    raise ValueError("PDF protégé par mot de passe : impossible de le lire.")
            pages = []
            for i, pg in enumerate(reader.pages, 1):
                try:
                    pages.append(f"--- Page {i} ---\n{pg.extract_text() or ''}")
                except Exception:
                    pages.append(f"--- Page {i} --- (illisible)")
            doc.text = "\n".join(pages)
            useful = len(re.sub(r"--- Page \d+ ---|\s", "", doc.text))
            if useful < 40 * max(1, len(reader.pages)):
                doc.needs_vision, doc.data, doc.mime = True, path.read_bytes(), "application/pdf"
                doc.note = "PDF scanné ou peu de texte : utilisez « OCR Gemini » pour l'analyser."
        elif ext in (".jpg", ".jpeg", ".png"):
            doc.data, doc.needs_vision = path.read_bytes(), True
            doc.mime = "image/png" if ext == ".png" else "image/jpeg"
            doc.note = "Image : analyse possible via « OCR Gemini » ou en la joignant au chatbot."
    except ValueError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"Erreur de lecture de {path.name} : {type(e).__name__} — {e}")
    if len(doc.text) > MAX_DOC_CHARS:
        doc.text = doc.text[:MAX_DOC_CHARS]
        doc.note = (doc.note + " " if doc.note else "") + f"Texte tronqué à {MAX_DOC_CHARS:,} caractères."
    if not doc.text.strip() and not doc.needs_vision:
        doc.note = "Aucun texte exploitable trouvé dans ce fichier."
    return doc


OCR_PROMPT = ("Extrais fidèlement TOUT le texte visible de ce document (OCR), dans l'ordre de lecture, en "
              "conservant les titres, listes et tableaux en Markdown. Décris brièvement entre crochets les "
              "figures ou schémas importants. N'invente rien.")


def ocr_document(service: GeminiService, doc: Document) -> str:
    if not doc.data:
        raise GeminiError("Ce document ne contient pas de données image/PDF à analyser.")
    parts = [service.media_part(doc.data, doc.mime), service.text_part(OCR_PROMPT)]
    return service.generate([service.content("user", parts)], temperature=0)


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
