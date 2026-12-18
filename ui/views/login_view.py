"""
VitalOptima Secure Authentication & Role-Based Access Control View
Provides a modern medical-tech landing experience with a light-green animated ECG
heartbeat sequence, 2D heart emblem above VitalOptima branding, bouncing downward
reveal arrow, glassmorphic credential reveal, server-side verification,
brute-force lockout protection, and mandatory password rotation.
"""
import os
import time

import streamlit as st

from services.auth_service import (
    authenticate_user,
    change_user_password,
    is_account_locked,
    validate_password_complexity,
)


def _login_as_user(user: dict):
    """Store authenticated user in session state and route to the appropriate workspace."""
    st.session_state["authenticated_user"] = user
    st.session_state["_last_token_validation_ts"] = time.time()
    st.session_state.pop("login_revealed", None)
    st.session_state.pop("login_just_revealed", None)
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
    <div style="background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 12px; padding: 1rem; margin-bottom: 1.25rem;">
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


def _get_login_static_css() -> str:
    """Return static CSS and keyframe animations for the VitalOptima login experience."""
    return r"""
    <style>
    /* Clean full-bleed plain white viewport without sidebar chrome */
    [data-testid="stSidebar"],
    [data-testid="collapsedControl"],
    header[data-testid="stHeader"] {
        display: none !important;
    }

    html, body, .stApp {
        background: #FFFFFF !important;
        overflow-x: hidden !important;
    }

    section[data-testid="stMain"],
    [data-testid="stAppViewContainer"] {
        background: #FFFFFF !important;
        min-height: 100dvh !important;
        display: flex !important;
        flex-direction: column !important;
    }

    section[data-testid="stMain"] > div.block-container,
    [data-testid="stMainBlockContainer"] {
        flex: 1 0 auto !important;
        min-height: 100dvh !important;
        width: 100% !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
        align-items: center !important;
        padding: 0.75rem 0 !important;
        max-width: 100% !important;
    }

    [data-testid="stMainBlockContainer"] > div,
    [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
        flex: 0 0 auto !important;
        margin: auto 0 !important;
        width: 100% !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        gap: 0.35rem !important;
    }

    /* Collapse invisible style/marker containers so they add zero vertical gap */
    [data-testid="stVerticalBlock"] > div:has(> [data-testid="stHtml"]) {
        margin: 0 !important;
        padding: 0 !important;
        min-height: 0 !important;
        line-height: 0 !important;
    }

    /* Centered Hero Stage: Logo always stays above VitalOptima */
    .vo-hero-stage {
        position: relative;
        z-index: 2;
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        margin: 0;
    }

    /* Edge-to-edge Light-Green ECG + Heart composition */
    .vo-ecg-band {
        order: 1;
        position: relative;
        width: 100%;
        margin: 0;
        height: clamp(128px, 18vh, 168px);
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: visible;
        transition: height 0.55s cubic-bezier(0.16, 1, 0.3, 1),
                    margin 0.55s cubic-bezier(0.16, 1, 0.3, 1);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-ecg-band {
        order: 1;
        height: clamp(68px, 9vh, 84px);
        margin-top: 0.6rem;
        margin-bottom: -0.15rem;
    }

    .vo-ecg-svg {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        overflow: visible;
        pointer-events: none;
        z-index: 1;
        transition: top 0.6s cubic-bezier(0.16, 1, 0.3, 1),
                    height 0.6s cubic-bezier(0.16, 1, 0.3, 1),
                    transform 0.6s cubic-bezier(0.16, 1, 0.3, 1);
    }

    /* When login box is open, morph the light-green ECG waveform to the vertical center of the page */
    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-ecg-svg {
        position: fixed;
        top: 50%;
        left: 0;
        right: 0;
        bottom: auto;
        width: 100%;
        height: clamp(160px, 22vh, 210px);
        transform: translateY(-50%);
        z-index: 1;
    }

    [data-testid="stAppViewContainer"]:has(.vo-animate-card-flag) .vo-ecg-svg {
        animation: vo-morph-ecg 0.72s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    @keyframes vo-morph-ecg {
        0% {
            top: 40%;
            transform: translateY(-50%) scaleY(0.86);
            opacity: 0.85;
        }
        100% {
            top: 50%;
            transform: translateY(-50%) scaleY(1);
            opacity: 1;
        }
    }

    .vo-heart-morph {
        position: relative;
        z-index: 3;
        display: flex;
        align-items: center;
        justify-content: center;
    }

    [data-testid="stAppViewContainer"]:has(.vo-animate-card-flag) .vo-heart-morph {
        animation: vo-morph-heart 0.68s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    @keyframes vo-morph-heart {
        0% {
            transform: translateY(24px) scale(1.18);
        }
        100% {
            transform: translateY(0) scale(1);
        }
    }

    /* Light-Green ECG stroke draw & seamless luminous pulse */
    .vo-ecg-left-draw,
    .vo-ecg-right-draw {
        stroke-dasharray: 1000;
        stroke-dashoffset: 1000;
        opacity: 0.58;
        filter: drop-shadow(0 0 5px rgba(52, 211, 153, 0.38));
    }

    .vo-ecg-left-draw {
        animation: vo-ecg-draw 1.05s cubic-bezier(0.35, 0.05, 0.25, 1) 0.15s forwards;
    }

    .vo-ecg-right-draw {
        animation: vo-ecg-draw 1.05s cubic-bezier(0.25, 0.05, 0.25, 1) 1.2s forwards;
    }

    @keyframes vo-ecg-draw {
        0% { stroke-dashoffset: 1000; }
        100% { stroke-dashoffset: 0; }
    }

    .vo-ecg-left-pulse {
        stroke-dasharray: 220 1200;
        stroke-dashoffset: 220;
        opacity: 0;
        filter: drop-shadow(0 0 7px rgba(52, 211, 153, 0.65));
        animation: vo-pulse-left 3.2s linear 2.05s infinite;
    }

    .vo-ecg-right-pulse {
        stroke-dasharray: 220 1200;
        stroke-dashoffset: 220;
        opacity: 0;
        filter: drop-shadow(0 0 7px rgba(52, 211, 153, 0.65));
        animation: vo-pulse-right 3.2s linear 2.05s infinite;
    }

    @keyframes vo-pulse-left {
        0% { stroke-dashoffset: 220; opacity: 0; }
        8% { opacity: 0.85; }
        40% { opacity: 0.85; }
        48% { stroke-dashoffset: -1000; opacity: 0; }
        100% { stroke-dashoffset: -1000; opacity: 0; }
    }

    @keyframes vo-pulse-right {
        0%, 45% { stroke-dashoffset: 220; opacity: 0; }
        53% { opacity: 0.85; }
        88% { opacity: 0.85; }
        97% { stroke-dashoffset: -1000; opacity: 0; }
        100% { stroke-dashoffset: -1000; opacity: 0; }
    }

    /* 2D Heart Logo: slightly larger, always positioned above VitalOptima */
    .vo-heart-anchor {
        position: relative;
        z-index: 3;
        width: clamp(96px, 12.5vh, 122px);
        height: clamp(96px, 12.5vh, 122px);
        display: flex;
        align-items: center;
        justify-content: center;
        opacity: 0;
        transform: scale(0.84);
        animation: vo-heart-reveal 0.85s cubic-bezier(0.22, 1, 0.36, 1) 0.82s forwards;
        transition: width 0.55s cubic-bezier(0.16, 1, 0.3, 1),
                    height 0.55s cubic-bezier(0.16, 1, 0.3, 1);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-heart-anchor {
        width: clamp(76px, 9.8vh, 92px);
        height: clamp(76px, 9.8vh, 92px);
    }

    .vo-heart-halo {
        position: absolute;
        inset: 4%;
        border-radius: 50%;
        background: radial-gradient(
            circle at 50% 50%,
            rgba(74, 222, 128, 0.28) 0%,
            rgba(52, 211, 153, 0.16) 52%,
            transparent 80%
        );
        filter: blur(15px);
        z-index: 1;
        will-change: transform, opacity;
        animation: vo-halo-beat 1.6s cubic-bezier(0.4, 0, 0.2, 1) 1.55s infinite;
    }

    .vo-heart-pump {
        position: relative;
        z-index: 2;
        width: 100%;
        height: 100%;
        display: flex;
        align-items: center;
        justify-content: center;
        will-change: transform;
        transform-origin: 50% 52%;
        animation: vo-heartbeat-lubdub 1.6s cubic-bezier(0.4, 0, 0.2, 1) 1.55s infinite;
    }

    .vo-heart-2d {
        font-size: clamp(3.9rem, 8.2vh, 5.1rem);
        line-height: 1;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        transform: translateY(-4px);
        user-select: none;
        filter: drop-shadow(0 8px 18px rgba(16, 185, 129, 0.22));
        transition: font-size 0.55s cubic-bezier(0.16, 1, 0.3, 1);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-heart-2d {
        font-size: clamp(3.1rem, 6.2vh, 3.8rem);
        transform: translateY(5px);
    }

    @keyframes vo-heart-reveal {
        0% { opacity: 0; transform: scale(0.84); }
        100% { opacity: 1; transform: scale(1); }
    }

    @keyframes vo-heartbeat-lubdub {
        0% { transform: scale(1); }
        11% { transform: scale(1.064); }
        21% { transform: scale(0.988); }
        31% { transform: scale(1.044); }
        46% { transform: scale(1); }
        100% { transform: scale(1); }
    }

    @keyframes vo-halo-beat {
        0% { transform: scale(0.95); opacity: 0.58; }
        13% { transform: scale(1.18); opacity: 0.92; }
        24% { transform: scale(0.98); opacity: 0.68; }
        34% { transform: scale(1.12); opacity: 0.85; }
        52% { transform: scale(0.95); opacity: 0.58; }
        100% { transform: scale(0.95); opacity: 0.58; }
    }

    /* VitalOptima Branding (always below heart logo) */
    .vo-brand-block {
        order: 2;
        position: relative;
        z-index: 3;
        margin-top: 0.3rem;
        padding: 0 1rem;
        opacity: 0;
        transform: translateY(12px);
        animation: vo-fade-up 0.7s cubic-bezier(0.16, 1, 0.3, 1) 1.75s forwards;
        transition: margin 0.5s cubic-bezier(0.16, 1, 0.3, 1);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-brand-block {
        order: 2;
        margin-top: 0.05rem;
        margin-bottom: 0.35rem;
    }

    [data-testid="stAppViewContainer"]:has(.vo-animate-card-flag) .vo-brand-block {
        opacity: 1;
        animation: vo-morph-brand 0.68s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    @keyframes vo-morph-brand {
        0% {
            opacity: 0.9;
            transform: translateY(16px) scale(1.06);
        }
        100% {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
    }

    .vo-brand-title {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        font-size: clamp(2rem, 4.2vw, 2.75rem) !important;
        font-weight: 800 !important;
        letter-spacing: -0.035em !important;
        line-height: 1.1 !important;
        margin: 0 !important;
        color: #0F172A !important;
        transition: font-size 0.55s cubic-bezier(0.16, 1, 0.3, 1);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-brand-title {
        font-size: clamp(1.7rem, 3.2vw, 2.2rem) !important;
    }

    .vo-brand-accent {
        background: linear-gradient(135deg, #1E40AF 0%, #2563EB 55%, #4F46E5 100%);
        -webkit-background-clip: text;
        background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    .vo-brand-underline {
        width: 58px;
        height: 3px;
        margin: 0.45rem auto 0.5rem auto;
        border-radius: 9999px;
        background: linear-gradient(90deg, #2563EB 0%, #34D399 100%);
        box-shadow: 0 0 10px rgba(37, 99, 235, 0.32);
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-brand-underline {
        margin: 0.3rem auto 0.35rem auto;
    }

    .vo-brand-subtitle {
        font-size: clamp(0.88rem, 1.5vw, 1.02rem) !important;
        font-weight: 500 !important;
        color: #475569 !important;
        letter-spacing: -0.01em;
        margin: 0 !important;
    }

    [data-testid="stAppViewContainer"]:has(.vo-login-revealed-marker) .vo-brand-subtitle {
        font-size: clamp(0.8rem, 1.3vw, 0.92rem) !important;
    }

    @keyframes vo-fade-up {
        0% { opacity: 0; transform: translateY(12px); }
        100% { opacity: 1; transform: translateY(0); }
    }

    /* Small Blue Downward Arrow with gentle jump indicating login form below */
    div[class*="st-key-btn_get_started"],
    div[class*="st-key-btn_get_started"] > div,
    div[class*="st-key-btn_get_started"] [data-testid="stButton"] {
        width: 100% !important;
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        position: relative !important;
        z-index: 2 !important;
    }

    div[class*="st-key-btn_get_started"] {
        margin-top: 1rem !important;
        opacity: 0;
        transform: translateY(12px);
        animation: vo-fade-up 0.6s cubic-bezier(0.16, 1, 0.3, 1) 2.2s forwards;
    }

    div[class*="st-key-btn_get_started"] button,
    div[data-testid*="btn_get_started"] button {
        width: 42px !important;
        min-width: 42px !important;
        height: 42px !important;
        min-height: 42px !important;
        margin: 0 auto !important;
        padding: 0 !important;
        border-radius: 9999px !important;
        background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.45) !important;
        color: #FFFFFF !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow:
            0 8px 20px -4px rgba(37, 99, 235, 0.42),
            0 2px 8px rgba(59, 130, 246, 0.25) !important;
        animation: vo-arrow-jump 1.7s ease-in-out 2.75s infinite !important;
        transition:
            transform 0.25s cubic-bezier(0.22, 1, 0.36, 1),
            box-shadow 0.25s cubic-bezier(0.22, 1, 0.36, 1),
            filter 0.25s ease !important;
    }

    @keyframes vo-arrow-jump {
        0%, 100% { transform: translateY(0); }
        42% { transform: translateY(6px); }
        62% { transform: translateY(2px); }
        78% { transform: translateY(5px); }
    }

    div[class*="st-key-btn_get_started"] button p {
        color: #FFFFFF !important;
        font-size: 1.15rem !important;
        font-weight: 700 !important;
        line-height: 1 !important;
        margin: 0 !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    div[class*="st-key-btn_get_started"] button:hover {
        animation-play-state: paused !important;
        transform: translateY(3px) scale(1.06) !important;
        box-shadow:
            0 12px 26px -4px rgba(37, 99, 235, 0.55),
            0 0 18px rgba(59, 130, 246, 0.42) !important;
        filter: brightness(1.06) !important;
    }

    div[class*="st-key-btn_get_started"] button:focus-visible {
        outline: 3px solid rgba(37, 99, 235, 0.4) !important;
        outline-offset: 3px !important;
    }

    /* Smooth visual collapse when arrow button triggers login reveal */
    .vo-get-started-exit-wrap {
        display: flex;
        justify-content: center;
        overflow: hidden;
        pointer-events: none;
        animation: vo-exit-collapse 0.36s cubic-bezier(0.4, 0, 0.2, 1) forwards;
    }

    .vo-get-started-exit-pill {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 42px;
        height: 42px;
        border-radius: 9999px;
        background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%);
        color: #FFFFFF;
        font-size: 1.15rem;
        font-weight: 700;
        box-shadow: 0 8px 20px -4px rgba(37, 99, 235, 0.4);
    }

    @keyframes vo-exit-collapse {
        0% {
            opacity: 1;
            max-height: 44px;
            margin-top: 0.4rem;
            transform: scale(1);
        }
        100% {
            opacity: 0;
            max-height: 0;
            margin-top: 0;
            transform: scale(0.85);
        }
    }

    /* iPhone-style Liquid Glass Login Card */
    div[class*="st-key-login_glass_card"] {
        width: 100% !important;
        max-width: 392px !important;
        margin: 0 auto !important;
        position: relative !important;
        z-index: 3 !important;
        overflow: hidden !important;
        gap: 0.28rem !important;
        background: linear-gradient(
            135deg,
            rgba(255, 255, 255, 0.42) 0%,
            rgba(241, 245, 249, 0.24) 50%,
            rgba(226, 232, 240, 0.28) 100%
        ) !important;
        backdrop-filter: blur(8px) saturate(190%) contrast(104%) !important;
        -webkit-backdrop-filter: blur(8px) saturate(190%) contrast(104%) !important;
        border: 1.5px solid rgba(255, 255, 255, 0.92) !important;
        border-radius: 22px !important;
        padding: 0.85rem 1.15rem 0.8rem 1.15rem !important;
        box-shadow:
            0 24px 52px -16px rgba(15, 23, 42, 0.16),
            0 10px 24px -8px rgba(15, 23, 42, 0.08),
            0 0 0 1px rgba(15, 23, 42, 0.07),
            inset 0 2px 3px rgba(255, 255, 255, 1),
            inset 2px 0 4px rgba(255, 255, 255, 0.78),
            inset 0 -3px 6px rgba(148, 163, 184, 0.2),
            inset -2px 0 5px rgba(148, 163, 184, 0.12) !important;
    }

    div[class*="st-key-login_glass_card"]::before {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: 22px;
        pointer-events: none;
        z-index: 0;
        background: linear-gradient(
            126deg,
            rgba(255, 255, 255, 0.72) 0%,
            rgba(255, 255, 255, 0.16) 26%,
            rgba(255, 255, 255, 0) 52%,
            rgba(148, 163, 184, 0.08) 82%,
            rgba(255, 255, 255, 0.36) 100%
        );
    }

    div[class*="st-key-login_glass_card"] > * {
        position: relative;
        z-index: 1;
    }

    div[class*="st-key-login_glass_card"] [data-testid="stMarkdownContainer"] {
        margin-bottom: 0 !important;
    }

    [data-testid="stAppViewContainer"]:has(.vo-animate-card-flag) div[class*="st-key-login_glass_card"] {
        animation: vo-card-reveal 0.65s cubic-bezier(0.16, 1, 0.3, 1) 0.08s both !important;
    }

    @keyframes vo-card-reveal {
        0% {
            opacity: 0;
            max-height: 0;
            transform: translateY(22px) scale(0.985);
        }
        100% {
            opacity: 1;
            max-height: 700px;
            transform: translateY(0) scale(1);
        }
    }

    /* Clean form controls inside glass card */
    div[class*="st-key-login_glass_card"] [data-testid="stForm"] {
        border: none !important;
        padding: 0 !important;
        background: transparent !important;
    }

    div[class*="st-key-login_glass_card"] [data-baseweb="input"] {
        background: rgba(241, 245, 249, 0.45) !important;
        backdrop-filter: blur(6px) !important;
        -webkit-backdrop-filter: blur(6px) !important;
        border: 1px solid rgba(255, 255, 255, 0.85) !important;
        box-shadow:
            0 0 0 1px rgba(148, 163, 184, 0.22),
            inset 0 1px 2px rgba(15, 23, 42, 0.06) !important;
        border-radius: 12px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease !important;
    }

    div[class*="st-key-login_glass_card"] [data-baseweb="input"]:focus-within {
        background: rgba(255, 255, 255, 0.78) !important;
        border-color: #2563EB !important;
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15) !important;
    }

    div[class*="st-key-login_glass_card"] [data-baseweb="input"] input {
        background: transparent !important;
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
        border: none !important;
    }

    div[class*="st-key-login_glass_card"] [data-baseweb="input"] button {
        background: transparent !important;
        color: #64748B !important;
    }

    div[class*="st-key-login_glass_card"] [data-baseweb="input"] button:hover {
        color: #2563EB !important;
    }

    div[class*="st-key-login_glass_card"] [data-testid="stFormSubmitButton"] button {
        border-radius: 10px !important;
        background: linear-gradient(135deg, #2563EB 0%, #3B82F6 55%, #4F46E5 100%) !important;
        border: none !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        min-height: 38px !important;
        box-shadow: 0 8px 20px -6px rgba(37, 99, 235, 0.42) !important;
        transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease !important;
    }

    div[class*="st-key-login_glass_card"] [data-testid="stFormSubmitButton"] button p {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }

    div[class*="st-key-login_glass_card"] [data-testid="stFormSubmitButton"] button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 12px 24px -4px rgba(37, 99, 235, 0.48) !important;
        filter: brightness(1.04) !important;
    }

    /* Quick Demo Access secondary glass pills */
    div[class*="st-key-quick_admin_btn"] button,
    div[class*="st-key-quick_admit_btn"] button {
        border-radius: 12px !important;
        background: rgba(248, 250, 252, 0.48) !important;
        backdrop-filter: blur(8px) !important;
        -webkit-backdrop-filter: blur(8px) !important;
        border: 1px solid rgba(255, 255, 255, 0.88) !important;
        box-shadow:
            0 0 0 1px rgba(148, 163, 184, 0.22),
            0 4px 10px -4px rgba(15, 23, 42, 0.06),
            inset 0 1px 0 rgba(255, 255, 255, 0.9) !important;
        color: #1E293B !important;
        min-height: 34px !important;
        transition: all 0.2s ease !important;
    }

    div[class*="st-key-quick_admin_btn"] button p,
    div[class*="st-key-quick_admit_btn"] button p {
        color: #1E293B !important;
        font-size: 0.72rem !important;
        font-weight: 600 !important;
    }

    div[class*="st-key-quick_admin_btn"] button:hover,
    div[class*="st-key-quick_admit_btn"] button:hover {
        border-color: #2563EB !important;
        background: #EFF6FF !important;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.12) !important;
        transform: translateY(-1px) !important;
    }

    /* Responsive adjustments for Tablet & Mobile */
    @media (max-width: 900px) {
        .vo-ecg-band {
            height: clamp(114px, 16vh, 148px);
        }
        .vo-heart-anchor {
            width: clamp(86px, 11.5vh, 110px);
            height: clamp(86px, 11.5vh, 110px);
        }
    }

    @media (max-width: 640px) {
        section[data-testid="stMain"] > div.block-container,
        [data-testid="stMainBlockContainer"] {
            padding-left: 0 !important;
            padding-right: 0 !important;
        }
        div[class*="st-key-login_glass_card"] {
            max-width: calc(100vw - 1.5rem) !important;
            padding: 1rem 0.95rem 0.95rem 0.95rem !important;
            border-radius: 16px !important;
        }
        .vo-ecg-band {
            height: 112px;
        }
        .vo-heart-anchor {
            width: 82px;
            height: 82px;
        }
    }

    /* Accessibility: Respect prefers-reduced-motion */
    @media (prefers-reduced-motion: reduce) {
        .vo-ecg-svg,
        .vo-ecg-left-draw,
        .vo-ecg-right-draw,
        .vo-ecg-left-pulse,
        .vo-ecg-right-pulse,
        .vo-heart-morph,
        .vo-heart-anchor,
        .vo-heart-halo,
        .vo-heart-pump,
        .vo-brand-block,
        div[class*="st-key-btn_get_started"],
        div[class*="st-key-btn_get_started"] button,
        .vo-get-started-exit-wrap,
        div[class*="st-key-login_glass_card"] {
            animation: none !important;
            transition: none !important;
        }
        .vo-ecg-left-draw,
        .vo-ecg-right-draw {
            stroke-dashoffset: 0 !important;
            opacity: 0.58 !important;
        }
        .vo-ecg-left-pulse,
        .vo-ecg-right-pulse {
            display: none !important;
        }
        .vo-heart-anchor,
        .vo-brand-block,
        div[class*="st-key-btn_get_started"] {
            opacity: 1 !important;
            transform: none !important;
        }
        .vo-heart-halo {
            opacity: 0.65 !important;
        }
    }
    </style>
    """


def _build_hero_html() -> str:
    """Build unindented hero HTML+SVG (light-green ECG SVG, 2D heart logo above VitalOptima).

    Rendered via st.markdown(..., unsafe_allow_html=True) with zero leading
    indentation or blank lines so rehype-raw preserves inline <svg> gradients
    and animated <path> elements, while keeping the markup constant across reruns.
    """
    heart_media = '<span class="vo-heart-2d" role="img" aria-label="VitalOptima heart emblem">🫀</span>'

    left_d = (
        "M 0 126 L 190 126 "
        "C 202 126, 208 115, 218 115 C 228 115, 234 126, 244 126 "
        "L 256 126 L 262 135 L 270 48 L 280 148 L 288 126 L 302 126 "
        "C 312 126, 320 104, 332 104 C 344 104, 352 126, 362 126 "
        "L 465 126 "
        "C 477 126, 483 114, 493 114 C 503 114, 509 126, 519 126 "
        "L 533 126 L 540 138 L 550 28 L 561 154 L 571 126 L 586 126 "
        "C 596 126, 605 101, 618 101 C 631 101, 639 126, 650 126 L 698 126"
    )
    right_d = (
        "M 742 126 L 790 126 "
        "C 801 126, 809 101, 822 101 C 835 101, 844 126, 854 126 "
        "L 869 126 L 879 154 L 890 28 L 900 138 L 907 126 L 921 126 "
        "C 931 126, 937 114, 947 114 C 957 114, 963 126, 975 126 "
        "L 1078 126 "
        "C 1088 126, 1096 104, 1108 104 C 1120 104, 1128 126, 1138 126 "
        "L 1152 126 L 1160 148 L 1170 48 L 1178 135 L 1184 126 L 1196 126 "
        "C 1206 126, 1212 115, 1222 115 C 1232 115, 1238 126, 1250 126 L 1440 126"
    )

    parts = [
        '<div class="vo-hero-stage">',
        '<div class="vo-ecg-band">',
        '<svg class="vo-ecg-svg" viewBox="0 0 1440 240" preserveAspectRatio="xMidYMid slice" aria-hidden="true">',
        '<defs>',
        '<linearGradient id="vo-ecg-green-left" x1="0%" y1="0%" x2="100%" y2="0%">',
        '<stop offset="0%" stop-color="#A7F3D0" stop-opacity="0.3" />',
        '<stop offset="35%" stop-color="#6EE7B7" stop-opacity="0.95" />',
        '<stop offset="80%" stop-color="#34D399" stop-opacity="1" />',
        '<stop offset="100%" stop-color="#10B981" stop-opacity="1" />',
        '</linearGradient>',
        '<linearGradient id="vo-ecg-green-right" x1="0%" y1="0%" x2="100%" y2="0%">',
        '<stop offset="0%" stop-color="#10B981" stop-opacity="1" />',
        '<stop offset="20%" stop-color="#34D399" stop-opacity="1" />',
        '<stop offset="65%" stop-color="#6EE7B7" stop-opacity="0.95" />',
        '<stop offset="100%" stop-color="#A7F3D0" stop-opacity="0.3" />',
        '</linearGradient>',
        '<linearGradient id="vo-pulse-green-grad" x1="0%" y1="0%" x2="100%" y2="0%">',
        '<stop offset="0%" stop-color="#A7F3D0" />',
        '<stop offset="50%" stop-color="#4ADE80" />',
        '<stop offset="100%" stop-color="#10B981" />',
        '</linearGradient>',
        '<filter id="vo-neon-glow" x="-20%" y="-100%" width="140%" height="300%">',
        '<feGaussianBlur stdDeviation="3.0" result="blur" />',
        '<feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>',
        '</filter>',
        '</defs>',
        f'<path class="vo-ecg-left-draw" pathLength="1000" d="{left_d}" fill="none" stroke="url(#vo-ecg-green-left)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" filter="url(#vo-neon-glow)" />',
        f'<path class="vo-ecg-left-pulse" pathLength="1000" d="{left_d}" fill="none" stroke="url(#vo-pulse-green-grad)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#vo-neon-glow)" />',
        f'<path class="vo-ecg-right-draw" pathLength="1000" d="{right_d}" fill="none" stroke="url(#vo-ecg-green-right)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" filter="url(#vo-neon-glow)" />',
        f'<path class="vo-ecg-right-pulse" pathLength="1000" d="{right_d}" fill="none" stroke="url(#vo-pulse-green-grad)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#vo-neon-glow)" />',
        '</svg>',
        '<div class="vo-heart-morph">',
        '<div class="vo-heart-anchor">',
        '<div class="vo-heart-halo" aria-hidden="true"></div>',
        f'<div class="vo-heart-pump">{heart_media}</div>',
        '</div>',
        '</div>',
        '</div>',
        '<div class="vo-brand-block">',
        '<h1 class="vo-brand-title">Vital<span class="vo-brand-accent">Optima</span></h1>',
        '<div class="vo-brand-underline" aria-hidden="true"></div>',
        '<p class="vo-brand-subtitle">Hospital Operations Intelligence &amp; Resource Optimization</p>',
        '</div>',
        '</div>',
    ]
    return "".join(parts)


def _render_login_card(is_demo_mode: bool):
    """Render the glassmorphic login card with full credential & quick demo authentication."""
    with st.container(key="login_glass_card", border=False):
        st.markdown(
            '<div style="margin-bottom:0.3rem;">'
            '<h4 style="margin:0;color:#0F172A;font-weight:700;font-size:1.02rem;">Sign in to your account</h4>'
            '<p style="margin:0.1rem 0 0 0;font-size:0.76rem;color:#64748B;">Enter your credentials to access the platform.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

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
            st.markdown(
                '<div style="display:flex;align-items:center;gap:0.6rem;padding:0.35rem 0 0.28rem 0;min-height:22px;">'
                '<div style="flex:1;height:1px;background:rgba(148,163,184,0.35);"></div>'
                '<span style="font-size:0.66rem;color:#64748B;font-weight:600;letter-spacing:0.04em;line-height:1.3;white-space:nowrap;">QUICK DEMO ACCESS</span>'
                '<div style="flex:1;height:1px;background:rgba(148,163,184,0.35);"></div>'
                '</div>',
                unsafe_allow_html=True,
            )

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
            <div style="margin-top: 0.38rem; padding: 0.48rem 0.7rem; background: rgba(241, 245, 249, 0.44); backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px); border: 1px solid rgba(255, 255, 255, 0.85); box-shadow: 0 0 0 1px rgba(148, 163, 184, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.85); border-radius: 10px; font-size: 0.7rem;">
                <div style="font-weight: 700; color: #1E293B; margin-bottom: 0.25rem;">📋 Demo Credentials:</div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 0.18rem; gap: 0.5rem; flex-wrap: wrap;">
                    <span><b>Admin:</b> <code>admin</code></span>
                    <span><code>Admin@Vital2026!</code></span>
                </div>
                <div style="display: flex; justify-content: space-between; gap: 0.5rem; flex-wrap: wrap;">
                    <span><b>Admission Officer:</b> <code>admit_officer</code></span>
                    <span><code>Admit@Vital2026!</code></span>
                </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="margin-top: 0.75rem; padding: 0.65rem 0.8rem; background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 10px; font-size: 0.74rem; color: #475569;">
                <div style="font-weight: 700; color: #1E293B; margin-bottom: 0.25rem;">🛡️ Clinical Security Gateway</div>
                Authorized clinical access only. All authentication attempts are logged.
            </div>
            """, unsafe_allow_html=True)


def show_login_view():
    """Render the animated medical-tech VitalOptima login landing experience."""
    app_env = os.getenv("APP_ENV", "development").lower()
    seed_demo = os.getenv("SEED_DEMO_USERS", "true").lower() == "true"
    is_demo_mode = seed_demo or (app_env != "production")

    st.html(_get_login_static_css())

    # Mandatory password change flow
    if "pending_pw_change_user" in st.session_state:
        _, col_mid, _ = st.columns([1, 1.6, 1])
        with col_mid:
            with st.container(border=True):
                _render_password_change_modal(st.session_state["pending_pw_change_user"])
        return

    st.markdown(_build_hero_html(), unsafe_allow_html=True)

    login_revealed = bool(st.session_state.get("login_revealed", False))

    if not login_revealed:
        if st.button("↓", key="btn_get_started", type="primary"):
            st.session_state["login_revealed"] = True
            st.session_state["login_just_revealed"] = True
            st.rerun()
        return

    just_revealed = bool(st.session_state.pop("login_just_revealed", False))
    animate_flag = '<span class="vo-animate-card-flag" style="display:none;"></span>' if just_revealed else ""
    exit_button_html = (
        '<div class="vo-get-started-exit-wrap" aria-hidden="true">'
        '<span class="vo-get-started-exit-pill">↓</span>'
        "</div>"
        if just_revealed
        else ""
    )

    st.html(
        f'<span class="vo-login-revealed-marker" style="display:none;"></span>'
        f"{animate_flag}"
        f"{exit_button_html}"
    )

    _render_login_card(is_demo_mode)
