# -*- coding: utf-8 -*-
"""Génère les livrables F.2 du mini-projet dans docs/ en exécutant réellement le système.

Usage : python main.py --docs
"""
from __future__ import annotations

from correction.tp9 import *  # noqa: F401,F403 — accès à toutes les couches métier
from reporting.exports import export_markdown, export_pdf  # noqa: F401


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def generate_deliverables(out_dir: Optional[Path] = None, service: Optional["GeminiService"] = None) -> List[Path]:
    out = Path(out_dir or (PROJECT_ROOT / "docs"))
    files: List[Path] = []
    stamp = f"*{STUDENT_NAME} — généré le {datetime.now():%d/%m/%Y %H:%M}*"

    # 1. Architecture --------------------------------------------------------------------
    arch = (f"# Livrable 1 — Architecture\n{stamp}\n\n## Schéma global\n{ARCHITECTURE_ASCII}\n\n"
            "## Organisation\nHiérarchique centralisée : un Supervisor Agent (manager) coordonne des agents "
            "spécialisés (workers) qui communiquent uniquement via le superviseur et l'état partagé. "
            "Orchestration : LangGraph (repli : orchestrateur intégré).\n\n## Fiches des agents\n"
            + agents_spec_table() + "\n\n## Correspondance code ↔ agents\n"
            "| Agent (énoncé A.1) | Dossier |\n|---|---|\n| Supervisor Agent | `agents/supervisor_agent/` |\n"
            "| Document Agent | `agents/document_agent/` |\n| Planning & Course Agent | `agents/planning_course_agent/` |\n"
            "| Multimodal / OCR Agent | `agents/multimodal_ocr_agent/` |\n| Validation Agent | `agents/validation_agent/` |\n"
            "| Reporter Agent | `agents/reporter_agent/` |\n| ↳ sous-agent Classroom Sensor (D.3) | "
            "`agents/multimodal_ocr_agent/classroom_sensor.py` |\n"
            "| Orchestration (LangGraph) | `mas/system.py` |\n")
    files.append(_write(out / "1_architecture.md", arch))

    # Scénario complet (sert aux livrables 2, 3, 5 et 7) ------------------------------------
    reset_data()
    sysm = MultiAgentSystem(service, persist=False)
    used = sysm.use_default_image()
    if used == "démonstration" and service is None and not shutil.which("tesseract"):
        sysm.ocr_engine = "reference"
    res = sysm.run(SCENARIO_REQUEST)

    # 2. Prototype : trace d'exécution du scénario -----------------------------------------
    proto = (f"# Livrable 2 — Prototype : exécution du scénario complet\n{stamp}\n\n"
             f"Commande : `python main.py --demo` (console) ou `python main.py` (interface, section Multi-agents).\n\n"
             f"**Demande :** {SCENARIO_REQUEST}\n\n**Planning scanné :** {used} — **moteur OCR :** "
             f"{(sysm.state.read('ocr.result', 'docs', {}) or {}).get('engine', 'aucun')}\n\n"
             f"**Orchestration :** {res['orchestrator']} — {res['tool_calls']} appels d'outils — {res['messages']} "
             f"messages — {res['elapsed_s']} s\n\n## Tâches\n{sysm.tasks_table(res['tasks'])}\n\n"
             f"## Appels d'outils\n{sysm.tools_table()}\n\n## Journal d'orchestration\n```text\n"
             + "\n".join(sysm.events) + "\n```\n")
    files.append(_write(out / "2_prototype_execution.md", proto))

    # 3. Coordination : messages, handoff, Contract Net, état partagé ------------------------
    cn = {k: v["value"] for k, v in sysm.state.entries.items() if k.startswith("contract_net.")}
    coord = (f"# Livrable 3 — Coordination\n{stamp}\n\n## Messages inter-agents\n{sysm.bus.table()}\n\n"
             "## Handoff\n```text\n" + "\n".join(sysm.handoff_log) + "\n```\n\n## Contract Net\n```json\n"
             + json.dumps(cn, ensure_ascii=False, indent=2, default=str) + "\n```\n\n## État partagé\n"
             + sysm.state.table() + "\n")
    files.append(_write(out / "3_coordination.md", coord))
    files.append(_write(out / "3_messages.json", json.dumps([m.to_dict() for m in sysm.bus.log], ensure_ascii=False,
                                                            indent=2, default=str)))
    files.append(_write(out / "3_etat_partage.json", json.dumps(sysm.state.entries, ensure_ascii=False, indent=2,
                                                                default=str)))

    # 4. Interopérabilité -------------------------------------------------------------------------
    c3 = next((i["contenu"] for i in CORRECTION_ITEMS if i["id"] == "C.3"), "")
    inter = f"# Livrable 4 — Interopérabilité (A2A et MCP)\n{stamp}\n\n" + c3.split("\n", 1)[1]
    a2a_sys = MultiAgentSystem(persist=False, use_langgraph=False)
    try:
        url = a2a_sys.start_a2a()
        card = a2a_request(url, "/.well-known/agent-card.json")
        inter += f"\n\n## Exécution A2A réelle (HTTP local) au moment de la génération\nServeur : `{url}`\n```json\n" \
                 + json.dumps(card, ensure_ascii=False, indent=2) + "\n```\n"
    except Exception as e:  # noqa: BLE001
        inter += f"\n\nA2A non exécuté : {e}\n"
    finally:
        a2a_sys.stop_a2a()
    try:
        mcp_out = mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"}), ("Schedule_Checker", {"day": "Monday"})],
                                 list_tools=True)
        inter += "\n## Exécution MCP réelle (stdio) au moment de la génération\n```json\n" + \
                 json.dumps(mcp_out, ensure_ascii=False, indent=2, default=str) + "\n```\n"
    except Exception as e:  # noqa: BLE001
        inter += f"\nMCP non exécuté : {e}\n"
    files.append(_write(out / "4_interoperabilite.md", inter))

    # 5. Multimodalité ------------------------------------------------------------------------------
    ocr = sysm.state.read("ocr.result", "docs", {}) or {}
    val = sysm.state.read("validation.result", "docs", {}) or {}
    img = (sysm.ocr_input or {}).get("data")
    if img:
        ext = ".pdf" if (sysm.ocr_input or {}).get("mime") == "application/pdf" else ".png"
        (out / ("5_image_utilisee" + ext)).write_bytes(img)
        files.append(out / ("5_image_utilisee" + ext))
    mm = (f"# Livrable 5 — Multimodalité\n{stamp}\n\n**Image :** {ocr.get('image_name')} — {ocr.get('document_label')} "
          f"— moteur : {ocr.get('engine')}\n\n## Texte brut OCR\n```text\n{ocr.get('raw_text', '')}\n```\n\n"
          "## Données structurées\n```json\n" + json.dumps(ocr.get("entries", []), ensure_ascii=False, indent=2) +
          f"\n```\n\n## Fusion ({val.get('strategy')})\n| Cours | Jour | TP 8 | Documents | OCR | Statut | Décision |\n"
          "|---|---|---|---|---|---|---|\n" + "\n".join(
              f"| {r['course']} | {r['day']} | {r['structured']} | {r['documents']} | {r['ocr']} | {r['status']} | {r['decision']} |"
              for r in val.get("rows", [])) + "\n")
    files.append(_write(out / "5_multimodalite.md", mm))

    # 6. Évaluation ----------------------------------------------------------------------------------
    rows = run_tp9_tests(service, "reference" if (annex_image_path() is None and service is None and
                                                  not shutil.which("tesseract")) else "auto")
    ev = (f"# Livrable 6 — Évaluation\n{stamp}\n\n## Tests T1 à T8\n{tp9_tests_markdown(rows)}\n\n"
          f"## Mono-agent (TP 8) vs multi-agents\n{compare_markdown(compare_mono_multi())}\n\n## Sécurité\n"
          "| Vérification | Résultat | Détail |\n|---|---|---|\n" +
          "\n".join(f"| {n} | {'OK' if ok else 'ÉCHEC'} | {d} |" for n, ok, d in security_checks()) + "\n")
    for r in rows:
        ev += f"\n### {r['id']} — {r['type']}\n**Demande :** {r['request']}\n\n" + \
              r["system"].tasks_table(r["result"]["tasks"]) + "\n\n" + r["result"]["answer"][:1500] + "\n"
    files.append(_write(out / "6_evaluation.md", ev))

    # 7. Rapport final + correction complète -----------------------------------------------------------
    rep = sysm.state.read("report.final", "docs", "") or ""
    files.append(_write(out / "7_rapport_final.md", rep))
    try:
        export_pdf(rep, str(out / "7_rapport_final.pdf"), "Bilan pédagogique — rapport du système multi-agents")
        files.append(out / "7_rapport_final.pdf")
    except Exception:
        pass
    md = correction_markdown()
    files.append(_write(out / "correction_TP9.md", md))
    try:
        export_pdf(md, str(out / "correction_TP9.pdf"), "Correction TP 9 — Mini-projet multi-agents")
        files.append(out / "correction_TP9.pdf")
    except Exception:
        pass
    reset_data()
    return files
