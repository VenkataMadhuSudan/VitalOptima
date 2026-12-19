"""
Comprehensive End-to-End & Unit Tests for VitalOptima NLP First-Query Lifecycle
Covers all 15 mandatory scenarios across:
1. Floating AI Dashboard Summarizer (ui/ai_summary_panel.py + services/dashboard_summarizer.py)
2. Natural Language SQL Explorer (ui/views/postgres_explorer.py + db/nlp_query.py)
3. What-If AI Simulator (ui/views/simulator.py + models/simulator_nlp.py)
4. AI Insights & Agent (ui/views/ai_insights.py + src/grok_client.py + src/ai_provider.py)
"""
import time
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path

from streamlit.testing.v1 import AppTest

from services.auth_service import authenticate_user
from services.dashboard_summarizer import DashboardSummarizerService, handle_dashboard_qa_request
from db.nlp_query import process_natural_language_query
from models.simulator_nlp import parse_what_if_query
from src.grok_client import answer_agent_question
from src.ai_provider import get_ai_provider, DeterministicProvider, GrokProvider


APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def _make_authenticated_apptest(page: str = "Dashboard") -> AppTest:
    user = authenticate_user("admin", "Admin@Vital2026!")
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.session_state["authenticated_user"] = user
    at.session_state["_last_token_validation_ts"] = time.time()
    at.session_state["current_page"] = page
    at.run()
    return at


class TestNLPFirstQueryLifecycle(unittest.TestCase):
    def setUp(self):
        self.admin_auth = {"username": "admin", "role": "ADMIN", "user_id": "1"}
        self.summarizer = DashboardSummarizerService()

    # TEST 1 & 9 & 10 & 12: First request succeeds in UI, preserves session_state & survives rerun
    def test_01_09_10_12_floating_drawer_first_query_and_rerun(self):
        at = _make_authenticated_apptest("Dashboard")
        at.button(key="btn_floating_ai_trigger").click().run()
        self.assertTrue(at.session_state["show_ai_summary_panel"])
        self.assertEqual(len(at.exception), 0)

        # First query submission
        at.text_input(key="ai_qa_text_input_box").input("What is our ICU occupancy?")
        for b in at.button:
            if "Send Query" in b.label:
                b.click()
                break
        at.run()

        self.assertEqual(len(at.exception), 0)
        hist = at.session_state["ai_qa_history"]
        self.assertEqual(len(hist), 1, "First Send Query must immediately record and display response")
        self.assertIn("ICU", hist[0]["answer"])

        # TEST 12: Subsequent rerun preserves response
        at.run()
        self.assertEqual(len(at.session_state["ai_qa_history"]), 1)

    # TEST 1 & 2 & 3 & 13: First, second identical, and consecutive different queries across all 4 UIs
    def test_02_03_13_all_nlp_uis_first_and_consecutive_queries(self):
        # 1. Postgres Explorer NL2SQL
        at_nlq = _make_authenticated_apptest("Historical Data & Records")
        at_nlq.text_input(key="nlp_user_input_box").input("Show O negative blood availability")
        for b in at_nlq.button:
            if "Search Records" in b.label:
                b.click()
                break
        at_nlq.run()
        self.assertEqual(len(at_nlq.exception), 0)
        self.assertEqual(len(at_nlq.session_state["nlp_chat_history"]), 1)
        self.assertTrue(at_nlq.session_state["nlp_chat_history"][0]["result"]["success"])

        # Second identical query
        at_nlq.text_input(key="nlp_user_input_box").input("Show O negative blood availability")
        for b in at_nlq.button:
            if "Search Records" in b.label:
                b.click()
                break
        at_nlq.run()
        self.assertEqual(len(at_nlq.session_state["nlp_chat_history"]), 2)

        # Third different query
        at_nlq.text_input(key="nlp_user_input_box").input("How many patients arrived on Mondays?")
        for b in at_nlq.button:
            if "Search Records" in b.label:
                b.click()
                break
        at_nlq.run()
        self.assertEqual(len(at_nlq.session_state["nlp_chat_history"]), 3)
        self.assertEqual(at_nlq.session_state["nlp_chat_history"][0]["result"]["table_name"], "hospital_census_daily")

        # 2. What-If Simulator NLP
        at_sim = _make_authenticated_apptest("What-if Simulator")
        at_sim.text_input(key="sim_nlp_text_input").input("What happens if emergency cases increase by 50%?")
        for b in at_sim.button:
            if "Run Scenario" in b.label:
                b.click()
                break
        at_sim.run()
        self.assertEqual(len(at_sim.exception), 0)
        self.assertEqual(len(at_sim.session_state["sim_nlp_history"]), 1)
        self.assertEqual(at_sim.session_state["sim_nlp_history"][0]["result"]["parameters"]["surge"], 50)

        # 3. AI Insights Agent
        at_ai = _make_authenticated_apptest("AI Insights & Agent")
        at_ai.text_input(key="ai_insights_query_box").input("What happens if emergency cases increase by 50%?")
        for b in at_ai.button:
            if "Ask VitalOptima AI" in b.label:
                b.click()
                break
        at_ai.run()
        self.assertEqual(len(at_ai.exception), 0)
        self.assertEqual(len(at_ai.session_state["ai_chat_history"]), 2)
        self.assertIn("+50%", at_ai.session_state["ai_chat_history"][1]["content"])

    # TEST 4: Empty input rejected appropriately
    def test_04_empty_input_rejected(self):
        nlq_res = process_natural_language_query("   ")
        self.assertFalse(nlq_res["success"])
        self.assertEqual(nlq_res["error"], "Empty query")

        sim_res = parse_what_if_query("")
        self.assertFalse(sim_res["success"])

        qa_res = handle_dashboard_qa_request(self.admin_auth, "   ")
        self.assertEqual(qa_res["status"], "error")

        ans, tools = answer_agent_question("  ")
        self.assertIn("Please enter", ans)
        self.assertEqual(tools, [])

    # TEST 5: Invalid / out-of-domain input handled gracefully
    def test_05_invalid_input_handled(self):
        nlq_res = process_natural_language_query("zxqvbnm quantum pineapple pizza")
        self.assertFalse(nlq_res["success"])
        self.assertIn("Try asking", nlq_res["answer_summary"])

    # TEST 6 & 11: Provider initialization failure handled & loading cleared
    def test_06_11_provider_init_failure_handled(self):
        with patch.object(self.summarizer, "_call_gemini_api", side_effect=RuntimeError("Init failed")):
            with patch.dict("os.environ", {"GEMINI_API_KEY": "AIzaFakeKey1234567890"}):
                summ = self.summarizer.generate_summary(auth_context=self.admin_auth, force_refresh=True, use_llm=True)
                self.assertEqual(summ["status"], "success")
                self.assertTrue(summ["isFallback"])

    # TEST 7 & 8: External provider timeout handled & deterministic fallback works
    def test_07_08_external_timeout_fallback(self):
        mock_openai_mod = MagicMock()
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = TimeoutError("Simulated request timeout")
        mock_openai_mod.OpenAI.return_value = mock_client

        with patch.dict("sys.modules", {"openai": mock_openai_mod}):
            ans, tools = answer_agent_question(
                "Which medical supplies are out of stock?",
                api_key="xai-validprefix1234567890",
            )
            self.assertIn("N95", ans)
            self.assertIn("Simulated request timeout", ans)
            self.assertGreaterEqual(len(tools), 1)

    # TEST 14: Long queries handled correctly
    def test_14_long_query_handled(self):
        long_q = "Please analyze hospital capacity and " + ("explain ICU utilization trends " * 30) + "for tomorrow."
        qa_res = handle_dashboard_qa_request(self.admin_auth, long_q)
        self.assertEqual(qa_res["status"], "success")
        self.assertIn("ICU", qa_res["answer"])

        sim_res = parse_what_if_query("What happens if " + ("hospital " * 40) + "arrivals increase by 30%?")
        self.assertTrue(sim_res["success"])
        self.assertEqual(sim_res["parameters"]["surge"], 30)

    # TEST 15: Model initialization does not cause first-request failure
    def test_15_cold_start_provider_and_classifier(self):
        prov = get_ai_provider("auto")
        self.assertIsInstance(prov, (DeterministicProvider, GrokProvider))
        fresh_svc = DashboardSummarizerService()
        summ = fresh_svc.generate_summary(auth_context=self.admin_auth, force_refresh=True, use_llm=False)
        self.assertEqual(summ["status"], "success")
        qa = fresh_svc.answer_follow_up("How is O- blood stock?", current_summary=summ, auth_context=self.admin_auth)
        self.assertEqual(qa["status"], "success")
        self.assertIn("O-", qa["answer"])

    # TEST 16: Pinpoint intent routing for alerts, surgeries, decisions, and beds
    def test_16_floating_drawer_pinpoint_intents(self):
        res_alerts = handle_dashboard_qa_request(self.admin_auth, "what are the high alerts currently?")
        self.assertEqual(res_alerts["status"], "success")
        self.assertIn("Alert", res_alerts["answer"])
        self.assertNotIn("Operational Summary for", res_alerts["answer"])

        res_or = handle_dashboard_qa_request(self.admin_auth, "how many operating rooms are available?")
        self.assertEqual(res_or["status"], "success")
        self.assertIn("Operating Room", res_or["answer"])

        res_beds = handle_dashboard_qa_request(self.admin_auth, "what is the general bed capacity?")
        self.assertEqual(res_beds["status"], "success")
        self.assertIn("General Beds", res_beds["answer"])


if __name__ == "__main__":
    unittest.main()
