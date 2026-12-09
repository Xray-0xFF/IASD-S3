# -*- coding: utf-8 -*-
"""Fenêtre principale.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.settings_page import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Fenêtre principale
class App(_Base):
    NAV = [("dashboard", "◈  Tableau de bord"), ("enonce", "▤  Énoncé"), ("correction", "✓  Correction"),
           ("lab", "⚗  Multi-agents"), ("chat", "✦  Chatbot IA"), ("docs", "▣  Documents"),
           ("settings", "⚙  Paramètres Gemini")]

    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()
        pick_fonts(self)
        self.title(f"{APP_NAME} — {STUDENT_NAME}")
        self.geometry("1320x840")
        self.minsize(1080, 680)
        self.configure(fg_color=C["bg"])
        self.q: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.cfg = ConfigStore()
        self.service = GeminiService()
        self.service.configure(self.cfg.load_key(), self.cfg.data.get("model"),
                               self.cfg.data.get("api_version", "auto"))
        self.service.temperature = float(self.cfg.data.get("temperature", 0.7))
        self.docs: List[Document] = []
        self.enonce_text = ENONCE_TP
        self.tp_info: Dict[str, Any] = dict(TP_INFO)
        self.generated_items: List[Dict[str, str]] = []
        self.generated_md = ""
        self._busy = 0
        self._build()
        self.show("dashboard")
        self.after(60, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)

    # -- structure ------------------------------------------------------------
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self, width=250, fg_color=C["side"], corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        side.grid_rowconfigure(20, weight=1)
        logo = ctk.CTkFrame(side, fg_color="transparent")
        logo.grid(row=0, column=0, sticky="ew", padx=20, pady=(22, 4))
        ctk.CTkLabel(logo, text="TP", width=40, height=40, corner_radius=10, fg_color=C["accent"],
                     font=F(16, "bold"), text_color="#fff").pack(side="left")
        t = ctk.CTkFrame(logo, fg_color="transparent")
        t.pack(side="left", padx=10)
        ctk.CTkLabel(t, text="TP Studio", font=F(18, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(t, text="Correction · Gemini AI", font=F(11), text_color=C["muted"], anchor="w").pack(anchor="w")
        prof = ctk.CTkFrame(side, fg_color=C["card"], corner_radius=12, border_width=1, border_color=C["border"])
        prof.grid(row=1, column=0, sticky="ew", padx=14, pady=(14, 14))
        initials = "".join(p[0] for p in STUDENT_NAME.split()[:2]).upper()
        ctk.CTkLabel(prof, text=initials, width=38, height=38, corner_radius=19, fg_color="#2a3a5c",
                     text_color=C["cyan"], font=F(14, "bold")).pack(side="left", padx=10, pady=10)
        pt = ctk.CTkFrame(prof, fg_color="transparent")
        pt.pack(side="left")
        ctk.CTkLabel(pt, text=STUDENT_NAME, font=F(13, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(pt, text="Master IADS – M2I · S3", font=F(11), text_color=C["muted"], anchor="w").pack(anchor="w")
        self.nav_btns = {}
        for i, (key, label) in enumerate(self.NAV):
            b = ctk.CTkButton(side, text=label, anchor="w", font=F(14), height=40, corner_radius=10,
                              fg_color="transparent", hover_color=C["hover"], text_color=C["text"],
                              command=lambda k=key: self.show(k))
            b.grid(row=2 + i, column=0, sticky="ew", padx=12, pady=2)
            self.nav_btns[key] = b
        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.grid(row=21, column=0, sticky="ew", padx=16, pady=16)
        self.api_badge = StatusDot(foot)
        self.api_badge.pack(anchor="w")
        ctk.CTkLabel(foot, text=f"v{APP_VERSION}", font=F(10), text_color=C["muted"]).pack(anchor="w", pady=(4, 0))
        # zone principale
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=24, pady=(18, 10))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(main, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        head.grid_columnconfigure(0, weight=1)
        self.h_title = ctk.CTkLabel(head, text="", font=F(24, "bold"), anchor="w")
        self.h_title.grid(row=0, column=0, sticky="w")
        self.h_sub = ctk.CTkLabel(head, text="", font=F(13), text_color=C["muted"], anchor="w")
        self.h_sub.grid(row=1, column=0, sticky="w")
        busy = ctk.CTkFrame(head, fg_color="transparent")
        busy.grid(row=0, column=1, rowspan=2, sticky="e")
        self.busy_lbl = ctk.CTkLabel(busy, text="", font=F(12), text_color="#b9a6ff")
        self.busy_lbl.pack(anchor="e")
        self.progress = ctk.CTkProgressBar(busy, mode="indeterminate", width=220, progress_color=C["accent"])
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.toast_lbl = ctk.CTkLabel(main, text="", font=F(12), anchor="w", corner_radius=8, height=30)
        self.toast_lbl.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._toast_job = None
        self.pages: Dict[str, Page] = {
            "dashboard": DashboardPage(self), "enonce": EnoncePage(self), "correction": CorrectionPage(self),
            "lab": LabPage(self), "chat": ChatPage(self), "docs": DocsPage(self), "settings": SettingsPage(self)}
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")
        self.update_api_badge()

    def show(self, key: str):
        for k, b in self.nav_btns.items():
            b.configure(fg_color=C["accent_soft"] if k == key else "transparent",
                        text_color="#ffffff" if k == key else C["text"])
        p = self.pages[key]
        self.h_title.configure(text=p.title)
        self.h_sub.configure(text=p.subtitle)
        p.tkraise()
        self.update_api_badge()
        try:
            p.on_show()
        except Exception as e:  # noqa: BLE001
            self.toast(f"Erreur d'affichage : {e}", "err")

    # -- utilitaires ------------------------------------------------------------
    def update_api_badge(self):
        st = self.service.status
        self.api_badge.set(f"Gemini : {st}", {"connecté": "ok", "erreur": "err", "configuré": "warn"}.get(st, "idle"))

    def toast(self, msg: str, kind: str = "ok"):
        col = {"ok": ("#12301f", "#9af0bb"), "warn": ("#3a2c10", "#ffd58a"), "err": ("#3a141c", "#ffb0ba")}[kind]
        self.toast_lbl.configure(text="   " + tk_safe(msg), fg_color=col[0], text_color=col[1])
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(7000 if kind != "err" else 12000,
                                     lambda: self.toast_lbl.configure(text="", fg_color="transparent"))

    def copy(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.toast("Copié dans le presse-papiers.", "ok")

    def safe(self, fn: Callable[[], Any], ok_msg: str):
        try:
            fn()
            self.toast(ok_msg, "ok")
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Erreur", str(e))

    def require_key(self) -> bool:
        if self.service.has_key:
            return True
        self.toast("Configurez d'abord votre clé API Gemini (Paramètres Gemini).", "warn")
        self.show("settings")
        return False

    def set_enonce(self, text: str, meta: Dict[str, Any], builtin: bool, filename: str = ""):
        self.enonce_text = text
        info = dict(TP_INFO) if builtin else {"formation": "", "enseignant": "", "exercices": [], **meta}
        if not builtin and filename and info.get("titre") in (None, "", "non précisé"):
            info["titre"] = filename
        self.tp_info = info

    # -- tâches en arrière-plan (l'interface ne se bloque jamais) --------------
    def post(self, fn: Callable[[], None]):
        self.q.put(fn)

    def _poll(self):
        try:
            for _ in range(200):
                fn = self.q.get_nowait()
                try:
                    fn()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.after(50, self._poll)

    def _set_busy(self, delta: int, msg: Optional[str] = None):
        self._busy = max(0, self._busy + delta)
        if self._busy:
            self.busy_lbl.configure(text=msg or self.busy_lbl.cget("text"))
            if not self.progress.winfo_ismapped():
                self.progress.pack(anchor="e", pady=(4, 0))
                self.progress.start()
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.busy_lbl.configure(text="")

    def run_task(self, fn: Callable[[], Any], on_done: Callable[[Any], None], busy_msg: Optional[str],
                 on_error: Optional[Callable[[str], None]] = None, show_busy: bool = True):
        if show_busy:
            self._set_busy(+1, busy_msg)

        def worker():
            try:
                res = fn()
                self.post(lambda: self._finish(show_busy, on_done, res))
            except Exception as e:  # noqa: BLE001
                msg = str(e) if isinstance(e, (GeminiError, ValueError)) else friendly_error(e, self.service._key)
                if not isinstance(e, (GeminiError, ValueError)):
                    traceback.print_exc()
                self.post(lambda m=msg: self._fail(show_busy, on_error, m))

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, show_busy, on_done, res):
        if show_busy:
            self._set_busy(-1)
        self.update_api_badge()
        on_done(res)

    def _fail(self, show_busy, on_error, msg):
        if show_busy:
            self._set_busy(-1)
        self.update_api_badge()
        self.toast(msg, "err")
        if on_error:
            on_error(msg)

    def _close(self):
        try:
            self.cfg.save()
        finally:
            self.destroy()


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
