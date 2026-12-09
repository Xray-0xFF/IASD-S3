# -*- coding: utf-8 -*-
"""Exports TXT, Markdown, PDF et archive du projet.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from services.generic_correction import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# EXPORTS : TXT, MARKDOWN, PDF, SCRIPT PYTHON
# ===========================================================================
def markdown_to_plain(md: str) -> str:
    out = []
    for line in md.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            title = m.group(2).strip()
            out.append("")
            out.append(title.upper() if len(m.group(1)) == 1 else title)
            out.append(("=" if len(m.group(1)) == 1 else "-") * min(len(title), 80))
            continue
        if line.strip().startswith("```"):
            continue
        if re.match(r"^\|?\s*-{3,}", line.strip()):
            continue
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"(?<!\*)\*(?!\s)(.+?)\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        out.append(line)
    return "\n".join(out).strip() + "\n"


def export_text(md: str, path: str) -> None:
    Path(path).write_text(markdown_to_plain(md), encoding="utf-8")


def export_markdown(md: str, path: str) -> None:
    Path(path).write_text(md, encoding="utf-8")


def _find_ttf() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    candidates = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consola.ttf"),
        ("/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/System/Library/Fonts/Supplemental/Courier New.ttf"),
    ]
    for reg, bold, mono in candidates:
        if Path(reg).exists():
            return reg, bold if Path(bold).exists() else reg, mono if Path(mono).exists() else None
    return None, None, None


def export_pdf(md: str, path: str, title: str = "Correction") -> None:
    """Export PDF via reportlab (titres, listes, tableaux et blocs de code)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                        TableStyle)
    except ImportError:
        raise ValueError("Export PDF impossible : installez reportlab (pip install reportlab).")
    font, bold, mono = "Helvetica", "Helvetica-Bold", "Courier"
    reg, bld, mn = _find_ttf()
    if reg:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont("UFont", reg))
            pdfmetrics.registerFont(TTFont("UFont-Bold", bld))
            font, bold = "UFont", "UFont-Bold"
            if mn:
                pdfmetrics.registerFont(TTFont("UMono", mn))
                mono = "UMono"
        except Exception:
            font, bold, mono = "Helvetica", "Helvetica-Bold", "Courier"
    unicode_ok = font != "Helvetica"

    def clean(s: str) -> str:
        if not unicode_ok:
            s = s.encode("latin-1", "replace").decode("latin-1")
        return "".join(ch for ch in s if ord(ch) <= 0xFFFF)

    def inline(s: str) -> str:
        s = clean(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        s = re.sub(r"\*\*(.+?)\*\*", rf'<font name="{bold}">\1</font>', s)
        s = re.sub(r"`([^`]+)`", rf'<font name="{mono}" color="#5b3fd6">\1</font>', s)
        s = re.sub(r"(?<![\*\w])\*(?!\s)([^*]+?)\*", r"<i>\1</i>", s)
        return s

    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName=font, fontSize=10, leading=14)
    h = {1: ParagraphStyle("h1", parent=base, fontName=bold, fontSize=16, leading=20, spaceBefore=12,
                           spaceAfter=6, textColor=colors.HexColor("#3b2a8f")),
         2: ParagraphStyle("h2", parent=base, fontName=bold, fontSize=13, leading=17, spaceBefore=10,
                           spaceAfter=4, textColor=colors.HexColor("#4c37b5")),
         3: ParagraphStyle("h3", parent=base, fontName=bold, fontSize=11, leading=15, spaceBefore=6)}
    bullet = ParagraphStyle("bl", parent=base, leftIndent=14, bulletIndent=4)
    code = ParagraphStyle("c", parent=base, fontName=mono, fontSize=8, leading=10,
                          backColor=colors.HexColor("#f2f0fa"), borderPadding=5, leftIndent=4)
    cell = ParagraphStyle("cell", parent=base, fontSize=8, leading=10)
    titre = ParagraphStyle("t", parent=h[1], fontSize=20, alignment=TA_CENTER, leading=24)

    story: List[Any] = [Paragraph(inline(title), titre),
                        Paragraph(inline(f"{STUDENT_NAME} — {datetime.now():%d/%m/%Y}"),
                                  ParagraphStyle("s", parent=base, alignment=TA_CENTER)), Spacer(1, 12)]
    lines = md.splitlines()
    i = 0
    width = A4[0] - 4 * cm
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        if st.startswith("```"):
            j, buf = i + 1, []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(clean(lines[j]))
                j += 1
            story.append(Preformatted("\n".join(buf), code))
            story.append(Spacer(1, 6))
            i = j + 1
            continue
        if st.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = lines[i].strip().strip("|")
                if not re.match(r"^\s*:?-{2,}", r):
                    rows.append([Paragraph(inline(c.strip()), cell) for c in r.split("|")])
                i += 1
            if rows:
                ncol = max(len(r) for r in rows)
                rows = [r + [Paragraph("", cell)] * (ncol - len(r)) for r in rows]
                t = Table(rows, colWidths=[width / ncol] * ncol, repeatRows=1)
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b9b2dd")),
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7e2fb")),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(t)
                story.append(Spacer(1, 6))
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", st)
        if m:
            story.append(Paragraph(inline(m.group(2)), h[min(3, len(m.group(1)))]))
        elif re.match(r"^[-*•]\s+", st):
            story.append(Paragraph(inline(re.sub(r"^[-*•]\s+", "", st)), bullet, bulletText="•"))
        elif re.match(r"^\d+[\.\)]\s+", st):
            num = re.match(r"^(\d+)", st).group(1)
            story.append(Paragraph(inline(re.sub(r"^\d+[\.\)]\s+", "", st)), bullet, bulletText=f"{num}."))
        elif st == "---":
            story.append(Spacer(1, 8))
        elif st.startswith(">"):
            story.append(Paragraph("<i>" + inline(st.lstrip("> ")) + "</i>", bullet))
        elif st:
            para = [st]
            while i + 1 < len(lines):
                nx = lines[i + 1].strip()
                if not nx or re.match(r"^(#{1,6}\s|[-*•]\s|\d+[\.\)]\s|\||```|>|---)", nx):
                    break
                para.append(nx)
                i += 1
            story.append(Paragraph(inline(" ".join(para)), base))
        else:
            story.append(Spacer(1, 4))
        i += 1

    def footer(canvas, docx_):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(2 * cm, 1.2 * cm, clean(f"{title[:80]} — {STUDENT_NAME}"))
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {docx_.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title=clean(title), author=STUDENT_NAME)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# --- Export du projet complet (archive ZIP) ----------------------------------------
def export_project_zip(path: str) -> str:
    """Crée une archive ZIP du projet (code, données, tests, documentation), sans caches ni sorties."""
    import zipfile
    root = PROJECT_ROOT
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root)
            if p.is_dir() or "__pycache__" in rel.parts or rel.parts[0] in ("output",) or p.suffix == ".pyc":
                continue
            z.write(p, Path(root.name) / rel)
    return path


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
