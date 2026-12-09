# -*- coding: utf-8 -*-
"""Page correction.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.enonce import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Correction
class CorrectionPage(Page):
    title = "Correction"
    subtitle = "Correction pédagogique question par question — navigation et exports"

    def __init__(self, app):
        super().__init__(app)
        self.source = "builtin"
        self.index = 0
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        # barre d'outils
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.src = ctk.CTkSegmentedButton(bar, values=["TP 9 (intégrée)", "Générée par Gemini"],
                                          command=self._src_changed, font=F(12), selected_color=C["accent"],
                                          selected_hover_color=C["accent_h"])
        self.src.set("TP 9 (intégrée)")
        self.src.pack(side="left")
        btn(bar, "◀", self.prev, kind="ghost", width=40).pack(side="left", padx=(14, 4))
        btn(bar, "▶", self.next, kind="ghost", width=40).pack(side="left", padx=4)
        btn(bar, "Tout afficher", self.show_all, kind="ghost", width=110).pack(side="left", padx=4)
        btn(bar, "Copier", lambda: app.copy(self.view.get_text()), kind="ghost", width=80).pack(side="left", padx=4)
        self.export_menu = ctk.CTkOptionMenu(bar, values=["Exporter…", "Texte (.txt)", "Markdown (.md)", "PDF (.pdf)",
                                                          "Projet complet (.zip)"],
                                             command=self.export, fg_color=C["accent"], button_color=C["accent_h"],
                                             button_hover_color=C["accent_h"], font=F(13, "bold"), width=200)
        self.export_menu.set("Exporter…")
        self.export_menu.pack(side="right")
        # navigation
        self.nav = ctk.CTkScrollableFrame(self, width=270, fg_color=C["side"], corner_radius=14,
                                          border_width=1, border_color=C["border"])
        self.nav.grid(row=1, column=0, sticky="nsw", padx=(0, 10))
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        self.head = ctk.CTkLabel(right, text="", font=F(13, "bold"), text_color=C["muted"], anchor="w")
        self.head.grid(row=0, column=0, sticky="ew", pady=(0, 6), padx=4)
        self.view = MarkdownView(right)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.nav_buttons: List[Any] = []

    def items(self) -> List[Dict[str, str]]:
        return CORRECTION_ITEMS if self.source == "builtin" else self.app.generated_items

    def _src_changed(self, v):
        self.set_source("builtin" if v.startswith("TP 9") else "gen")

    def set_source(self, s):
        if s == "gen" and not self.app.generated_items:
            self.src.set("TP 9 (intégrée)")
            self.app.toast("Aucune correction générée : importez un énoncé puis cliquez sur « Générer ».", "warn")
            s = "builtin"
        self.source = s
        self.src.set("TP 9 (intégrée)" if s == "builtin" else "Générée par Gemini")
        self.index = 0
        self.build_nav()
        self.select(0)

    def build_nav(self):
        for w in self.nav.winfo_children():
            w.destroy()
        self.nav_buttons = []
        last = None
        for i, it in enumerate(self.items()):
            if it["exercice"] != last:
                last = it["exercice"]
                ctk.CTkLabel(self.nav, text=last.upper(), font=F(11, "bold"), text_color=C["accent"],
                             anchor="w").pack(fill="x", padx=8, pady=(12, 2))
            b = ctk.CTkButton(self.nav, text=f"{it['id']}  ·  {it['titre']}", anchor="w", font=F(12), height=30,
                              fg_color="transparent", hover_color=C["hover"], text_color=C["text"],
                              corner_radius=8, command=lambda k=i: self.select(k))
            b.pack(fill="x", padx=4, pady=1)
            self.nav_buttons.append(b)

    def on_show(self):
        if not self.nav_buttons:
            self.build_nav()
            self.select(self.index)

    def select(self, k):
        items = self.items()
        if not items:
            return
        k = max(0, min(k, len(items) - 1))
        self.index = k
        for i, b in enumerate(self.nav_buttons):
            b.configure(fg_color=C["accent_soft"] if i == k else "transparent")
        it = items[k]
        self.head.configure(text=f"{it['exercice']}   ›   {it['id']} — {it['titre']}   ({k + 1}/{len(items)})")
        self.view.set_markdown(it["contenu"])

    def goto_exercise(self, name):
        self.set_source("builtin")
        self.app.show("correction")
        for i, it in enumerate(CORRECTION_ITEMS):
            if it["exercice"] == name:
                self.select(i)
                return

    def prev(self):
        self.select(self.index - 1)

    def next(self):
        self.select(self.index + 1)

    def show_all(self):
        self.head.configure(text="Correction complète")
        self.view.set_markdown(self.full_markdown())

    def full_markdown(self) -> str:
        if self.source == "builtin":
            return correction_markdown()
        return (f"# Correction générée par Gemini\n\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y}*\n\n"
                "> Correction produite par un modèle d'IA : à relire et vérifier.\n\n" + self.app.generated_md)

    def export(self, choice):
        self.export_menu.set("Exporter…")
        if choice == "Exporter…":
            return
        num = self.app.tp_info.get("numero", "X") if self.source == "gen" else TP_NUM
        base = f"TP{num}-correction"
        if choice.startswith("Projet"):
            path = filedialog.asksaveasfilename(defaultextension=".zip", initialfile="TP9_projet.zip",
                                                filetypes=[("Archive ZIP", "*.zip")])
            if path:
                self.app.run_task(lambda: export_project_zip(path),
                                  lambda _r: self.app.toast(f"Projet exporté : {Path(path).name}", "ok"), "Archive…")
            return
        ext = {"Texte": ".txt", "Markdown": ".md", "PDF": ".pdf"}[choice.split(" ")[0]]
        path = filedialog.asksaveasfilename(defaultextension=ext, initialfile=base + ext,
                                            filetypes=[(choice, "*" + ext)])
        if not path:
            return
        md = self.full_markdown()
        if ext == ".txt":
            self.app.safe(lambda: export_text(md, path), f"Exporté : {Path(path).name}")
        elif ext == ".md":
            self.app.safe(lambda: export_markdown(md, path), f"Exporté : {Path(path).name}")
        else:
            title = f"Correction TP {num}"
            self.app.run_task(lambda: export_pdf(md, path, title),
                              lambda _r: self.app.toast(f"PDF exporté : {Path(path).name}", "ok"), "Création du PDF…")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
