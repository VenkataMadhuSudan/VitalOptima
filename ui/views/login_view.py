"""
VitalOptima Secure Authentication & Role-Based Access Control View
Provides a clean, fast, single-click enterprise login experience with server-side
credential verification, brute-force lockout protection, and mandatory password rotation.
"""
import os
import time
import streamlit as st
from services.auth_service import (
    authenticate_user,
    is_account_locked,
    change_user_password,
    validate_password_complexity,
)


def _login_as_user(user: dict):
    """Store authenticated user in session state and route to the appropriate workspace."""
    st.session_state["authenticated_user"] = user
    st.session_state["_last_token_validation_ts"] = time.time()
    if user.get("role") == "ADMISSION_OFFICER":
        st.session_state["current_page"] = "Admission Workspace"
    else:
        st.session_state["current_page"] = "Dashboard"
    st.rerun()


def _complete_login(user: dict):
    """Handle mandatory password rotation if required, otherwise sign in."""
    if user.get("must_change_password"):
        st.session_state["pending_pw_change_user"] = user
        st.rerun()
    else:
        _login_as_user(user)


def _render_password_change_modal(pending_user: dict):
    """Render mandatory first-time / administrative password change dialog."""
    st.markdown("""
    <div style="background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 8px; padding: 1rem; margin-bottom: 1.25rem;">
        <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.25rem;">
            <span style="font-size: 1.25rem;">⚠️</span>
            <h4 style="margin: 0; color: #92400E; font-weight: 700; font-size: 1.05rem;">Password Change Required</h4>
        </div>
        <p style="margin: 0; font-size: 0.82rem; color: #B45309;">
            Your account was provisioned with temporary or initial credentials.
            For clinical information security, you must set a new strong password before continuing.
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("force_pw_change_form", clear_on_submit=False):
        current_pw = st.text_input("Current Temporary Password", type="password", key="force_curr_pw")
        new_pw = st.text_input(
            "New Password",
            type="password",
            key="force_new_pw",
            help="Minimum 8 characters with uppercase, lowercase, number, and special character.",
        )
        confirm_pw = st.text_input("Confirm New Password", type="password", key="force_conf_pw")

        submitted_pw = st.form_submit_button("Update Password & Continue →", type="primary", use_container_width=True)
        if submitted_pw:
            if not current_pw or not new_pw or not confirm_pw:
                st.error("Please fill in all password fields.")
            elif new_pw != confirm_pw:
                st.error("New password and confirmation do not match.")
            else:
                valid, msg = validate_password_complexity(new_pw)
                if not valid:
                    st.error(f"❌ {msg}")
                else:
                    success, res_msg = change_user_password(pending_user["username"], current_pw, new_pw)
                    if success:
                        st.success("✅ Password updated successfully! Redirecting...")
                        st.session_state.pop("pending_pw_change_user", None)
                        pending_user["must_change_password"] = False
                        _login_as_user(pending_user)
                    else:
                        st.error(f"❌ {res_msg}")

    if st.button("Cancel & Return to Sign In", use_container_width=True):
        st.session_state.pop("pending_pw_change_user", None)
        st.rerun()


def show_login_view():
    """Render a clean, fast, standard hospital portal login page."""
    app_env = os.getenv("APP_ENV", "development").lower()
    seed_demo = os.getenv("SEED_DEMO_USERS", "true").lower() == "true"
    is_demo_mode = seed_demo or (app_env != "production")

    # Mandatory password change flow
    if "pending_pw_change_user" in st.session_state:
        _, col_mid, _ = st.columns([1, 1.6, 1])
        with col_mid:
            with st.container(border=True):
                _render_password_change_modal(st.session_state["pending_pw_change_user"])
        return

    _, col_mid, _ = st.columns([1, 1.5, 1])

    with col_mid:
        st.html("""
        <div style="text-align: center; margin-top: 2rem; margin-bottom: 1.25rem;">
            <div style="font-size: 2.6rem; line-height: 1; margin-bottom: 0.35rem;">🫀</div>
            <h2 style="font-weight: 800; color: #0F172A; margin: 0; font-size: 1.85rem; letter-spacing: -0.5px;">VitalOptima</h2>
            <div style="font-size: 0.88rem; color: #64748B; font-weight: 500; margin-top: 0.25rem;">
                Hospital Operations Intelligence &amp; Resource Optimization
            </div>
        </div>
        """)

        with st.container(border=True):
            st.markdown("""
            <div style="margin-bottom: 0.75rem;">
                <h4 style="margin: 0; color: #1E293B; font-weight: 700;">Sign in to your account</h4>
                <p style="margin: 0; font-size: 0.8rem; color: #64748B;">Enter your credentials to access the platform.</p>
            </div>
            """, unsafe_allow_html=True)

            # Standard single-click credential form (native Enter-to-submit & built-in password eye toggle)
            with st.form("login_form", clear_on_submit=False):
                username = st.text_input(
                    "Username",
                    placeholder="Enter username (e.g. admin or admit_officer)",
                    key="login_user_input",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter password",
                    key="login_pass_input",
                )
                submitted = st.form_submit_button("Sign In →", type="primary", use_container_width=True)

            if submitted:
                clean_u = (username or "").strip().lower()
                if not clean_u or not password:
                    st.error("Please enter both username and password.")
                else:
                    is_locked, rem_sec = is_account_locked(clean_u)
                    if is_locked:
                        rem_min = max(1, rem_sec // 60)
                        st.error(f"🔒 Account temporarily locked. Please retry in {rem_min} minute(s) or contact your administrator.")
                    else:
                        user = authenticate_user(clean_u, password)
                        if user:
                            _complete_login(user)
                        else:
                            now_locked, now_rem = is_account_locked(clean_u)
                            if now_locked:
                                rem_min = max(1, now_rem // 60)
                                st.error(f"🔒 Account locked after 5 failed attempts. Cooldown: {rem_min} minute(s).")
                            else:
                                st.error("❌ Invalid username or password.")

            # One-Click Demo Access (only in development / demo mode)
            if is_demo_mode:
                st.markdown("""
                <div style="position: relative; text-align: center; margin: 1rem 0 0.8rem 0;">
                    <hr style="border: 0; border-top: 1px solid #E2E8F0; margin: 0;">
                    <span style="position: absolute; top: -9px; left: 50%; transform: translateX(-50%); background: #FFFFFF; padding: 0 0.5rem; font-size: 0.72rem; color: #94A3B8; font-weight: 600;">QUICK DEMO ACCESS</span>
                </div>
                """, unsafe_allow_html=True)

                demo_c1, demo_c2 = st.columns(2)
                with demo_c1:
                    if st.button("👑 Admin (Command Center)", type="secondary", use_container_width=True, key="quick_admin_btn"):
                        u = authenticate_user("admin", "Admin@Vital2026!")
                        if u:
                            _complete_login(u)
                        else:
                            st.error("❌ Unable to sign in as Admin. Check account status.")
                with demo_c2:
                    if st.button("🏥 Admission Officer", type="secondary", use_container_width=True, key="quick_admit_btn"):
                        u = authenticate_user("admit_officer", "Admit@Vital2026!")
                        if u:
                            _complete_login(u)
                        else:
                            st.error("❌ Unable to sign in as Admission Officer. Check account status.")

                st.markdown("""
                <div style="margin-top: 0.85rem; padding: 0.65rem 0.8rem; background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; font-size: 0.75rem;">
                    <div style="font-weight: 700; color: #1E293B; margin-bottom: 0.3rem;">📋 Demo Credentials:</div>
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.2rem;">
                        <span><b>Admin:</b> <code>admin</code></span>
                        <span><code>Admin@Vital2026!</code></span>
                    </div>
                    <div style="display: flex; justify-content: space-between;">
                        <span><b>Admission Officer:</b> <code>admit_officer</code></span>
                        <span><code>Admit@Vital2026!</code></span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div style="margin-top: 0.85rem; padding: 0.65rem 0.8rem; background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 8px; font-size: 0.74rem; color: #475569;">
                    <div style="font-weight: 700; color: #1E293B; margin-bottom: 0.25rem;">🛡️ Clinical Security Gateway</div>
                    Authorized clinical access only. All authentication attempts are logged.
                </div>
                """, unsafe_allow_html=True)
