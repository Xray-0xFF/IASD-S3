# -*- coding: utf-8 -*-
"""Interface : thème et widgets.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from reporting.exports import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# INTERFACE GRAPHIQUE (CustomTkinter) — thème, widgets réutilisables
# ===========================================================================
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import tkinter.font as tkfont
    import customtkinter as ctk
    GUI_AVAILABLE = True
    GUI_IMPORT_ERROR = ""
except Exception as _e:  # noqa: BLE001  (permet --selftest sans interface graphique)
    GUI_AVAILABLE = False
    GUI_IMPORT_ERROR = f"{type(_e).__name__}: {_e}"
    ctk = None  # type: ignore

C = {
    "bg": "#0c0f16", "side": "#11151f", "card": "#171c28", "card2": "#1d2333", "hover": "#252c40",
    "border": "#2a3247", "accent": "#7c5cff", "accent_h": "#6a48f0", "accent_soft": "#2a2350",
    "cyan": "#22d3ee", "ok": "#22c55e", "warn": "#f5a524", "err": "#f04f5f", "text": "#e8eaf2",
    "muted": "#8e97ab", "code_bg": "#0a0d13", "code_fg": "#d6deeb", "user_bg": "#1c2236",
}

FONT_UI = "Helvetica"
FONT_MONO = "Courier"


def pick_fonts(root) -> None:
    """Choisit des polices lisibles disponibles sur le système."""
    global FONT_UI, FONT_MONO
    try:
        fams = set(tkfont.families(root))
    except Exception:
        return
    for f in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial"):
        if f in fams:
            FONT_UI = f
            break
    for f in ("Cascadia Code", "Consolas", "JetBrains Mono", "SF Mono", "Menlo", "Ubuntu Mono",
              "DejaVu Sans Mono", "Courier New"):
        if f in fams:
            FONT_MONO = f
            break


def F(size: int = 13, weight: str = "normal"):
    return ctk.CTkFont(family=FONT_UI, size=size, weight=weight)


def tk_safe(s: str) -> str:
    """Tk (surtout sous Linux) gère mal les émojis hors BMP : on les remplace."""
    if IS_LINUX:
        return "".join(ch if ord(ch) <= 0xFFFF else "◆" for ch in s)
    return s


def card(master, **kw):
    kw.setdefault("fg_color", C["card"])
    kw.setdefault("corner_radius", 14)
    kw.setdefault("border_width", 1)
    kw.setdefault("border_color", C["border"])
    return ctk.CTkFrame(master, **kw)


def btn(master, text, command=None, kind="primary", width=None, **kw):
    styles = {
        "primary": dict(fg_color=C["accent"], hover_color=C["accent_h"], text_color="#ffffff"),
        "ghost": dict(fg_color=C["card2"], hover_color=C["hover"], text_color=C["text"],
                      border_width=1, border_color=C["border"]),
        "danger": dict(fg_color="#3a1820", hover_color="#552030", text_color="#ffb3bd",
                       border_width=1, border_color="#5a2633"),
        "success": dict(fg_color="#163a28", hover_color="#1d4d35", text_color="#a7f3c4",
                        border_width=1, border_color="#22573b"),
    }
    opts = dict(styles[kind], corner_radius=9, height=34, font=F(13, "bold" if kind == "primary" else "normal"))
    if width:
        opts["width"] = width
    opts.update(kw)
    return ctk.CTkButton(master, text=text, command=command, **opts)


class MarkdownView(ctk.CTkFrame if GUI_AVAILABLE else object):
    """Zone de texte en lecture seule qui affiche du Markdown (titres, listes, code, tableaux…)."""

    def __init__(self, master, font_size: int = 13, **kw):
        kw.setdefault("fg_color", C["card"])
        kw.setdefault("corner_radius", 14)
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", C["border"])
        super().__init__(master, **kw)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.fs = font_size
        self.text = tk.Text(self, wrap="word", width=20, height=5, bg=C["card"], fg=C["text"], bd=0, highlightthickness=0,
                            padx=22, pady=16, insertbackground=C["text"], selectbackground=C["accent"],
                            font=(FONT_UI, font_size), spacing1=2, spacing3=3, cursor="arrow")
        self.text.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        sb = ctk.CTkScrollbar(self, command=self.text.yview, button_color=C["border"],
                              button_hover_color=C["hover"])
        sb.grid(row=0, column=1, sticky="ns", padx=(0, 3), pady=6)
        self.text.configure(yscrollcommand=sb.set)
        hsb = ctk.CTkScrollbar(self, orientation="horizontal", command=self.text.xview, height=12,
                               button_color=C["border"], button_hover_color=C["hover"])
        hsb.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 3))
        self.text.configure(xscrollcommand=hsb.set)
        self._widgets: List[Any] = []
        self._setup_tags()
        # lecture seule mais sélection/copie possibles
        self.text.bind("<Key>", self._readonly)
        self.text.bind("<Button-3>", self._context_menu)
        self.text.bind("<Button-2>", self._context_menu)

    def _readonly(self, e):
        if (e.state & 0x4) and e.keysym.lower() in ("c", "a"):
            if e.keysym.lower() == "a":
                self.text.tag_add("sel", "1.0", "end")
                return "break"
            return None
        if e.keysym in ("Up", "Down", "Left", "Right", "Prior", "Next", "Home", "End"):
            return None
        return "break"

    def _context_menu(self, e):
        m = tk.Menu(self, tearoff=0, bg=C["card2"], fg=C["text"], activebackground=C["accent"])
        m.add_command(label="Copier la sélection", command=self.copy_selection)
        m.add_command(label="Tout copier", command=lambda: self._to_clip(self.get_text()))
        m.tk_popup(e.x_root, e.y_root)

    def copy_selection(self):
        try:
            self._to_clip(self.text.get("sel.first", "sel.last"))
        except tk.TclError:
            pass

    def _to_clip(self, s: str):
        self.clipboard_clear()
        self.clipboard_append(s)

    def _setup_tags(self):
        fs, t = self.fs, self.text
        t.tag_configure("h1", font=(FONT_UI, fs + 9, "bold"), foreground="#ffffff", spacing1=14, spacing3=8)
        t.tag_configure("h2", font=(FONT_UI, fs + 5, "bold"), foreground="#c9bcff", spacing1=12, spacing3=6)
        t.tag_configure("h3", font=(FONT_UI, fs + 2, "bold"), foreground=C["cyan"], spacing1=8, spacing3=4)
        t.tag_configure("bold", font=(FONT_UI, fs, "bold"), foreground="#ffffff")
        t.tag_configure("italic", font=(FONT_UI, fs, "italic"), foreground="#cfd5e3")
        t.tag_configure("icode", font=(FONT_MONO, fs - 1), foreground="#ffb86b", background="#221d33")
        t.tag_configure("math", font=(FONT_MONO, fs), foreground="#7ee0c3")
        t.tag_configure("code", font=(FONT_MONO, fs - 1), foreground=C["code_fg"], background=C["code_bg"],
                        lmargin1=18, lmargin2=18, rmargin=10, spacing1=0, spacing3=0, wrap="none")
        t.tag_configure("codelang", font=(FONT_MONO, fs - 3), foreground=C["muted"], background=C["code_bg"],
                        lmargin1=18)
        t.tag_configure("table", font=(FONT_MONO, fs - 2), foreground="#d7dbea", lmargin1=8, spacing1=0, spacing3=0,
                        wrap="none")
        t.tag_configure("table_h", font=(FONT_MONO, fs - 2, "bold"), foreground="#c9bcff", lmargin1=8, wrap="none")
        t.tag_configure("bullet", lmargin1=16, lmargin2=34)
        t.tag_configure("quote", lmargin1=20, lmargin2=20, foreground="#b8c0d4", font=(FONT_UI, fs, "italic"))
        t.tag_configure("hr", foreground=C["border"])
        t.tag_configure("muted", foreground=C["muted"], font=(FONT_UI, fs - 1))
        t.tag_configure("user_h", font=(FONT_UI, fs, "bold"), foreground=C["cyan"], spacing1=12)
        t.tag_configure("bot_h", font=(FONT_UI, fs, "bold"), foreground="#b9a6ff", spacing1=12)
        t.tag_configure("user", lmargin1=12, lmargin2=12, background=C["user_bg"], foreground="#eef1fa")
        t.tag_configure("err", foreground="#ff9aa6", font=(FONT_UI, fs, "bold"))
        t.tag_configure("ok", foreground="#86efac", font=(FONT_UI, fs, "bold"))
        t.tag_configure("stream", foreground="#dfe3ee")

    # -- API ----------------------------------------------------------------
    def clear(self):
        for w in self._widgets:
            try:
                w.destroy()
            except Exception:
                pass
        self._widgets.clear()
        self.text.delete("1.0", "end")

    def set_markdown(self, md: str):
        self.clear()
        self.render(md)
        self.text.yview_moveto(0)

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def insert(self, s: str, *tags):
        self.text.insert("end", tk_safe(s), tags)

    def add_widget(self, widget):
        self.text.window_create("end", window=widget, padx=4, pady=4)
        self._widgets.append(widget)

    def see_end(self):
        self.text.see("end")

    def _inline(self, s: str, base: Tuple[str, ...] = ()):
        pat = re.compile(r"(\*\*[^*\n]+?\*\*|__[^_\n]+?__|`[^`\n]+`|\$\$?[^$\n]+?\$\$?|"
                         r"(?<![\w*])\*(?!\s)[^*\n]+?\*(?![\w*])|\[[^\]\n]+\]\([^)\n]+\))")
        pos = 0
        for m in pat.finditer(s):
            if m.start() > pos:
                self.insert(s[pos:m.start()], *base)
            tok = m.group(0)
            if tok.startswith("**") or tok.startswith("__"):
                self.insert(tok[2:-2], *(base + ("bold",)))
            elif tok.startswith("`"):
                self.insert(tok[1:-1], *(base + ("icode",)))
            elif tok.startswith("$"):
                self.insert(tok.strip("$"), *(base + ("math",)))
            elif tok.startswith("["):
                lm = re.match(r"\[([^\]]+)\]\(([^)]+)\)", tok)
                self.insert(f"{lm.group(1)} ({lm.group(2)})", *(base + ("icode",)))
            else:
                self.insert(tok[1:-1], *(base + ("italic",)))
            pos = m.end()
        if pos < len(s):
            self.insert(s[pos:], *base)

    def _table(self, rows: List[List[str]]):
        import textwrap
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]
        clean = [[re.sub(r"\*\*|`", "", c) for c in r] for r in rows]
        avail = max(60, int(self.text.winfo_width() / max(6, self.fs * 0.62)) - 6) if self.text.winfo_width() > 50 else 110
        natural = [max(len(r[i]) for r in clean) for i in range(ncol)]
        widths = natural[:]
        while sum(widths) + 3 * ncol > avail and max(widths) > 8:
            j = widths.index(max(widths))
            widths[j] -= 1
        sep = "─┼─".join("─" * w for w in widths)
        for ri, r in enumerate(clean):
            wrapped = [textwrap.wrap(c, w) or [""] for c, w in zip(r, widths)]
            for li in range(max(len(x) for x in wrapped)):
                line = " │ ".join((x[li] if li < len(x) else "").ljust(w) for x, w in zip(wrapped, widths))
                self.insert(line + "\n", "table_h" if ri == 0 else "table")
            if ri == 0:
                self.insert(sep + "\n", "table")
        self.insert("\n")

    def render(self, md: str):
        lines = md.replace("\r\n", "\n").split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            st = line.strip()
            if st.startswith("```"):
                lang = st[3:].strip()
                buf = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    buf.append(lines[i])
                    i += 1
                i += 1
                self.insert(f" {lang or 'code'}\n", "codelang")
                self.insert("\n".join(buf) + "\n", "code")
                self.insert("\n")
                continue
            if st.startswith("|") and st.count("|") >= 2:
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    r = lines[i].strip().strip("|")
                    if not re.match(r"^\s*:?-{2,}", r):
                        rows.append([c.strip() for c in r.split("|")])
                    i += 1
                self._table(rows)
                continue
            m = re.match(r"^(#{1,6})\s+(.*)", st)
            if m:
                lvl = min(3, len(m.group(1)))
                self.insert(re.sub(r"\*\*", "", m.group(2)) + "\n", f"h{lvl}")
            elif re.match(r"^[-*+•]\s+", st):
                indent = "    " * min(3, (len(line) - len(line.lstrip())) // 2)
                while (i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip()
                       and not re.match(r"^\s*([-*+•]\s|\d+[\.\)]\s|#|\||```|>)", lines[i + 1])):
                    i += 1
                    st += " " + lines[i].strip()
                self.insert(f"{indent}  •  ", "bullet")
                self._inline(re.sub(r"^[-*+•]\s+", "", st), ("bullet",))
                self.insert("\n", "bullet")
            elif re.match(r"^\d+[\.\)]\s+", st):
                num = re.match(r"^(\d+)", st).group(1)
                self.insert(f"  {num}. ", "bullet", "bold")
                self._inline(re.sub(r"^\d+[\.\)]\s+", "", st), ("bullet",))
                self.insert("\n", "bullet")
            elif st.startswith(">"):
                self._inline("▎ " + st.lstrip("> "), ("quote",))
                self.insert("\n")
            elif st in ("---", "***", "___"):
                self.insert("─" * 60 + "\n", "hr")
            elif st:
                para = [line.rstrip()]
                while (i + 1 < len(lines) and lines[i + 1].strip() and not re.match(
                        r"^\s*(#{1,6}\s|[-*+•]\s|\d+[\.\)]\s|\||```|>|---|\*\*\*|___)", lines[i + 1])):
                    i += 1
                    para.append(lines[i].strip())
                self._inline(" ".join(para))
                self.insert("\n")
            else:
                self.insert("\n")
            i += 1


class StatusDot(ctk.CTkFrame if GUI_AVAILABLE else object):
    def __init__(self, master, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self.dot = ctk.CTkLabel(self, text="●", font=F(14), text_color=C["muted"], width=14)
        self.dot.pack(side="left")
        self.lbl = ctk.CTkLabel(self, text="", font=F(12), text_color=C["muted"])
        self.lbl.pack(side="left", padx=(4, 0))

    def set(self, text: str, state: str):
        col = {"ok": C["ok"], "warn": C["warn"], "err": C["err"], "idle": C["muted"]}.get(state, C["muted"])
        self.dot.configure(text_color=col)
        self.lbl.configure(text=text, text_color=col if state != "idle" else C["muted"])


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
