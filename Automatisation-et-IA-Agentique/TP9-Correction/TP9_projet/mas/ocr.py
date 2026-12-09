# -*- coding: utf-8 -*-
"""TP 9 — documents propres au TP 9, planning scanné, OCR et analyse de planning.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp8.gemini_agent import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# TP 9 — SYSTÈME MULTI-AGENTS (réutilise les composants des TP 7 et TP 8)
# ===========================================================================

# --- Documents de démonstration propres au TP 9 (fictifs, clairement signalés) ---
TP9_DEMO_DOCS: List[Dict[str, str]] = load_documents("tp9")

# --- Planning scanné de démonstration (l'annexe A n'est pas fournie dans le PDF) ---
DEMO_PLANNING_LABEL = "Planning provisoire transmis par un groupe (source non validée) — IMAGE DE DÉMONSTRATION"
DEMO_PLANNING_LINES = [
    ("PLANNING PROVISOIRE - S3 (transmis par le groupe, non valide)", None),
    ("Cours              Jour     Debut    Fin", None),
    ("AI Agentic         Lundi    9h00     12h00", None),
    ("Machine Learning   Lundi    13h00    15h00", None),
    ("Deep Learning      Mardi    14h00    17h00", "smudge_end"),   # heure de fin rendue illisible
]
# Transcription de référence de l'image de démonstration : utilisée UNIQUEMENT en mode
# « démonstration hors-ligne » quand aucun moteur OCR n'est disponible (clairement signalé).
DEMO_PLANNING_REFERENCE = """PLANNING PROVISOIRE - S3 (transmis par le groupe, non valide)
Cours Jour Debut Fin
AI Agentic Lundi 9h00 12h00
Machine Learning Lundi 13h00 15h00
Deep Learning Mardi 14h00 ??"""


DEMO_IMAGE_PATH = DATA_DIR / "planning_provisoire_DEMO.png"
ANNEX_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".pdf")


def annex_image_path() -> Optional[Path]:
    """Image réelle de l'annexe A si elle a été déposée dans data/annexe_A/ (sinon None)."""
    if ANNEX_DIR.exists():
        for p in sorted(ANNEX_DIR.iterdir()):
            if p.suffix.lower() in ANNEX_IMAGE_EXT:
                return p
    return None


def make_demo_planning_image() -> bytes:
    """Image PNG « scannée » du planning provisoire de démonstration (fictif) : lue dans data/ ou générée."""
    if DEMO_IMAGE_PATH.exists():
        return DEMO_IMAGE_PATH.read_bytes()
    return generate_demo_planning_image()


def generate_demo_planning_image() -> bytes:
    """Génère l'image PNG « scannée » du planning provisoire de démonstration (fictif)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import random
    rnd = random.Random(7)
    W, H = 1100, 520
    img = Image.new("L", (W, H), 238)
    d = ImageDraw.Draw(img)

    def font(sz, mono=False):
        for p in (["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf",
                   "/System/Library/Fonts/Menlo.ttc"] if mono else
                  ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        try:
            return ImageFont.load_default(size=sz)
        except TypeError:
            return ImageFont.load_default()

    d.text((40, 30), DEMO_PLANNING_LINES[0][0], fill=20, font=font(30))
    d.line((40, 80, W - 40, 80), fill=60, width=2)
    y = 110
    for text, flag in DEMO_PLANNING_LINES[1:]:
        d.text((50, y), text, fill=25, font=font(34, mono=True))
        if flag == "smudge_end":
            x0 = 50 + int(len("Deep Learning      Mardi    14h00    ") * 20.5)
            for _ in range(260):
                cx, cy = x0 + rnd.randint(-10, 110), y + rnd.randint(-6, 40)
                r = rnd.randint(3, 9)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rnd.randint(70, 120))
        y += 80
    d.text((50, H - 60), "Document de demonstration genere par le projet TP 9 (fictif)", fill=90, font=font(18))
    for _ in range(4500):
        x, yy = rnd.randrange(W), rnd.randrange(H)
        img.putpixel((x, yy), rnd.randint(120, 255))
    img = img.rotate(0.8, fillcolor=238, expand=False).filter(ImageFilter.GaussianBlur(0.6))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# --- Analyse de texte de planning (utilisée pour l'OCR et pour les documents) ---
_TIME_RE = re.compile(r"(?<![\d])([01]?\d|2[0-3])\s*(?:[hH:]\s*([0-5]\d)?)(?![\d])")


def _parse_time(tok: str) -> Optional[float]:
    m = _TIME_RE.fullmatch(tok.strip())
    if not m:
        return None
    return int(m.group(1)) + (int(m.group(2)) / 60 if m.group(2) else 0)


def parse_planning_text(raw: str, provenance: str, known_courses: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Transforme un texte de planning en entrées {course, day, start, end} avec champs incertains.

    Règle D.1 : une valeur illisible n'est JAMAIS complétée ; elle vaut None et est listée dans « uncertain ».
    """
    known = known_courses or list(DATA["courses"])
    entries = []
    for line in raw.splitlines():
        norm = normalize_text(line)
        if not norm or "planning" in norm or ("cours" in norm and "jour" in norm):
            continue
        course = next((c for c in known if normalize_text(c) in norm), None)
        uncertain = []
        if course is None:
            words = norm.split()
            cand = difflib.get_close_matches(" ".join(words[:2]), [normalize_text(c) for c in known], n=1, cutoff=0.75)
            if cand:
                course = next(c for c in known if normalize_text(c) == cand[0])
                uncertain.append("course")
            else:
                continue
        day = None
        for w in norm.split():
            if w in DAY_ALIASES and len(w) > 3:
                day = DAY_ALIASES[w]
                break
        if day is None:
            uncertain.append("day")
        rest = line
        for c in known:
            rest = re.sub(re.escape(c), " ", rest, flags=re.I)
        times = [int(m.group(1)) + (int(m.group(2)) / 60 if m.group(2) else 0)
                 for m in _TIME_RE.finditer(rest) if ("h" in m.group(0).lower() or ":" in m.group(0))]
        start = times[0] if len(times) >= 1 else None
        end = times[1] if len(times) >= 2 else None
        if start is None:
            uncertain.append("start")
        if end is None:
            uncertain.append("end")
        if start is not None and end is not None and start >= end:
            uncertain += ["start", "end"]
            start = end = None
        conf = round(1 - 0.25 * len(set(uncertain)), 2)
        entries.append({"course": course, "day": day, "start": start, "end": end, "uncertain": sorted(set(uncertain)),
                        "confidence": max(conf, 0.0), "provenance": provenance, "raw_line": line.strip()})
    return entries


OCR_VISION_PROMPT = """Tu es un agent OCR. Lis ce planning scanné.
1. Recopie TOUT le texte visible, tel quel, dans "raw_text".
2. Structure chaque ligne de cours dans "entries" : course, day (en anglais : Monday...), start, end
   (heures décimales, ex. 13.5 pour 13h30).
3. Si une valeur est illisible, masquée ou incertaine : mets null et ajoute le nom du champ dans "uncertain".
   NE DEVINE JAMAIS une valeur.
4. "document_label" : titre ou nature du document tel qu'écrit (ex. « planning provisoire »).
Réponds en JSON : {"raw_text": "...", "document_label": "...", "entries": [{"course": "...", "day": "...",
"start": 9, "end": 12, "uncertain": [], "confidence": 0.9}]}"""


def ocr_with_tesseract(data: bytes) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise RuntimeError("Tesseract n'est pas installé sur cet ordinateur.")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "img.png")
        Path(p).write_bytes(data)
        langs = "fra+eng"
        try:
            avail = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=20).stdout
            langs = "+".join(l for l in ("fra", "eng") if l in avail.split()) or "eng"
        except Exception:
            pass
        out = subprocess.run([exe, p, "stdout", "-l", langs, "--psm", "6"], capture_output=True, text=True, timeout=120)
        if out.returncode != 0:
            raise RuntimeError("Échec de Tesseract : " + out.stderr.strip()[:200])
        return out.stdout


def _to_hour(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return _parse_time(str(v))


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
