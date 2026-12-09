# -*- coding: utf-8 -*-
"""Page chatbot.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.mas_page import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Chatbot
class ChatPage(Page):
    title = "Chatbot IA"
    subtitle = "Assistant Gemini généraliste — posez n'importe quelle question, en lien ou non avec le TP"

    SUGGESTIONS = [
        "Explique simplement la descente de gradient",
        "Écris une fonction Python qui détecte un palindrome",
        "Traduis en anglais : « Le rapport est prêt »",
        "Quelle est la différence entre RAG et fine-tuning ?",
        "Explique le pattern Contract Net simplement",
        "Pourquoi le ciel est-il bleu ?",
    ]

    def __init__(self, app):
        super().__init__(app)
        self.history: List[Dict[str, Any]] = []
        self.attach: Optional[Document] = None
        self.cancel = threading.Event()
        self.streaming = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        btn(bar, "＋ Nouvelle conversation", self.new_chat, width=190).pack(side="left")
        self.ctx_enonce = ctk.CTkSwitch(bar, text="Contexte : énoncé", progress_color=C["accent"], font=F(12))
        self.ctx_enonce.pack(side="left", padx=(16, 6))
        self.ctx_docs = ctk.CTkSwitch(bar, text="Contexte : documents", progress_color=C["accent"], font=F(12))
        self.ctx_docs.pack(side="left", padx=6)
        btn(bar, "Exporter", self.export_chat, kind="ghost", width=90).pack(side="right", padx=3)
        btn(bar, "Copier tout", lambda: app.copy(self.transcript_md()), kind="ghost", width=100).pack(side="right", padx=3)
        self.view = MarkdownView(self)
        self.view.grid(row=1, column=0, sticky="nsew")
        # zone de saisie
        inp = card(self)
        inp.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        inp.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(inp, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(8, 0))
        self.attach_menu = ctk.CTkOptionMenu(top, values=["Joindre un document…"], command=self._attach,
                                             fg_color=C["card2"], button_color=C["border"], font=F(12), width=220,
                                             dynamic_resizing=False)
        self.attach_menu.set("Joindre un document…")
        self.attach_menu.pack(side="left")
        self.attach_lbl = ctk.CTkLabel(top, text="", font=F(12), text_color=C["cyan"])
        self.attach_lbl.pack(side="left", padx=8)
        self.typing = ctk.CTkLabel(top, text="", font=F(12, "bold"), text_color="#b9a6ff")
        self.typing.pack(side="right")
        self.entry = ctk.CTkTextbox(inp, height=76, font=F(14), fg_color=C["card2"], border_width=1,
                                    border_color=C["border"], wrap="word")
        self.entry.grid(row=1, column=0, sticky="ew", padx=(12, 8), pady=10)
        self.entry.bind("<Return>", self._enter)
        self.send_btn = btn(inp, "Envoyer", self.send_message, width=110, height=40)
        self.send_btn.grid(row=1, column=1, padx=(0, 6))
        self.stop_btn = btn(inp, "Stop", self.stop, kind="danger", width=70, height=40, state="disabled")
        self.stop_btn.grid(row=1, column=2, padx=(0, 12))
        ctk.CTkLabel(inp, text="Entrée : envoyer  ·  Maj+Entrée : nouvelle ligne", font=F(11),
                     text_color=C["muted"]).grid(row=2, column=0, sticky="w", padx=14, pady=(0, 8))
        self._welcome()

    def on_show(self):
        names = ["Joindre un document…", "Aucune pièce jointe"] + [d.name for d in self.app.docs]
        self.attach_menu.configure(values=names)
        self.entry.focus_set()

    def _welcome(self):
        self.view.clear()
        self.view.render(f"## Assistant Gemini — bonjour {STUDENT_NAME.split()[0]} !\n"
                         "Je suis un assistant **généraliste** : sciences, code, mathématiques, rédaction, traduction, "
                         "culture générale… et bien sûr votre TP si vous le souhaitez. Activez « Contexte : énoncé » "
                         "ou « Contexte : documents » pour que j'en tienne compte.\n\n**Suggestions :**")
        sug = ctk.CTkFrame(self.view.text, fg_color="transparent")
        for i, s in enumerate(self.SUGGESTIONS):
            ctk.CTkButton(sug, text=s, font=F(12), fg_color=C["card2"], hover_color=C["hover"], border_width=1,
                          border_color=C["border"], text_color=C["text"], corner_radius=16, height=30,
                          command=lambda t=s: self._suggest(t)).grid(row=i // 3, column=i % 3, padx=4, pady=4, sticky="ew")
        self.view.insert("\n")
        self.view.add_widget(sug)
        self.view.insert("\n")

    def _suggest(self, t):
        self.entry.delete("1.0", "end")
        self.entry.insert("1.0", t)
        self.send_message()

    def _enter(self, e):
        if e.state & 0x1:  # Maj enfoncée
            return None
        self.send_message()
        return "break"

    def _attach(self, choice):
        if choice.startswith("Joindre"):
            return
        if choice == "Aucune pièce jointe":
            self.attach = None
            self.attach_lbl.configure(text="")
        else:
            self.attach = next((d for d in self.app.docs if d.name == choice), None)
            if self.attach:
                self.attach_lbl.configure(text=f"Pièce jointe : {self.attach.name}")
        self.attach_menu.set("Joindre un document…")

    def new_chat(self):
        if self.streaming:
            self.stop()
        self.history = []
        self.attach = None
        self.attach_lbl.configure(text="")
        self._welcome()
        self.app.toast("Nouvelle conversation démarrée.", "ok")

    def transcript_md(self) -> str:
        return "\n\n".join(("### Vous\n" if h["role"] == "user" else "### Gemini\n") + h["text"] for h in self.history)

    def export_chat(self):
        if not self.history:
            self.app.toast("La conversation est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="conversation-gemini.md",
                                         filetypes=[("Markdown", "*.md"), ("Texte", "*.txt"), ("PDF", "*.pdf")])
        if not p:
            return
        md = f"# Conversation avec Gemini\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + self.transcript_md()
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Conversation Gemini"),
                              lambda _r: self.app.toast("Conversation exportée.", "ok"), "Création du PDF…")
        elif p.lower().endswith(".txt"):
            self.app.safe(lambda: export_text(md, p), "Conversation exportée.")
        else:
            self.app.safe(lambda: export_markdown(md, p), "Conversation exportée.")

    def _contents(self):
        svc = self.app.service
        out = []
        for h in self.history:
            parts = []
            for d in h.get("attachments", []):
                if d.needs_vision and d.data and not d.text.strip():
                    parts.append(svc.media_part(d.data, d.mime))
                else:
                    parts.append(svc.text_part(f"[Document joint : {d.name}]\n{d.text[:MAX_DOC_CHARS]}"))
            parts.append(svc.text_part(h["text"]))
            out.append(svc.content(h["role"], parts))
        return out

    def send_message(self):
        if self.streaming:
            return
        msg = self.entry.get("1.0", "end").strip()
        if not msg:
            return
        if not self.app.require_key():
            return
        if not self.history:
            self.view.clear()
        self.entry.delete("1.0", "end")
        att = [self.attach] if self.attach else []
        self.attach = None
        self.attach_lbl.configure(text="")
        self.history.append({"role": "user", "text": msg, "attachments": att})
        v = self.view
        v.insert("\n" + "Vous" + (f"   (pièce jointe : {att[0].name})" if att else "") + "\n", "user_h")
        v.insert(msg + "\n", "user")
        v.insert("\nGemini\n", "bot_h")
        v.text.mark_set("stream_start", "end-1c")
        v.text.mark_gravity("stream_start", "left")
        v.see_end()
        system = build_chat_system(self.app.enonce_text if self.ctx_enonce.get() else None,
                                   self.app.docs if self.ctx_docs.get() else [])
        contents = self._contents()
        self.cancel.clear()
        self.streaming = True
        self.send_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._anim(0)
        svc = self.app.service

        def on_chunk(t):
            self.app.post(lambda s=t: (v.insert(s, "stream"), v.see_end()))

        def work():
            return svc.stream(contents, system, on_chunk, self.cancel, temperature=svc.temperature)

        self.app.run_task(work, self._done, None, on_error=self._fail, show_busy=False)

    def _anim(self, n):
        if not self.streaming:
            self.typing.configure(text="")
            return
        self.typing.configure(text="Gemini rédige" + "." * (n % 4))
        self.after(350, lambda: self._anim(n + 1))

    def _finish(self):
        self.streaming = False
        self.send_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _done(self, text):
        self._finish()
        v = self.view
        if self.cancel.is_set():
            text = (text or "") + "\n\n*(réponse interrompue)*"
        self.history.append({"role": "model", "text": text})
        v.text.delete("stream_start", "end")
        v.insert("\n")
        v.render(text)
        b = ctk.CTkButton(v.text, text="Copier la réponse", width=130, height=26, font=F(11),
                          fg_color=C["card2"], hover_color=C["hover"], border_width=1, border_color=C["border"],
                          text_color=C["text"], command=lambda t=text: self.app.copy(t))
        v.add_widget(b)
        v.insert("\n")
        v.see_end()

    def _fail(self, err):
        self._finish()
        # on retire le dernier message utilisateur de l'historique pour permettre de réessayer
        if self.history and self.history[-1]["role"] == "user":
            last = self.history.pop()
            self.entry.insert("1.0", last["text"])
        self.view.insert(f"\n⚠ {err}\n", "err")
        self.view.see_end()

    def stop(self):
        self.cancel.set()


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
