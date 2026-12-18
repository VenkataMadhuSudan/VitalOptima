"""
VitalOptima Login View UI & Authentication Flow Tests
Uses Streamlit's AppTest harness to verify the redesigned animated login page,
Get Started reveal flow, credential validation, demo quick-login, and RBAC routing.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db.database import init_db  # noqa: E402
from services.auth_service import clear_failed_login_attempts  # noqa: E402


def _run_login_app():
    """Minimal Streamlit runner invoking show_login_view for isolated UI testing."""
    import streamlit as st
    from ui.views.login_view import show_login_view

    if st.session_state.get("authenticated_user"):
        st.write(f"AUTHENTICATED:{st.session_state['authenticated_user']['username']}")
        st.write(f"PAGE:{st.session_state.get('current_page')}")
    else:
        show_login_view()


class TestLoginViewRedesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def setUp(self):
        clear_failed_login_attempts("admin")
        clear_failed_login_attempts("admit_officer")

    def test_01_heart_2d_emblem_rendered_in_hero(self):
        """Hero renders the 2D anatomical heart emblem and VitalOptima branding."""
        from ui.views.login_view import _build_hero_html

        hero = _build_hero_html()
        self.assertIn("vo-heart-2d", hero)
        self.assertIn("🫀", hero)
        self.assertIn("Vital<span class=\"vo-brand-accent\">Optima</span>", hero)

    def test_02_initial_state_hides_login_and_shows_get_started(self):
        """Initially renders hero ECG, 2D heart, branding, and arrow trigger with login hidden."""
        at = AppTest.from_function(_run_login_app, default_timeout=15)
        at.run()
        self.assertFalse(at.exception)
        # Initially only the downward arrow reveal button should be present, no text inputs
        self.assertEqual(len(at.text_input), 0)
        btn_labels = [b.label for b in at.button]
        self.assertIn("↓", btn_labels)

        rendered_html = "\n".join(
            [h.body for h in at.get("html")] + [m.value for m in at.markdown]
        )
        for token in (
            "vo-ecg-green-left",
            "vo-ecg-green-right",
            "vo-pulse-green-grad",
            "vo-arrow-jump",
            "vo-ecg-left-draw",
            "vo-ecg-right-draw",
            "vo-ecg-left-pulse",
            "vo-ecg-right-pulse",
            "vo-heartbeat-lubdub",
            "vo-heart-2d",
            "vo-morph-ecg",
            "vo-morph-heart",
            "vo-morph-brand",
            "prefers-reduced-motion",
            "Hospital Operations Intelligence",
        ):
            self.assertIn(token, rendered_html)

    def test_03_get_started_reveals_login_form_and_demo_access(self):
        """Clicking Get Started reveals credentials form and Quick Demo Access buttons."""
        with patch.dict(os.environ, {"APP_ENV": "development", "SEED_DEMO_USERS": "true"}):
            at = AppTest.from_function(_run_login_app, default_timeout=15)
            at.run()
            at.button(key="btn_get_started").click().run()

            self.assertFalse(at.exception)
            self.assertEqual(len(at.text_input), 2)
            self.assertEqual(at.text_input[0].label, "Username")
            self.assertEqual(at.text_input[1].label, "Password")
            btn_labels = [b.label for b in at.button]
            self.assertTrue(any("Sign In" in lbl for lbl in btn_labels))
            self.assertTrue(any("Admin (Command Center)" in lbl for lbl in btn_labels))
            self.assertTrue(any("Admission Officer" in lbl for lbl in btn_labels))

            rendered_md = "\n".join(m.value for m in at.markdown)
            for expected_text in (
                "Sign in to your account",
                "Enter your credentials to access the platform.",
                "Admin@Vital2026!",
                "Admit@Vital2026!",
            ):
                self.assertIn(expected_text, rendered_md)

    def test_04_empty_and_invalid_login_shows_errors(self):
        """Empty or invalid credentials display error without collapsing the login card."""
        at = AppTest.from_function(_run_login_app, default_timeout=15)
        at.run()
        at.button(key="btn_get_started").click().run()

        # Empty submit
        at.button[0].click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("enter both username and password" in e.value.lower() for e in at.error))

        # Invalid password submit
        at.text_input(key="login_user_input").input("admin")
        at.text_input(key="login_pass_input").input("WrongPass123!")
        at.button[0].click().run()

        self.assertFalse(at.exception)
        self.assertTrue(any("Invalid username or password" in e.value for e in at.error))
        self.assertEqual(len(at.text_input), 2)

    def test_05_valid_admin_login_authenticates_and_routes(self):
        """Valid Admin login authenticates via auth_service and sets Dashboard route."""
        at = AppTest.from_function(_run_login_app, default_timeout=15)
        at.run()
        at.button(key="btn_get_started").click().run()

        at.text_input(key="login_user_input").input("admin")
        at.text_input(key="login_pass_input").input("Admin@Vital2026!")
        at.button[0].click().run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["authenticated_user"]["username"], "admin")
        self.assertEqual(at.session_state["current_page"], "Dashboard")

    def test_06_quick_demo_admin_and_admission_officer_routes(self):
        """Quick Demo buttons authenticate and route to role-specific workspaces."""
        with patch.dict(os.environ, {"APP_ENV": "development", "SEED_DEMO_USERS": "true"}):
            # Admin quick login
            at_admin = AppTest.from_function(_run_login_app, default_timeout=15)
            at_admin.run()
            at_admin.button(key="btn_get_started").click().run()
            at_admin.button(key="quick_admin_btn").click().run()
            self.assertFalse(at_admin.exception)
            self.assertEqual(at_admin.session_state["authenticated_user"]["username"], "admin")
            self.assertEqual(at_admin.session_state["current_page"], "Dashboard")

            # Admission Officer quick login
            at_officer = AppTest.from_function(_run_login_app, default_timeout=15)
            at_officer.run()
            at_officer.button(key="btn_get_started").click().run()
            at_officer.button(key="quick_admit_btn").click().run()
            self.assertFalse(at_officer.exception)
            self.assertEqual(at_officer.session_state["authenticated_user"]["username"], "admit_officer")
            self.assertEqual(at_officer.session_state["current_page"], "Admission Workspace")

    def test_07_production_mode_hides_demo_buttons(self):
        """Production mode (SEED_DEMO_USERS=false) hides Quick Demo Access buttons."""
        with patch.dict(os.environ, {"APP_ENV": "production", "SEED_DEMO_USERS": "false"}):
            at = AppTest.from_function(_run_login_app, default_timeout=15)
            at.run()
            at.button(key="btn_get_started").click().run()

            self.assertFalse(at.exception)
            btn_keys = [b.key for b in at.button]
            self.assertNotIn("quick_admin_btn", btn_keys)
            self.assertNotIn("quick_admit_btn", btn_keys)


if __name__ == "__main__":
    unittest.main()
