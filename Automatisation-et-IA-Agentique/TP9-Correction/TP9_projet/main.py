# -*- coding: utf-8 -*-
"""Point d'entrée du projet.

    python main.py              interface graphique (CustomTkinter)
    python main.py --demo       scénario complet du responsable, en console
    python main.py --docs       génère les livrables F.2 dans docs/
    python main.py --selftest   vérifications automatiques
    python main.py --mcp-server serveur MCP (stdio) des outils du TP 8

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.app_window import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# AUTO-TEST HORS-LIGNE (python main.py --selftest)
# ===========================================================================
def selftest() -> int:
    import py_compile
    import tempfile
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'OK' if cond else 'ÉCHEC'}] {name}" + (f" — {detail}" if detail else ""))

    check("Correction générée (18 sections)", len(CORRECTION_ITEMS) == 18 and CORRECTION_ITEMS[0]["id"] == "intro")
    rows = run_tool_tests()
    check("TP 8 réutilisé : tests des outils", all(r["ok"] for r in rows), f"{sum(r['ok'] for r in rows)}/{len(rows)}")
    _, ev = run_offline_evaluation()
    check("TP 8 réutilisé : 4 demandes", all(r["ok"] for r in ev))
    kb = KnowledgeBase(DEMO_DOCS)
    r = kb.search("date remise compte rendu TP 7")
    check("TP 7 réutilisé : base documentaire", bool(r) and r[0][1].doc == "consignes_tp_v2.md")
    for lg in (True, False):
        rows = run_tp9_tests(use_langgraph=lg)
        name = "LangGraph" if lg else "orchestrateur intégré"
        check(f"Tests T1–T8 ({name})", all(x["ok"] for x in rows),
              ", ".join(f"{x['id']}:{'ok' if x['ok'] else 'KO'}" for x in rows))
    check("Sécurité des actions (E.1)", all(c[1] for c in security_checks()))
    sysm = MultiAgentSystem(persist=False, use_langgraph=False)
    url = sysm.start_a2a()
    try:
        card = a2a_request(url, "/.well-known/agent-card.json")
        reset_data()
        res = sysm.run("Donne-moi les informations sur le cours AI Agentic.")
        a2a_msgs = [m for m in sysm.bus.log if m.protocol == "A2A"]
        check("A2A réel (HTTP local)", card.get("name", "").startswith("Document Agent") and len(a2a_msgs) >= 2
              and "fiches_cours_master.md" in res["answer"])
    except Exception as e:  # noqa: BLE001
        check("A2A réel (HTTP local)", False, str(e))
    finally:
        sysm.stop_a2a()
    try:
        import mcp  # noqa: F401
        out = mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"})], list_tools=True)
        check("MCP réel (serveur stdio)", out["AI Agentic"].get("ok") and len(out["_tools"]) == 3,
              ", ".join(t["name"] for t in out["_tools"]))
    except ImportError:
        print("[--] MCP : paquet « mcp » non installé (test ignoré)")
    except Exception as e:  # noqa: BLE001
        check("MCP réel (serveur stdio)", False, str(e)[:200])
    if shutil.which("tesseract"):
        try:
            raw = ocr_with_tesseract(make_demo_planning_image())
            ents = parse_planning_text(raw, "test")
            check("OCR Tesseract sur l'image de démonstration", len(ents) >= 2,
                  "; ".join(f"{e['course']} {e['day']} {e['start']}-{e['end']}" for e in ents))
        except Exception as e:  # noqa: BLE001
            check("OCR Tesseract", False, str(e)[:200])
    with tempfile.TemporaryDirectory() as td:
        md = correction_markdown()
        p = os.path.join(td, "c.pdf")
        try:
            export_pdf(md, p, "Correction TP 9")
            check("Export PDF", Path(p).read_bytes()[:4] == b"%PDF")
        except ValueError as e:
            check("Export PDF", False, str(e))
        for ext, fn in ((".md", export_markdown), (".txt", export_text)):
            fp = os.path.join(td, "c" + ext)
            fn(md, fp)
            check(f"Export {ext}", Path(fp).stat().st_size > 20000)
        z = os.path.join(td, "projet.zip")
        export_project_zip(z)
        import zipfile
        names = zipfile.ZipFile(z).namelist()
        check("Archive du projet", any(n.endswith("main.py") for n in names) and any("data/courses.json" in n for n in names),
              f"{len(names)} fichiers")
        out = subprocess.run([sys.executable, str(PROJECT_ROOT / "main.py"), "--demo"], capture_output=True, text=True,
                             timeout=180, cwd=td)
        check("python main.py --demo", out.returncode == 0 and "49 h" in out.stdout, out.stderr.strip()[-300:])
    reset_data()
    print("\nRésultat :", "TOUT EST OK" if ok else "DES VÉRIFICATIONS ONT ÉCHOUÉ")
    return 0 if ok else 1


def demo() -> None:
    reset_data()
    sysm = MultiAgentSystem()
    used = sysm.use_default_image()
    sysm.ocr_engine = "auto" if (shutil.which("tesseract") or used != "démonstration") else "reference"
    print(f"Planning scanné utilisé : {used} — moteur OCR : {sysm.ocr_engine}\n")
    res = sysm.run(SCENARIO_REQUEST)
    print(sysm.tasks_table(res["tasks"]))
    print()
    print(res["answer"])


def main() -> None:
    if "--mcp-server" in sys.argv:
        run_mcp_server()
        return
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--demo" in sys.argv:
        demo()
        return
    if "--docs" in sys.argv:
        from reporting.deliverables import generate_deliverables
        for f in generate_deliverables():
            print("écrit :", f.relative_to(PROJECT_ROOT))
        return
    if not GUI_AVAILABLE:
        print("Impossible de lancer l'interface graphique :", GUI_IMPORT_ERROR)
        print("Installez les dépendances : pip install customtkinter google-genai pypdf python-docx openpyxl "
              "reportlab pillow langgraph mcp")
        print("Sous Linux : sudo apt install python3-tk")
        print("Mode console disponible : python main.py --demo")
        sys.exit(1)
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
