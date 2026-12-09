# -*- coding: utf-8 -*-
"""Page tableau de bord.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.base import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Dashboard
class DashboardPage(Page):
    title = "Tableau de bord"
    subtitle = "Vue d'ensemble du TP, de l'agent et de l'assistant Gemini"

    def __init__(self, app):
        super().__init__(app)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        sc.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="c")
        self.sc = sc
        # bandeau
        hero = ctk.CTkFrame(sc, fg_color=C["accent_soft"], corner_radius=18, border_width=1, border_color="#3d3380")
        hero.grid(row=0, column=0, columnspan=4, sticky="ew", padx=4, pady=(4, 14))
        hero.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(hero, text=f"Bonjour, {STUDENT_NAME}", font=F(24, "bold"), text_color="#ffffff",
                     anchor="w").grid(row=0, column=0, sticky="w", padx=24, pady=(20, 2))
        self.hero_title = ctk.CTkLabel(hero, text="", font=F(15), text_color="#d9d2ff", anchor="w",
                                       justify="left", wraplength=820)
        self.hero_title.grid(row=1, column=0, sticky="w", padx=24)
        self.hero_sub = ctk.CTkLabel(hero, text="", font=F(12), text_color="#a99ee8", anchor="w")
        self.hero_sub.grid(row=2, column=0, sticky="w", padx=24, pady=(2, 16))
        actions = ctk.CTkFrame(hero, fg_color="transparent")
        actions.grid(row=0, column=1, rowspan=3, padx=20)
        btn(actions, "Voir la correction", lambda: app.show("correction"), width=170).pack(pady=4)
        btn(actions, "Ouvrir le chatbot", lambda: app.show("chat"), kind="ghost", width=170).pack(pady=4)
        # cartes statistiques
        self.stats = {}
        for col, (key, label) in enumerate([("numero", "TP n°"), ("questions", "Questions corrigées"),
                                            ("docs", "Documents importés"), ("api", "API Gemini")]):
            c = card(sc)
            c.grid(row=1, column=col, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(c, text=label.upper(), font=F(11, "bold"), text_color=C["muted"]).pack(
                anchor="w", padx=18, pady=(14, 0))
            v = ctk.CTkLabel(c, text="—", font=F(26, "bold"), text_color="#ffffff")
            v.pack(anchor="w", padx=18, pady=(2, 14))
            self.stats[key] = v
        # infos
        info = card(sc)
        info.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(info, text="Informations du TP", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        self.info_box = ctk.CTkFrame(info, fg_color="transparent")
        self.info_box.pack(fill="x", padx=18, pady=(0, 14))
        obj = card(sc)
        obj.grid(row=2, column=2, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(obj, text="Objectifs", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        self.obj_box = ctk.CTkFrame(obj, fg_color="transparent")
        self.obj_box.pack(fill="x", padx=18, pady=(0, 14))
        # exercices
        ex = card(sc)
        ex.grid(row=3, column=0, columnspan=4, sticky="nsew", padx=4, pady=(0, 10))
        ctk.CTkLabel(ex, text="Exercices — cliquez pour ouvrir la correction", font=F(16, "bold")).pack(
            anchor="w", padx=18, pady=(14, 8))
        self.ex_box = ctk.CTkFrame(ex, fg_color="transparent")
        self.ex_box.pack(fill="x", padx=14, pady=(0, 14))
        # agent
        ag = card(sc)
        ag.grid(row=4, column=0, columnspan=4, sticky="nsew", padx=4, pady=(0, 10))
        ctk.CTkLabel(ag, text=f"Système : {MAS_NAME}", font=F(16, "bold")).pack(anchor="w", padx=18, pady=(14, 2))
        ctk.CTkLabel(ag, text=MAS_MISSION, font=F(13), text_color=C["muted"], wraplength=1000,
                     justify="left").pack(anchor="w", padx=18)
        row = ctk.CTkFrame(ag, fg_color="transparent")
        row.pack(anchor="w", padx=14, pady=12)
        btn(row, "Ouvrir le système multi-agents", lambda: app.show("lab")).pack(side="left", padx=4)
        btn(row, "Consulter l'énoncé", lambda: app.show("enonce"), kind="ghost").pack(side="left", padx=4)
        btn(row, "Configurer Gemini", lambda: app.show("settings"), kind="ghost").pack(side="left", padx=4)

    def on_show(self):
        info = self.app.tp_info
        self.hero_title.configure(text=f"TP {info.get('numero', '?')} — {info.get('titre', '')}")
        self.hero_sub.configure(text=f"{info.get('formation', '')}   ·   {info.get('matiere', '')}   ·   "
                                     f"{info.get('enseignant', '')}")
        self.stats["numero"].configure(text=str(info.get("numero", "?")))
        self.stats["questions"].configure(text=str(info.get("nb_questions", "?")))
        self.stats["docs"].configure(text=str(len(self.app.docs)))
        st = self.app.service.status
        col = {"connecté": C["ok"], "erreur": C["err"], "configuré": C["warn"]}.get(st, C["muted"])
        self.stats["api"].configure(text=st.capitalize(), text_color=col)
        for box in (self.info_box, self.obj_box, self.ex_box):
            for w in box.winfo_children():
                w.destroy()
        for k, lab in (("matiere", "Matière"), ("formation", "Formation"), ("enseignant", "Enseignant"),
                       ("titre", "Titre")):
            r = ctk.CTkFrame(self.info_box, fg_color="transparent")
            r.pack(fill="x", pady=2)
            ctk.CTkLabel(r, text=lab, width=100, anchor="w", font=F(12, "bold"), text_color=C["muted"]).pack(side="left")
            ctk.CTkLabel(r, text=str(info.get(k, "non précisé")), anchor="w", justify="left", wraplength=360,
                         font=F(13)).pack(side="left", fill="x")
        for o in info.get("objectifs", []) or ["non précisé"]:
            ctk.CTkLabel(self.obj_box, text="›  " + o, anchor="w", justify="left", wraplength=440,
                         font=F(13)).pack(fill="x", pady=1)
        exs = info.get("exercices") or []
        for i, (name, titre, qs) in enumerate(exs):
            f = ctk.CTkFrame(self.ex_box, fg_color=C["card2"], corner_radius=12, border_width=1,
                             border_color=C["border"], cursor="hand2")
            f.grid(row=0, column=i, padx=4, sticky="nsew")
            self.ex_box.grid_columnconfigure(i, weight=1, uniform="e")
            labs = [ctk.CTkLabel(f, text=name, font=F(13, "bold"), text_color="#c9bcff"),
                    ctk.CTkLabel(f, text=titre, font=F(12), wraplength=140, justify="center"),
                    ctk.CTkLabel(f, text=qs, font=F(11), text_color=C["muted"])]
            for j, lab in enumerate(labs):
                lab.pack(padx=8, pady=(10 if j == 0 else 0, 10 if j == 2 else 2))
            for w in [f] + labs:
                w.bind("<Button-1>", lambda e, n=name: self.app.pages["correction"].goto_exercise(n))
        if not exs:
            ctk.CTkLabel(self.ex_box, text="Aucun exercice détecté.", text_color=C["muted"]).pack(anchor="w")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
