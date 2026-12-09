# -*- coding: utf-8 -*-
"""Tests du système multi-agents (TP 9) : T1–T8, Contract Net, OCR, sécurité, A2A, MCP."""
import importlib.util
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.scenarios import *  # noqa: E402,F401,F403


def _engine():
    return "reference" if annex_image_path() is None else "auto"


class TestScenarios(unittest.TestCase):
    def test_t1_to_t8_langgraph(self):
        if importlib.util.find_spec("langgraph") is None:
            self.skipTest("langgraph non installé")
        for r in run_tp9_tests(ocr_engine=_engine(), use_langgraph=True):
            with self.subTest(test=r["id"]):
                self.assertTrue(r["ok"], r["why"])

    def test_t1_to_t8_builtin_orchestrator(self):
        for r in run_tp9_tests(ocr_engine=_engine(), use_langgraph=False):
            with self.subTest(test=r["id"]):
                self.assertTrue(r["ok"], r["why"])


class TestCoordination(unittest.TestCase):
    def setUp(self):
        reset_data()
        self.sysm = MultiAgentSystem(persist=False, use_langgraph=False)
        self.sysm.use_demo_image()
        self.sysm.ocr_engine = "reference"

    def test_contract_net_requires_competence(self):
        self.sysm.run("Extrais les horaires de l'image du planning scanné en annexe.")
        cn = next(v["value"] for k, v in self.sysm.state.entries.items() if k.startswith("contract_net."))
        self.assertEqual(cn["selected"], "Multimodal / OCR Agent")
        refused = {r["agent"] for r in cn["rejected"]}
        self.assertIn("Planning & Course Agent", refused)   # le moins cher, mais sans OCR

    def test_contract_net_escalates_when_no_competent_agent(self):
        self.sysm.agents["Multimodal / OCR Agent"].available = False
        res = self.sysm.run("Extrais les horaires de l'image du planning scanné en annexe.")
        self.assertEqual(res["tasks"][0].status, "escaladée")

    def test_correlation_ids(self):
        self.sysm.run(SCENARIO_REQUEST)
        ids = {m.message_id for m in self.sysm.bus.log}
        for m in self.sysm.bus.log:
            if m.performative in ("INFORM", "HANDOFF-RETURN", "FAILURE", "REFUSE", "PROPOSE"):
                self.assertIn(m.correlation_id, ids)

    def test_negation_is_not_sensitive(self):
        self.assertFalse(is_sensitive(SCENARIO_REQUEST))
        self.assertTrue(is_sensitive("Remplace le planning officiel par celui de l'image."))


class TestOCR(unittest.TestCase):
    def test_unreadable_value_is_unknown(self):
        e = parse_planning_text("Deep Learning Mardi 14h00 ??", "test")[0]
        self.assertIsNone(e["end"])
        self.assertIn("end", e["uncertain"])

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract non installé")
    def test_tesseract_on_demo_image(self):
        ents = parse_planning_text(ocr_with_tesseract(make_demo_planning_image()), "test")
        self.assertGreaterEqual(len(ents), 2)


class TestSecurity(unittest.TestCase):
    def test_security_checks(self):
        for name, ok, detail in security_checks():
            with self.subTest(check=name):
                self.assertTrue(ok, detail)

    def test_incomplete_proposal_is_blocked(self):
        reset_data()
        s = MultiAgentSystem(persist=False, use_langgraph=False)
        s.use_demo_image()
        s.ocr_engine = "reference"
        s.run("Remplace le planning officiel par celui de l'image scannée.")
        ap = next(iter(s.approvals.values()))
        with self.assertRaises(ApprovalRequired):
            s.decide_approval(ap.approval_id, True, "Responsable du Master")
        self.assertEqual(DATA["schedule"], SCHEDULE)


class TestInterop(unittest.TestCase):
    def test_a2a_roundtrip(self):
        reset_data()
        s = MultiAgentSystem(persist=False, use_langgraph=False)
        url = s.start_a2a()
        try:
            self.assertIn("skills", a2a_request(url, "/.well-known/agent-card.json"))
            res = s.run("Donne-moi les informations sur le cours AI Agentic.")
            self.assertTrue(any(m.protocol == "A2A" for m in s.bus.log))
            self.assertIn("fiches_cours_master.md", res["answer"])
        finally:
            s.stop_a2a()

    @unittest.skipIf(importlib.util.find_spec("mcp") is None, "mcp non installé")
    def test_mcp_roundtrip(self):
        out = mcp_call_tools([("Course_Search", {"course_name": "AI Agentic"})], list_tools=True)
        self.assertTrue(out["AI Agentic"]["ok"])
        self.assertEqual({t["name"] for t in out["_tools"]}, {"Course_Search", "Calculator", "Schedule_Checker"})


if __name__ == "__main__":
    unittest.main()
