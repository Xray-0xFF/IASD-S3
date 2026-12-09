# -*- coding: utf-8 -*-
"""Page énoncé.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.dashboard import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Énoncé
class EnoncePage(Page):
    title = "Énoncé du TP"
    subtitle = "Sujet original — importez un autre énoncé pour le faire corriger par Gemini"

    def __init__(self, app):
        super().__init__(app)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 10))
        btn(bar, "Importer un autre énoncé", self.import_enonce, kind="ghost").pack(side="left", padx=(0, 6))
        btn(bar, "Revenir au TP 8", self.reset_tp, kind="ghost").pack(side="left", padx=6)
        self.gen_btn = btn(bar, "Générer la correction avec Gemini", self.generate_correction)
        self.gen_btn.pack(side="left", padx=6)
        btn(bar, "Copier", lambda: app.copy(app.enonce_text), kind="ghost", width=90).pack(side="right")
        self.view = MarkdownView(self)
        self.view.pack(fill="both", expand=True)

    def on_show(self):
        self.view.set_markdown(self.app.enonce_text)

    def reset_tp(self):
        self.app.set_enonce(ENONCE_TP, dict(TP_INFO), builtin=True)
        self.on_show()
        self.app.toast("Énoncé du TP 8 rétabli.", "ok")

    def import_enonce(self):
        p = filedialog.askopenfilename(title="Choisir un énoncé de TP", filetypes=[
            ("Énoncés", "*.pdf *.txt *.md *.docx"), ("Tous les fichiers", "*.*")])
        if not p:
            return

        def work():
            d = load_document(p)
            if d.needs_vision:
                if not self.app.service.has_key:
                    raise ValueError("Ce PDF semble scanné : configurez Gemini pour l'analyser par OCR.")
                d.text = ocr_document(self.app.service, d)
            if not d.text.strip():
                raise ValueError("Aucun texte exploitable dans cet énoncé.")
            meta = {"numero": "?", "titre": d.name, "matiere": "non précisé", "objectifs": [],
                    "nb_questions": "?", "formation": "", "enseignant": "", "exercices": []}
            if self.app.service.has_key:
                try:
                    m = extract_json(self.app.service.generate(METADATA_PROMPT + d.text[:20000], temperature=0,
                                                                json_mode=True))
                    if isinstance(m, dict):
                        meta.update({k: v for k, v in m.items() if v})
                except Exception:
                    pass
            return d, meta

        def done(res):
            d, meta = res
            self.app.set_enonce(d.text, meta, builtin=False, filename=d.name)
            self.on_show()
            self.app.toast(f"Énoncé « {d.name} » chargé. Cliquez sur « Générer la correction ».", "ok")

        self.app.run_task(work, done, "Lecture de l'énoncé…")

    def generate_correction(self):
        if not self.app.require_key():
            return
        text = self.app.enonce_text

        def work():
            return self.app.service.generate(GENERIC_CORRECTION_PROMPT + text, temperature=0.3)

        def done(md):
            self.app.generated_items = split_markdown_sections(md)
            self.app.generated_md = md
            self.app.pages["correction"].set_source("gen")
            self.app.show("correction")
            self.app.toast("Correction générée par Gemini. Vérifiez-la avant de l'utiliser.", "ok")

        self.app.run_task(work, done, "Gemini rédige la correction complète… (cela peut prendre une minute)")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
