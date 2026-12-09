# -*- coding: utf-8 -*-
"""Page du système multi-agents (démonstration du prototype).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.pages.correction_page import *  # noqa: F401,F403 — couche précédente

# ---------------------------------------------------------------- Système multi-agents
class LabPage(Page):
    title = "Système multi-agents"
    subtitle = "Supervisor + agents spécialisés — orchestration LangGraph, OCR, A2A / MCP, tests T1–T8"

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.log_md: List[str] = []
        self.sysm: Optional[MultiAgentSystem] = None
        self.image: Optional[Dict[str, Any]] = None      # None = image de démonstration
        self._img_ref = None
        left = ctk.CTkScrollableFrame(self, width=350, fg_color=C["side"], corner_radius=14,
                                      border_width=1, border_color=C["border"])
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 10))

        def section(t):
            ctk.CTkLabel(left, text=t.upper(), font=F(11, "bold"), text_color=C["accent"], anchor="w").pack(
                fill="x", padx=10, pady=(14, 4))

        def action(t, fn, kind="ghost"):
            b = btn(left, t, fn, kind=kind, anchor="w")
            b.pack(fill="x", padx=8, pady=2)
            return b

        def switch(t, on=False):
            sw = ctk.CTkSwitch(left, text=t, progress_color=C["accent"], font=F(12))
            sw.select() if on else sw.deselect()
            sw.pack(anchor="w", padx=10, pady=3)
            return sw

        section("Demande au Supervisor Agent")
        self.req = ctk.CTkTextbox(left, height=120, font=F(12), fg_color=C["card2"], border_width=1,
                                  border_color=C["border"], wrap="word")
        self.req.insert("1.0", SCENARIO_REQUEST)
        self.req.pack(fill="x", padx=8, pady=2)
        action("Lancer le superviseur", self.run_request, kind="primary")
        action("Rétablir la demande du scénario", lambda: (self.req.delete("1.0", "end"),
                                                           self.req.insert("1.0", SCENARIO_REQUEST)))

        section("Planning scanné (annexe A)")
        self.img_lbl = ctk.CTkLabel(left, text="", font=F(11), text_color=C["warn"], wraplength=320, justify="left")
        self.img_lbl.pack(fill="x", padx=10)
        self.thumb = ctk.CTkLabel(left, text="")
        self.thumb.pack(padx=8, pady=4)
        action("Charger l'image du planning…", self.load_image)
        action("Utiliser l'image de démonstration", self.use_demo)
        action("Saisir une transcription manuelle…", self.manual_text)
        action("Enregistrer l'image utilisée…", self.save_image)
        r = ctk.CTkFrame(left, fg_color="transparent")
        r.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(r, text="Moteur OCR", font=F(12), text_color=C["muted"]).pack(side="left", padx=2)
        self.ocr_sel = ctk.CTkOptionMenu(r, values=["auto", "gemini", "tesseract", "reference"], width=130,
                                         fg_color=C["card2"], button_color=C["border"], font=F(12))
        self.ocr_sel.set("auto")
        self.ocr_sel.pack(side="right")

        section("Options d'orchestration")
        self.sw_lg = switch("Orchestration LangGraph", True)
        self.sw_a2a = switch("Document Agent via A2A (HTTP local)")
        self.sw_mcp = switch("Outils du TP 8 via serveur MCP")
        self.sw_llm = switch("Document Agent rédige avec Gemini (TP 7)")
        section("Robustesse (T7)")
        self.sw_ocr_down = switch("Multimodal / OCR Agent indisponible")
        self.sw_fail = switch("Échec transitoire du Planning Agent")

        section("Partie E — tests")
        action("Lancer les tests T1 à T8", self.run_tests, kind="primary")
        self.test_sel = ctk.CTkOptionMenu(left, values=[f"{t['id']} – {t['type']}" for t in TP9_TESTS],
                                          fg_color=C["card2"], button_color=C["border"], font=F(12))
        self.test_sel.pack(fill="x", padx=8, pady=2)
        action("Lancer le test sélectionné", lambda: self.run_tests(only=[self.test_sel.get().split(" ")[0]]))
        action("E.1 · Comparer mono / multi-agents", self.compare)
        action("E.1 · Vérifications de sécurité", self.security)

        section("Interopérabilité, IoT, voix")
        action("C.3 · Tester A2A (Agent Card + tâche)", self.test_a2a)
        action("C.3 · Tester MCP (serveur des outils TP 8)", self.test_mcp)
        action("D.3 · Analyser les capteurs de salle", self.sensors)
        action("D.4 · Demande vocale (fichier audio)…", self.voice)

        section("Validation humaine")
        action("Traiter les approbations en attente", self.approvals, kind="success")
        ctk.CTkLabel(left, text="", height=10).pack()

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for label, fn in (("Messages", self.show_messages), ("État partagé", self.show_state),
                          ("Rapport", self.show_report)):
            btn(bar, label, fn, kind="ghost", width=100).pack(side="left", padx=3)
        btn(bar, "Exporter", self.export_log, kind="ghost", width=90).pack(side="right", padx=3)
        btn(bar, "Copier", lambda: app.copy("\n\n".join(self.log_md)), kind="ghost", width=80).pack(side="right", padx=3)
        btn(bar, "Effacer", self.clear_log, kind="ghost", width=80).pack(side="right", padx=3)
        self.view = MarkdownView(right, font_size=12)
        self.view.grid(row=1, column=0, sticky="nsew")
        self.clear_log()
        self._refresh_image_label()

    # -- journal ---------------------------------------------------------------
    def clear_log(self):
        self.log_md = []
        self.view.clear()
        self.view.render(f"## Système multi-agents — TP 9\n{MAS_MISSION}\n\n"
                         "> L'annexe A (planning scanné) n'est pas incluse dans le PDF de l'énoncé : chargez la vraie "
                         "image ou utilisez l'image de démonstration (fictive). Sans clé Gemini ni Tesseract, l'image de "
                         "démonstration est lue par sa transcription de référence (mode démonstration, signalé).")

    def append(self, md: str):
        self.log_md.append(md)
        self.view.render(md + "\n")
        self.view.see_end()

    # -- image ----------------------------------------------------------------------
    def _refresh_image_label(self):
        if self.image is None:
            annex = annex_image_path()
            data, txt = None, (f"Image actuelle : ANNEXE A ({annex.name})" if annex else
                               "Image actuelle : DÉMONSTRATION (fictive) — déposez l'annexe A dans data/annexe_A/.")
            try:
                data = annex.read_bytes() if annex and annex.suffix.lower() != ".pdf" else make_demo_planning_image()
            except Exception:
                pass
        else:
            data = self.image.get("data")
            txt = f"Image actuelle : {self.image.get('name')}" + (" (transcription manuelle)" if self.image.get(
                "manual_text") else "")
        self.img_lbl.configure(text=txt)
        if data:
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(data))
                im.thumbnail((320, 160))
                self._img_ref = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                self.thumb.configure(image=self._img_ref, text="")
            except Exception:
                self.thumb.configure(image=None, text="(aperçu indisponible)")

    def load_image(self):
        p = filedialog.askopenfilename(title="Image du planning scanné (annexe A)", filetypes=[
            ("Images / PDF", "*.png *.jpg *.jpeg *.pdf"), ("Tous les fichiers", "*.*")])
        if not p:
            return
        if Path(p).stat().st_size > MAX_FILE_SIZE_MB * 1048576:
            self.app.toast("Fichier trop volumineux.", "err")
            return
        ext = Path(p).suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}.get(ext)
        if not mime:
            self.app.toast("Format non pris en charge (PNG, JPG ou PDF).", "err")
            return
        self.image = {"data": Path(p).read_bytes(), "name": Path(p).name, "mime": mime,
                      "label": "planning provisoire scanné (annexe A, source non validée)"}
        self._refresh_image_label()
        self.app.toast(f"Image « {Path(p).name} » chargée.", "ok")

    def use_demo(self):
        self.image = {"data": make_demo_planning_image(), "name": "planning_provisoire_DEMO.png", "mime": "image/png",
                      "label": DEMO_PLANNING_LABEL, "reference_text": DEMO_PLANNING_REFERENCE}
        self._refresh_image_label()
        self.app.toast("Image de démonstration sélectionnée.", "ok")

    def manual_text(self):
        dlg = ctk.CTkInputDialog(text="Collez la transcription du planning (une ligne par cours, ex. "
                                      "« Machine Learning Lundi 13h00 15h00 »). Utilisez « ?? » pour une valeur illisible. "
                                      "Lignes séparées par « ; ».", title="Transcription humaine")
        txt = dlg.get_input()
        if not txt:
            return
        base = self.image or {"data": None, "name": "transcription", "mime": "text/plain",
                              "label": "planning provisoire (transcription humaine, non validé)"}
        self.image = dict(base, manual_text=txt.replace(";", "\n"), manual_engine="transcription humaine")
        self._refresh_image_label()

    def save_image(self):
        data = self.image.get("data") if self.image else make_demo_planning_image()
        if not data:
            self.app.toast("Aucune image à enregistrer.", "warn")
            return
        ext = ".pdf" if self.image and self.image.get("mime") == "application/pdf" else ".png"
        p = filedialog.asksaveasfilename(defaultextension=ext, initialfile="planning_utilise" + ext)
        if p:
            self.app.safe(lambda: Path(p).write_bytes(data), "Image enregistrée.")

    # -- exécution -------------------------------------------------------------------
    def _new_system(self) -> MultiAgentSystem:
        if self.sysm is not None:
            self.sysm.stop_a2a()
        reset_data()
        sysm = MultiAgentSystem(self.app.service if self.app.service.has_key else None,
                                lambda: [d.as_kb_doc() for d in self.app.docs if d.in_kb and d.text.strip()],
                                use_langgraph=bool(self.sw_lg.get()))
        sysm.ocr_engine = self.ocr_sel.get()
        sysm.use_llm_docs = bool(self.sw_llm.get())
        sysm.use_mcp = bool(self.sw_mcp.get())
        if self.sw_a2a.get():
            sysm.start_a2a()
        if self.image is None:
            sysm.use_default_image()
            if annex_image_path() is not None and sysm.ocr_engine == "reference":
                sysm.ocr_engine = "auto"
        else:
            sysm.set_image(**{k: v for k, v in self.image.items() if k in ("data", "name", "mime", "label",
                                                                          "manual_text", "reference_text")})
            if self.image.get("manual_text"):
                sysm.ocr_input["manual_engine"] = self.image.get("manual_engine", "transcription humaine")
        if self.sw_ocr_down.get():
            sysm.agents["Multimodal / OCR Agent"].available = False
        if self.sw_fail.get():
            sysm.agents["Planning & Course Agent"].fail_next = 1
        self.sysm = sysm
        return sysm

    def run_request(self, request: Optional[str] = None):
        request = request or self.req.get("1.0", "end").strip()
        if not request:
            self.app.toast("Saisissez une demande.", "warn")
            return
        if self.sw_llm.get() and not self.app.require_key():
            return
        sysm = self._new_system()
        self.append(f"---\n# Demande au Supervisor Agent\n> {request}\n\n*{datetime.now():%H:%M:%S} — "
                    f"{sysm.orchestrator_name} — OCR : {sysm.ocr_engine}{' — A2A actif' if sysm.use_a2a else ''}"
                    f"{' — MCP actif' if sysm.use_mcp else ''}*")
        self.app.run_task(lambda: sysm.run(request), lambda res: self._show(sysm, res),
                          "Les agents travaillent…", on_error=lambda e: self.append(f"**Erreur :** {e}"))

    def _show(self, sysm: MultiAgentSystem, res: Dict[str, Any]):
        self.append("### Plan et suivi des tâches (Manager–Workers)\n" + sysm.tasks_table(res["tasks"]))
        cn = [v["value"] for k, v in sysm.state.entries.items() if k.startswith("contract_net.")]
        for c in cn:
            rows = ["| Candidat | Réponse | Coût | Délai | Capacités |", "|---|---|---|---|---|"]
            for p in c["proposals"]:
                rows.append(f"| {p['agent']} | {p['performative']} | {p.get('cost')} | {p.get('delay_min')} | "
                            f"{', '.join(p.get('capabilities') or [])} |")
            self.append("### Contract Net\n" + "\n".join(rows) + f"\n\n**Sélectionné :** {c['selected']} — {c['reason']}\n\n"
                        + "\n".join(f"- refusé : {r['agent']} — {r['motif']}" for r in c["rejected"]))
        if sysm.handoff_log:
            self.append("### Handoff\n```text\n" + "\n".join(sysm.handoff_log) + "\n```")
        if sysm.tool_calls:
            self.append("### Appels d'outils\n" + sysm.tools_table())
        ev = [e for e in sysm.events if not e[:4].isdigit()]
        if ev:
            self.append("### Événements\n" + "\n".join(f"- {e}" for e in ev))
        self.append("### Réponse consolidée du superviseur\n" + res["answer"])
        self.append(f"*{res['tool_calls']} appels d'outils — {res['messages']} messages — {res['elapsed_s']} s — "
                    f"planning officiel inchangé : {'oui' if res['official_unchanged'] else 'NON'}"
                    + (f" — session sauvegardée : {Path(res['persisted']).name}" if res.get("persisted") else "") + "*")
        if any(a.status == "en attente" for a in sysm.approvals.values()):
            self.app.toast("Une action attend votre approbation (bouton « Traiter les approbations »).", "warn")

    def run_tests(self, only: Optional[List[str]] = None):
        engine = self.ocr_sel.get()
        svc = self.app.service if self.app.service.has_key else None
        demo = (self.image is None and annex_image_path() is None) or bool(self.image and self.image.get("reference_text"))
        if demo and engine == "auto" and svc is None and not shutil.which("tesseract"):
            engine = "reference"
        image = None if self.image is None else {k: v for k, v in self.image.items()
                                                 if k in ("data", "name", "mime", "label", "manual_text", "reference_text")}
        self.append(f"---\n# Tests {', '.join(only) if only else 'T1 à T8'} (OCR : {engine})")

        def done(rows):
            self.append(tp9_tests_markdown(rows))
            for r in rows:
                self.append(f"### {r['id']} — {r['type']}\n" + r["system"].tasks_table(r["result"]["tasks"]) +
                            "\n\n" + r["result"]["answer"][:1500])

        self.app.run_task(lambda: run_tp9_tests(svc, engine, image, bool(self.sw_lg.get()), only), done,
                          "Exécution des tests…", on_error=lambda e: self.append(f"**Erreur :** {e}"))

    def compare(self):
        self.app.run_task(compare_mono_multi, lambda rows: self.append("---\n# E.1 — Mono-agent vs multi-agents\n"
                                                                       + compare_markdown(rows)), "Comparaison…")

    def security(self):
        rows = ["| Vérification | Résultat | Détail |", "|---|---|---|"] + \
               [f"| {n} | {'OK' if ok else 'ÉCHEC'} | {d} |" for n, ok, d in security_checks()]
        self.append("---\n# E.1 — Sécurité des actions\n" + "\n".join(rows))

    def test_a2a(self):
        def work():
            sysm = MultiAgentSystem(persist=False, use_langgraph=False)
            url = sysm.start_a2a()
            try:
                card = a2a_request(url, "/.well-known/agent-card.json")
                req = {"jsonrpc": "2.0", "id": "req-1", "method": "message/send",
                       "params": {"message": {"role": "user", "messageId": "m1", "contextId": "ctx-a2a",
                                              "parts": [{"kind": "data", "data": {"task_id": "T01", "task": "course_docs",
                                                                                  "params": {"courses": ["AI Agentic"]}}}]}}}
                resp = a2a_request(url, payload=req)
                return url, card, req, resp
            finally:
                sysm.stop_a2a()

        def done(r):
            url, card, req, resp = r
            task = resp["result"]
            self.append(f"---\n# Test A2A (exécuté)\nServeur : `{url}`\n\n**Agent Card :**\n```json\n"
                        f"{json.dumps(card, ensure_ascii=False, indent=2)}\n```\n**Tâche envoyée :**\n```json\n"
                        f"{json.dumps(req, ensure_ascii=False, indent=2)}\n```\n**Réponse :** état `{task['status']['state']}`, "
                        f"tâche `{task['id']}`, artefact `{task['artifacts'][0]['artifactId']}` — preuves : "
                        f"{task['artifacts'][0]['parts'][0]['data'].get('evidence')}")

        self.app.run_task(work, done, "Échange A2A…", on_error=lambda e: self.append(f"**Erreur A2A :** {e}"))

    def test_mcp(self):
        def done(out):
            tools = out.pop("_tools", [])
            self.append("---\n# Test MCP (exécuté)\nServeur lancé : `python main.py --mcp-server` (stdio)\n\n"
                        "**Outils exposés :** " + ", ".join(t["name"] for t in tools) + "\n\n**Appels :**\n```json\n"
                        + json.dumps(out, ensure_ascii=False, indent=2) + "\n```")

        self.app.run_task(lambda: mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"}),
                                                  ("Schedule_Checker", {"day": "Monday"})], list_tools=True),
                          done, "Échange MCP…", on_error=lambda e: self.append(f"**Erreur MCP :** {e}"))

    def sensors(self):
        self.run_request("Analyse les capteurs de la salle et fusionne-les avec le planning scanné.")

    def voice(self):
        if not self.app.require_key():
            return
        p = filedialog.askopenfilename(title="Fichier audio de la demande", filetypes=[
            ("Audio", "*.wav *.mp3 *.m4a *.ogg *.flac"), ("Tous les fichiers", "*.*")])
        if not p:
            return
        mime = mimetypes.guess_type(p)[0] or "audio/wav"
        data = Path(p).read_bytes()
        svc = self.app.service

        def asr():
            return svc.generate([svc.content("user", [svc.media_part(data, mime), svc.text_part(
                "Transcris exactement cette demande vocale, dans sa langue. Réponds uniquement par la transcription.")])],
                temperature=0).strip()

        def done(text):
            self.append(f"---\n# D.4 — Demande vocale\n**Fichier :** {Path(p).name}\n\n**Transcription (ASR Gemini) :** {text}")
            sysm = self._new_system()
            self.app.run_task(lambda: sysm.run(text), lambda res: (self._show(sysm, res), self._tts(res["answer"])),
                              "Les agents traitent la demande vocale…")

        self.app.run_task(asr, done, "Transcription audio…")

    def _tts(self, text: str):
        plain = markdown_to_plain(text)[:1500]
        try:
            import pyttsx3  # type: ignore
        except ImportError:
            self.append("*TTS : module pyttsx3 non installé → synthèse vocale spécifiée seulement (réponse texte "
                        "conservée). `pip install pyttsx3` pour l'activer.*")
            return
        try:
            out = str(CONFIG_DIR / f"reponse_vocale_{datetime.now():%H%M%S}.wav")
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            eng = pyttsx3.init()
            eng.save_to_file(plain, out)
            eng.runAndWait()
            self.append(f"*TTS : réponse vocale enregistrée dans `{out}`.*")
        except Exception as e:  # noqa: BLE001
            self.append(f"*TTS indisponible : {e}*")

    def approvals(self):
        if not self.sysm or not self.sysm.approvals:
            self.app.toast("Aucune approbation en attente.", "warn")
            return
        for ap in self.sysm.approvals.values():
            if ap.status != "en attente":
                continue
            prop = json.dumps(ap.proposal, ensure_ascii=False, indent=1)[:900] if ap.proposal else "—"
            ok = messagebox.askyesno("Validation du responsable",
                                     f"{ap.description}\n\nProposition :\n{prop}\n\nApprouver cette action ?")
            try:
                msg = self.sysm.decide_approval(ap.approval_id, ok, by="Responsable du Master (interface)")
            except Exception as e:  # noqa: BLE001
                msg = f"Refusé par le système : {e}"
            self.append(f"**Approbation `{ap.approval_id}` : {ap.status}** — {msg}")
        self.append("### Journal de sécurité\n" + "\n".join(f"- {x}" for x in self.sysm.security_log))

    # -- vues -----------------------------------------------------------------------
    def show_messages(self):
        if self.sysm:
            self.append("### Journal des messages inter-agents\n" + self.sysm.bus.table())

    def show_state(self):
        if self.sysm:
            self.append("### État partagé (Shared State)\n" + self.sysm.state.table())

    def show_report(self):
        if self.sysm:
            rep = self.sysm.state.read("report.final", "Utilisateur", None)
            self.append(rep or "*Aucun rapport : lancez une demande de bilan.*")

    def export_log(self):
        if not self.log_md:
            self.app.toast("Le journal est vide.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="TP9-journal-multi-agents.md",
                                         filetypes=[("Markdown", "*.md"), ("PDF", "*.pdf"), ("Texte", "*.txt")])
        if not p:
            return
        md = f"# Journal du système multi-agents — TP 9\n*{STUDENT_NAME} — {datetime.now():%d/%m/%Y %H:%M}*\n\n" + \
             "\n\n".join(self.log_md)
        if p.lower().endswith(".pdf"):
            self.app.run_task(lambda: export_pdf(md, p, "Journal multi-agents — TP 9"),
                              lambda _r: self.app.toast("Journal exporté en PDF.", "ok"), "Création du PDF…")
        elif p.lower().endswith(".txt"):
            self.app.safe(lambda: export_text(md, p), "Journal exporté.")
        else:
            self.app.safe(lambda: export_markdown(md, p), "Journal exporté.")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
