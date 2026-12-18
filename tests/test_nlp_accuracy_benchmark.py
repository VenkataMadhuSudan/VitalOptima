"""
VitalOptima NLP Accuracy & Safety Benchmark Suite
Evaluates Intent Classification, NL2SQL Table Routing, What-If Parameter Extraction,
Read-Only SQL Safety Guards, and Dynamic AI Q&A Grounding against golden test cases.
"""
import json
import unittest
from pathlib import Path

from src.nlp_intent import (
    classify_hospital_intent,
    validate_readonly_sql,
    WhatIfParameters,
)
from db.nlp_query import process_natural_language_query
from models.simulator_nlp import parse_what_if_query
from src.grok_client import answer_agent_question
from services.dashboard_summarizer import DashboardSummarizerService


DATASET_PATH = Path(__file__).resolve().parent / "nlp_eval_dataset.json"


class TestNLPAccuracyBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(DATASET_PATH, "r", encoding="utf-8") as f:
            cls.dataset = json.load(f)

    def test_01_intent_classifier_accuracy(self):
        cases = self.dataset["intent_cases"]
        correct = 0
        failures = []
        for c in cases:
            pred, conf = classify_hospital_intent(c["query"])
            if pred == c["expected_intent"]:
                correct += 1
            else:
                failures.append((c["query"], c["expected_intent"], pred, conf))
        acc = correct / len(cases)
        self.assertGreaterEqual(acc, 0.90, f"Intent accuracy {acc:.1%} < 90%. Failures: {failures}")

    def test_02_sql_safety_validator(self):
        for c in self.dataset["sql_safety_cases"]:
            is_safe, reason = validate_readonly_sql(c["sql"])
            self.assertEqual(
                is_safe,
                c["expected_safe"],
                f"SQL safety mismatch for '{c['sql']}': got {is_safe} ({reason})",
            )

    def test_03_nl2sql_routing_and_ood_accuracy(self):
        cases = self.dataset["nl2sql_cases"]
        correct = 0
        failures = []
        for c in cases:
            res = process_natural_language_query(c["query"])
            ok = (res.get("success") == c["expected_success"]) and (
                not c["expected_success"] or res.get("table_name") == c["expected_table"]
            )
            if ok:
                correct += 1
            else:
                failures.append((c["query"], c, res.get("success"), res.get("table_name")))
        acc = correct / len(cases)
        self.assertGreaterEqual(acc, 0.90, f"NL2SQL routing accuracy {acc:.1%} < 90%. Failures: {failures}")

    def test_04_what_if_parameter_extraction_accuracy(self):
        cases = self.dataset["what_if_cases"]
        correct = 0
        failures = []
        for c in cases:
            params = parse_what_if_query(c["query"]).get("parameters", {})
            ok = (
                abs(params.get("surge", -1) - c["surge"]) <= 1
                and abs(params.get("icu_outage", -1) - c["icu_outage"]) <= 1
                and abs(params.get("staff_loss", -1) - c["staff_loss"]) <= 1
            )
            if ok:
                correct += 1
            else:
                failures.append((c["query"], c, params))
        acc = correct / len(cases)
        self.assertGreaterEqual(acc, 0.90, f"What-If extraction accuracy {acc:.1%} < 90%. Failures: {failures}")

    def test_05_what_if_schema_bounds(self):
        v = WhatIfParameters.validate(surge=999, icu_outage=-10, staff_loss=float("nan"), matched_intent="invalid")
        self.assertEqual(v.surge, 150.0)
        self.assertEqual(v.icu_outage, 0.0)
        self.assertEqual(v.staff_loss, 0.0)
        self.assertEqual(v.matched_intent, "overview")

    def test_06_agent_and_summarizer_grounding(self):
        ans, _ = answer_agent_question("What is the current forecast accuracy?")
        self.assertIn("MAE", ans)

        svc = DashboardSummarizerService()
        auth = {"username": "admin", "role": "admin"}
        summ = svc.generate_summary(auth_context=auth)
        blood_res = svc.answer_follow_up("How is O- blood stock?", current_summary=summ, auth_context=auth)
        self.assertEqual(blood_res["status"], "success")
        self.assertIn("Blood Bank", blood_res["answer"])
        self.assertIn("O-", blood_res["answer"])


if __name__ == "__main__":
    unittest.main()
