# -*- coding: utf-8 -*-
"""Tests unitaires des composants réutilisés du TP 8 (outils, catalogue, décision, agent)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tp8.evaluation import (CATALOG, EDGE_SCHEDULES, EVAL_TESTS, MultiToolAgent, TOOL_TESTS, analyze_request,  # noqa: E402
                            calculator, course_search, evaluate_result, reset_data, schedule_checker)


class TestTools(unittest.TestCase):
    def setUp(self):
        reset_data()

    def test_tool_table(self):
        for label, tool, args, check, _ in TOOL_TESTS:
            with self.subTest(test=label):
                self.assertTrue(check(CATALOG.call(tool, args)))

    def test_course_not_found_has_no_invented_data(self):
        r = course_search("Big Data")
        self.assertFalse(r["ok"])
        self.assertNotIn("result", r)

    def test_calculator_errors(self):
        self.assertFalse(calculator("divide", 10, 0)["ok"])
        self.assertFalse(calculator("power", 2, 3)["ok"])
        self.assertEqual(calculator("multiply", 6, 3)["result"], 18)

    def test_schedule_edge_cases(self):
        for label, sched, n in EDGE_SCHEDULES:
            with self.subTest(case=label):
                self.assertEqual(len(schedule_checker("Monday", sched)["result"]["conflicts"]), n)


class TestAgent(unittest.TestCase):
    def setUp(self):
        reset_data()

    def test_four_requests(self):
        agent = MultiToolAgent(use_cache=False)
        for t in EVAL_TESTS:
            with self.subTest(test=t["id"]):
                self.assertTrue(evaluate_result(t, agent.run(t["request"]))["ok"])

    def test_iteration_limit(self):
        r = MultiToolAgent().run(EVAL_TESTS[3]["request"], max_iterations=3)
        self.assertEqual(r.stopped, "max_iterations")

    def test_intents(self):
        self.assertEqual(analyze_request("Existe-t-il des conflits le lundi ?").intent, "conflicts")
        self.assertEqual(analyze_request("Génère un rapport global").intent, "report")


if __name__ == "__main__":
    unittest.main()
