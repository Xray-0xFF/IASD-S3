# -*- coding: utf-8 -*-
"""Page paramètres Gemini.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.docs_page import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Paramètres
class SettingsPage(Page):
    title = "Paramètres Gemini"
    subtitle = "Clé API, modèle et connexion — la clé reste masquée et n'est jamais écrite dans le code"

    def __init__(self, app):
        super().__init__(app)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        sc.grid_columnconfigure((0, 1), weight=1, uniform="s")
        k = card(sc)
        k.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(k, text="Clé API Gemini", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(k, text="Obtenez une clé gratuite sur aistudio.google.com → « Get API key ».",
                     font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        r = ctk.CTkFrame(k, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(12, 4))
        self.key = ctk.CTkEntry(r, show="•", placeholder_text="AIza…", font=F(13), height=38)
        self.key.pack(side="left", fill="x", expand=True)
        self.key.bind("<Return>", lambda e: self.apply())
        self.eye = btn(r, "Afficher", self.toggle, kind="ghost", width=86, height=38)
        self.eye.pack(side="left", padx=(6, 0))
        self.remember = ctk.CTkCheckBox(k, text="Mémoriser la clé sur cet ordinateur", font=F(12),
                                        fg_color=C["accent"], hover_color=C["accent_h"])
        self.remember.pack(anchor="w", padx=20, pady=6)
        self.backend = ctk.CTkLabel(k, text="", font=F(11), text_color=C["muted"], justify="left", wraplength=440)
        self.backend.pack(anchor="w", padx=20)
        rb = ctk.CTkFrame(k, fg_color="transparent")
        rb.pack(fill="x", padx=20, pady=12)
        btn(rb, "Enregistrer", self.apply, width=120).pack(side="left")
        btn(rb, "Tester la connexion", self.test, kind="success", width=160).pack(side="left", padx=8)
        btn(rb, "Oublier la clé", self.forget, kind="danger", width=120).pack(side="left")
        self.status_dot = StatusDot(k)
        self.status_dot.pack(anchor="w", padx=20, pady=(0, 6))
        self.current = ctk.CTkLabel(k, text="", font=F(12), text_color=C["muted"])
        self.current.pack(anchor="w", padx=20, pady=(0, 16))
        # modèle
        m = card(sc)
        m.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(m, text="Modèle et génération", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 8))
        ctk.CTkLabel(m, text="Modèle Gemini", font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        rm = ctk.CTkFrame(m, fg_color="transparent")
        rm.pack(fill="x", padx=20, pady=(2, 8))
        self.model = ctk.CTkComboBox(rm, values=DEFAULT_MODELS, font=F(13), height=36, command=self._model)
        self.model.pack(side="left", fill="x", expand=True)
        btn(rm, "Actualiser les modèles", self.refresh_models, kind="ghost", width=170, height=36).pack(side="left", padx=(6, 0))
        ctk.CTkLabel(m, text="Version de l'API", font=F(12), text_color=C["muted"]).pack(anchor="w", padx=20)
        self.apiv = ctk.CTkSegmentedButton(m, values=["auto", "v1", "v1beta"], command=self._apiv,
                                           selected_color=C["accent"], selected_hover_color=C["accent_h"])
        self.apiv.pack(anchor="w", padx=20, pady=(2, 8))
        self.temp_lbl = ctk.CTkLabel(m, text="", font=F(12), text_color=C["muted"])
        self.temp_lbl.pack(anchor="w", padx=20)
        self.temp = ctk.CTkSlider(m, from_=0, to=1.5, number_of_steps=15, command=self._temp,
                                  button_color=C["accent"], progress_color=C["accent"])
        self.temp.pack(fill="x", padx=20, pady=(2, 10))
        ctk.CTkLabel(m, text="Conseil : les modèles « flash » / « flash-lite » sont rapides et adaptés au quota gratuit. "
                             "« auto » utilise la version d'API par défaut du SDK google-genai ; en cas d'erreur 400 "
                             "sur un champ inconnu, l'application bascule automatiquement sur v1beta.",
                     font=F(11), text_color=C["muted"], wraplength=440, justify="left").pack(anchor="w", padx=20, pady=(0, 16))
        # aide
        h = card(sc)
        h.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=4, pady=10)
        ctk.CTkLabel(h, text="Sécurité et confidentialité", font=F(16, "bold")).pack(anchor="w", padx=20, pady=(16, 6))
        for t in ["La clé est saisie dans un champ masqué ; elle n'apparaît jamais dans le code, les exports ni les "
                  "messages d'erreur (masquage automatique).",
                  "Sans « Mémoriser », la clé reste uniquement en mémoire et disparaît à la fermeture.",
                  "Avec « Mémoriser » : trousseau du système si le module keyring est installé, sinon fichier "
                  f"{SECRET_FILE} aux permissions restreintes (0600). Ce fichier n'est pas chiffré : ne l'activez pas "
                  "sur un ordinateur partagé.",
                  "Vous pouvez aussi définir la variable d'environnement GEMINI_API_KEY avant de lancer l'application.",
                  "Les documents envoyés à Gemini sont traités par Google selon les conditions de l'API Gemini."]:
            ctk.CTkLabel(h, text="›  " + t, font=F(12), text_color=C["text"], wraplength=900, justify="left",
                         anchor="w").pack(fill="x", padx=20, pady=2)
        ctk.CTkLabel(h, text=f"{APP_NAME} v{APP_VERSION} — {STUDENT_NAME}", font=F(11), text_color=C["muted"]).pack(
            anchor="w", padx=20, pady=(8, 16))

    def on_show(self):
        svc, cfg = self.app.service, self.app.cfg
        self.model.set(svc.model)
        self.apiv.set(svc.api_version)
        self.temp.set(svc.temperature)
        self._temp(svc.temperature)
        if cfg.data.get("remember_key"):
            self.remember.select()
        self.backend.configure(text=f"Support de mémorisation : {cfg.key_backend()}")
        self.update_status()

    def update_status(self):
        svc = self.app.service
        st = svc.status
        if st == "connecté":
            self.status_dot.set(f"Connecté — modèle {svc.model}", "ok")
        elif st == "erreur":
            self.status_dot.set("Erreur : " + svc.last_error[:110], "err")
        elif st == "configuré":
            self.status_dot.set("Clé enregistrée — connexion non testée", "warn")
        else:
            self.status_dot.set("Aucune clé configurée", "idle")
        self.current.configure(text=f"Clé active : {svc.masked_key()}")
        self.app.update_api_badge()

    def toggle(self):
        if self.key.cget("show") == "":
            self.key.configure(show="•")
            self.eye.configure(text="Afficher")
        else:
            self.key.configure(show="")
            self.eye.configure(text="Masquer")

    def apply(self, silent=False) -> bool:
        k = self.key.get().strip()
        if k and (len(k) < 20 or " " in k):
            self.app.toast("Format de clé inattendu : vérifiez la copie (aucun espace).", "err")
            return False
        svc, cfg = self.app.service, self.app.cfg
        if k:
            svc.configure(k)
        cfg.data["remember_key"] = bool(self.remember.get())
        where = ""
        if cfg.data["remember_key"] and svc.has_key:
            where = cfg.store_key(svc._key)
        elif not cfg.data["remember_key"]:
            cfg.forget_key()
        cfg.save()
        self.key.delete(0, "end")
        self.key.configure(show="•")
        self.eye.configure(text="Afficher")
        self.update_status()
        if not silent:
            self.app.toast("Clé enregistrée" + (f" ({where})." if where else " pour cette session.")
                           if svc.has_key else "Aucune clé saisie.", "ok" if svc.has_key else "warn")
        return svc.has_key

    def test(self):
        if self.key.get().strip():
            if not self.apply(silent=True):
                return
        if not self.app.service.has_key:
            self.app.toast("Saisissez d'abord une clé API.", "warn")
            return

        def done(res):
            models, reply = res
            if models:
                self.model.configure(values=models)
            self.update_status()
            self.app.toast(f"Connexion réussie ({len(models)} modèles disponibles). Réponse test : {reply}", "ok")

        def fail(e):
            self.update_status()

        self.app.run_task(self.app.service.test_connection, done, "Test de la connexion à Gemini…", on_error=fail)

    def refresh_models(self):
        if not self.app.require_key():
            return

        def done(models):
            if models:
                self.model.configure(values=models)
                if self.app.service.model not in models:
                    self.app.toast("Le modèle actuel n'est pas dans la liste : choisissez-en un.", "warn")
                else:
                    self.app.toast(f"{len(models)} modèles compatibles trouvés.", "ok")

        self.app.run_task(self.app.service.list_models, done, "Récupération des modèles…")

    def forget(self):
        self.app.cfg.forget_key()
        self.app.cfg.data["remember_key"] = False
        self.app.cfg.save()
        self.app.service.configure("")
        self.remember.deselect()
        self.update_status()
        self.app.toast("Clé supprimée de la session et de l'ordinateur.", "ok")

    def _model(self, v):
        v = v.strip()
        if v:
            self.app.service.model = v
            self.app.cfg.data["model"] = v
            self.app.cfg.save()
            self.update_status()

    def _apiv(self, v):
        svc = self.app.service
        svc.api_version, svc._client = v, None
        self.app.cfg.data["api_version"] = v
        self.app.cfg.save()

    def _temp(self, v):
        v = round(float(v), 1)
        self.app.service.temperature = v
        self.app.cfg.data["temperature"] = v
        self.temp_lbl.configure(text=f"Température du chatbot : {v}  (0 = précis, 1+ = créatif)")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
