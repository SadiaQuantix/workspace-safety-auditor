from __future__ import annotations

import base64
import json
import os
import streamlit as st
from supabase import create_client


def _setting(name: str) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    try:
        value = st.secrets.get(name)
        return str(value) if value else None
    except Exception:
        return None


def _public_key() -> str:
    key = _setting("SUPABASE_ANON_KEY") or _setting("SUPABASE_KEY")
    if not key:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_ANON_KEY in Streamlit Secrets.")
    if key.startswith("sb_secret_"):
        raise RuntimeError("A secret/service key cannot be used for user login. Configure the publishable/anon key.")
    if key.count(".") == 2:
        try:
            payload = key.split(".")[1]
            payload += "=" * (-len(payload) % 4)
            role = json.loads(base64.urlsafe_b64decode(payload)).get("role")
            if role == "service_role":
                raise RuntimeError("SUPABASE_KEY is a service-role key. Replace it with the publishable/anon key.")
        except RuntimeError:
            raise
        except Exception:
            pass
    return key


def _url() -> str:
    url = _setting("SUPABASE_URL")
    if not url:
        raise RuntimeError("Set SUPABASE_URL in Streamlit Secrets.")
    return url


def auth_client():
    return create_client(_url(), _public_key())


def get_client():
    client = st.session_state.get("_user_supabase_client")
    if client is None:
        raise RuntimeError("Please sign in again.")
    return client


def current_user_id() -> str:
    client = get_client()
    response = client.auth.get_user()
    user = getattr(response, "user", None)
    if user is None:
        user = getattr(getattr(response, "data", None), "user", None)
    if user is None or not getattr(user, "id", None):
        raise RuntimeError("Your login session expired. Please sign in again.")
    return str(user.id)


def is_configured() -> bool:
    return bool(_setting("SUPABASE_URL") and (_setting("SUPABASE_ANON_KEY") or _setting("SUPABASE_KEY")))


def sign_in(email: str, password: str):
    client = auth_client()
    result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
    session = result.session
    if not session:
        raise RuntimeError("Sign-in did not return a session. Verify your email if confirmation is enabled.")
    client.auth.set_session(session.access_token, session.refresh_token)
    st.session_state["_user_supabase_client"] = client
    st.session_state["_user_email"] = email.strip()


def sign_up(email: str, password: str):
    client = auth_client()
    result = client.auth.sign_up({"email": email.strip(), "password": password})
    if result.session:
        client.auth.set_session(result.session.access_token, result.session.refresh_token)
        st.session_state["_user_supabase_client"] = client
        st.session_state["_user_email"] = email.strip()
        return True
    return False


def restore_session() -> bool:
    client = st.session_state.get("_user_supabase_client")
    if client is None:
        return False
    try:
        current_user_id()
        return True
    except Exception:
        st.session_state.pop("_user_supabase_client", None)
        st.session_state.pop("_user_email", None)
        return False


def sign_out() -> None:
    monitor = st.session_state.pop("local_rtsp_monitor", None)
    if monitor is not None:
        try:
            monitor.close()
        except Exception:
            pass
    st.session_state.pop("local_rtsp_camera_name", None)
    st.session_state.pop("local_rtsp_profile_id", None)
    client = st.session_state.get("_user_supabase_client")
    if client is not None:
        try:
            client.auth.sign_out()
        except Exception:
            pass
    st.session_state.pop("_user_supabase_client", None)
    st.session_state.pop("_user_email", None)


def auth_gate() -> str | None:
    # Login uses the same accessible light palette as the dashboard.
    st.markdown(
        """
        <style>
        :root { color-scheme:light; }
        .stApp,[data-testid="stAppViewContainer"] {
            background:#f4f7fb!important;color:#172b4d!important;
        }
        .stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp li,
        .stApp label,.stApp [data-testid="stMarkdownContainer"],
        .stApp [data-testid="stMarkdownContainer"] * {
            color:#172b4d!important;
        }
        .stApp [data-testid="stCaptionContainer"],
        .stApp [data-testid="stWidgetLabel"] p { color:#52647b!important; }
        .stApp input:not([type="checkbox"]):not([type="radio"]),
        .stApp textarea,.stApp [data-baseweb="input"] input,
        .stApp [data-baseweb="textarea"] textarea {
            color:#111827!important;-webkit-text-fill-color:#111827!important;
            background:#ffffff!important;caret-color:#111827!important;opacity:1!important;
        }
        .stApp input::placeholder,.stApp textarea::placeholder,
        .stApp [data-baseweb="input"] input::placeholder,
        .stApp [data-baseweb="textarea"] textarea::placeholder {
            color:#64748b!important;-webkit-text-fill-color:#64748b!important;opacity:1!important;
        }
        .stApp [data-baseweb="input"] > div,.stApp [data-baseweb="textarea"] > div,
        .stApp [data-baseweb="select"] > div {
            background:#ffffff!important;border:1px solid #94a3b8!important;
        }
        .stApp [data-baseweb="select"] *,[role="listbox"] *,
        [role="option"],[data-baseweb="popover"] * {
            color:#111827!important;-webkit-text-fill-color:#111827!important;opacity:1!important;
        }
        .stApp [data-testid="stButton"] button,
        .stApp [data-testid="stButton"] button *,
        .stApp [data-testid="stFormSubmitButton"] button,
        .stApp [data-testid="stFormSubmitButton"] button * {
            color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;
            background:#1d4ed8!important;border-color:#1d4ed8!important;
            font-weight:650!important;opacity:1!important;text-shadow:none!important;
        }
        .stApp [data-testid="stTabs"] button[role="tab"],
        .stApp [data-testid="stTabs"] button[role="tab"] * {
            color:#172b4d!important;font-weight:650!important;
        }
        .stApp [data-testid="stTabs"] button[role="tab"][aria-selected="true"],
        .stApp [data-testid="stTabs"] button[role="tab"][aria-selected="true"] * {
            color:#1d4ed8!important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("Workspace Safety Auditor")
    st.subheader("Private account sign-in")
    if not is_configured():
        st.error("Authentication is unavailable. Configure SUPABASE_URL and SUPABASE_ANON_KEY in Streamlit Secrets.")
        st.stop()
    if restore_session():
        user_id = current_user_id()
        left, right = st.columns([4, 1])
        left.caption(f"Signed in as {st.session_state.get('_user_email', 'account')}")
        if right.button("Sign out", key="private_sign_out"):
            sign_out()
            st.rerun()
        return user_id

    sign_in_tab, create_tab = st.tabs(["Sign in", "Create account"])
    with sign_in_tab:
        with st.form("private_sign_in_form"):
            email = st.text_input("Email", key="private_login_email")
            password = st.text_input("Password", type="password", key="private_login_password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            try:
                sign_in(email, password)
                st.rerun()
            except Exception as exc:
                st.error(f"Sign-in failed: {str(exc)[:240]}")
    with create_tab:
        with st.form("private_create_account_form"):
            new_email = st.text_input("Email address", key="private_signup_email")
            new_password = st.text_input("Password (at least 8 characters)", type="password", key="private_signup_password")
            confirm = st.text_input("Confirm password", type="password", key="private_signup_confirm")
            create = st.form_submit_button("Create private account")
        if create:
            if len(new_password) < 8:
                st.error("Use a password with at least 8 characters.")
            elif new_password != confirm:
                st.error("Passwords do not match.")
            else:
                try:
                    active = sign_up(new_email, new_password)
                    if active:
                        st.success("Account created. You are signed in.")
                        st.rerun()
                    else:
                        st.success("Account created. Check your email to confirm it, then sign in.")
                except Exception as exc:
                    st.error(f"Account creation failed: {str(exc)[:240]}")
    st.info("Your records and evidence are isolated by your authenticated account. Older unassigned records are not shown.")
    st.stop()
