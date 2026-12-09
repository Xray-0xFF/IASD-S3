# -*- coding: utf-8 -*-
"""Page documents.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.chat_page import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Documents
class DocsPage(Page):
    title = "Documents"
    subtitle = "Importez PDF, TXT, MD, DOCX, CSV, XLSX, PY, JSON, JPG, PNG — utilisables par le chatbot et le Document Agent"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(0, weight=3, uniform="d")
        self.grid_columnconfigure(1, weight=2, uniform="d")
        self.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        btn(bar, "＋ Importer des fichiers", self.import_files, width=200).pack(side="left")
        btn(bar, "Tout supprimer", self.delete_all, kind="danger", width=130).pack(side="left", padx=8)
        self.count = ctk.CTkLabel(bar, text="", font=F(12), text_color=C["muted"])
        self.count.pack(side="right")
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["side"], corner_radius=14, border_width=1,
                                           border_color=C["border"])
        self.list.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self.list.grid_columnconfigure(0, weight=1)
        right = card(self)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        self.prev_title = ctk.CTkLabel(right, text="Aperçu", font=F(14, "bold"), anchor="w")
        self.prev_title.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        self.preview = MarkdownView(right, font_size=12, border_width=0)
        self.preview.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.img_label = ctk.CTkLabel(right, text="")
        self._img_ref = None

    def on_show(self):
        self.refresh()

    def refresh(self):
        for w in self.list.winfo_children():
            w.destroy()
        docs = self.app.docs
        self.count.configure(text=f"{len(docs)} document(s) — max {MAX_FILE_SIZE_MB} Mo par fichier")
        if not docs:
            ctk.CTkLabel(self.list, text="Aucun document importé.\nCliquez sur « Importer des fichiers ».",
                         font=F(13), text_color=C["muted"]).grid(row=0, column=0, pady=40)
            return
        for i, d in enumerate(docs):
            row = ctk.CTkFrame(self.list, fg_color=C["card"], corner_radius=12, border_width=1,
                               border_color=C["border"])
            row.grid(row=i, column=0, sticky="ew", padx=6, pady=4)
            row.grid_columnconfigure(1, weight=1)
            badge = ctk.CTkLabel(row, text=d.ext.strip(".").upper()[:4], width=46, height=46, corner_radius=10,
                                 fg_color=C["accent_soft"], text_color="#cbbfff", font=F(11, "bold"))
            badge.grid(row=0, column=0, rowspan=2, padx=10, pady=10)
            ctk.CTkLabel(row, text=d.name, font=F(13, "bold"), anchor="w").grid(row=0, column=1, sticky="ew", pady=(10, 0))
            info = f"{d.kind} · {d.size_label} · {len(d.text):,} caractères · ajouté {d.added}"
            if d.note:
                info += f"\n{d.note}"
            ctk.CTkLabel(row, text=info, font=F(11), text_color=C["warn"] if d.note else C["muted"], anchor="w",
                         justify="left", wraplength=300).grid(row=1, column=1, sticky="ew", pady=(0, 10))
            acts = ctk.CTkFrame(row, fg_color="transparent")
            acts.grid(row=0, column=2, rowspan=2, padx=8)
            sw1 = ctk.CTkSwitch(acts, text="Chat", width=70, font=F(11), progress_color=C["accent"],
                                command=lambda dd=d, s=None: None)
            sw1.configure(command=lambda dd=d, s=sw1: setattr(dd, "active", bool(s.get())))
            sw1.select() if d.active else sw1.deselect()
            sw1.grid(row=0, column=0, padx=2)
            sw2 = ctk.CTkSwitch(acts, text="Base agent", width=100, font=F(11), progress_color=C["cyan"])
            sw2.configure(command=lambda dd=d, s=sw2: self._kb(dd, s))
            sw2.select() if d.in_kb else sw2.deselect()
            sw2.grid(row=0, column=1, padx=2)
            b = ctk.CTkFrame(acts, fg_color="transparent")
            b.grid(row=1, column=0, columnspan=2, pady=(4, 0))
            btn(b, "Voir", lambda dd=d: self.show(dd), kind="ghost", width=56, height=28).pack(side="left", padx=2)
            if d.needs_vision:
                btn(b, "OCR Gemini", lambda dd=d: self.ocr(dd), kind="success", width=96, height=28).pack(side="left", padx=2)
            btn(b, "Supprimer", lambda dd=d: self.delete(dd), kind="danger", width=84, height=28).pack(side="left", padx=2)

    def _kb(self, d, s):
        if s.get() and not d.text.strip():
            s.deselect()
            self.app.toast("Ce document n'a pas de texte : lancez d'abord l'OCR Gemini.", "warn")
            return
        d.in_kb = bool(s.get())
        self.app.toast(f"« {d.name} » {'ajouté à' if d.in_kb else 'retiré de'} la base du Document Agent.", "ok")

    def import_files(self):
        paths = filedialog.askopenfilenames(title="Importer des documents", filetypes=[
            ("Documents pris en charge", " ".join("*" + e for e in SUPPORTED_EXT)), ("Tous les fichiers", "*.*")])
        if not paths:
            return

        def work():
            ok, errs = [], []
            for p in paths:
                try:
                    ok.append(load_document(p))
                except ValueError as e:
                    errs.append(f"{Path(p).name} : {e}")
            return ok, errs

        def done(res):
            ok, errs = res
            existing = {d.path for d in self.app.docs}
            for d in ok:
                if d.path in existing:
                    self.app.docs = [x for x in self.app.docs if x.path != d.path]
                self.app.docs.append(d)
            self.refresh()
            if ok:
                self.show(ok[-1])
                self.app.toast(f"{len(ok)} document(s) importé(s).", "ok")
            if errs:
                messagebox.showwarning("Import partiel", "Certains fichiers n'ont pas pu être importés :\n\n" +
                                       "\n".join(errs))

        self.app.run_task(work, done, "Lecture des documents…")

    def show(self, d: Document):
        self.prev_title.configure(text=f"Aperçu — {d.name}")
        self.img_label.grid_forget()
        if d.ext in (".png", ".jpg", ".jpeg") and d.data:
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(d.data))
                im.thumbnail((520, 340))
                self._img_ref = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                self.img_label.configure(image=self._img_ref, text="")
                self.img_label.grid(row=2, column=0, pady=8)
            except Exception:
                pass
        body = d.text.strip() or "*(aucun texte extrait — utilisez « OCR Gemini » pour analyser ce document)*"
        if d.ext in (".py", ".json", ".csv") or d.ext == ".xlsx":
            lang = {".py": "python", ".json": "json"}.get(d.ext, "text")
            body = f"```{lang}\n{d.text[:40000]}\n```"
        elif len(body) > 40000:
            body = body[:40000] + "\n\n*(aperçu limité aux 40 000 premiers caractères)*"
        self.preview.set_markdown(body)

    def ocr(self, d: Document):
        if not self.app.require_key():
            return

        def done(text):
            d.text = text
            d.note = "Texte extrait par Gemini (OCR / analyse multimodale)."
            self.refresh()
            self.show(d)
            self.app.toast("Analyse Gemini terminée.", "ok")

        self.app.run_task(lambda: ocr_document(self.app.service, d), done, f"Analyse de {d.name} par Gemini…")

    def delete(self, d: Document):
        if messagebox.askyesno("Supprimer", f"Retirer « {d.name} » de l'application ?\n(le fichier sur le disque "
                                            "n'est pas supprimé)"):
            self.app.docs = [x for x in self.app.docs if x is not d]
            self.preview.clear()
            self.img_label.grid_forget()
            self.refresh()

    def delete_all(self):
        if self.app.docs and messagebox.askyesno("Tout supprimer", "Retirer tous les documents importés ?"):
            self.app.docs = []
            self.preview.clear()
            self.img_label.grid_forget()
            self.refresh()


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
