import html
import math
import os
from datetime import datetime

import pandas as pd
import streamlit as st

import api
from api import APIError

# Must be called before other Streamlit commands.
st.set_page_config(
    page_title="OmniCopy | Support Intelligence",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Deployment configuration: Streamlit secrets take priority over the env var.
_api_url = os.getenv("OMNICOPY_API_URL", "").strip()
try:
    _secret_url = st.secrets.get("API_URL")
    if _secret_url:
        _api_url = str(_secret_url).strip()
except Exception:
    pass

if _api_url:
    api.BASE_URL = _api_url.rstrip("/")


# =====================================================================
# CONSTANTS
# =====================================================================

PAGE_SIZE = 10

ALL_STATUSES = "All statuses"
ALL_PRIORITIES = "All priorities"

SORT_OPTIONS = ["Newest first", "Oldest first", "Highest priority"]
PRIORITY_RANK = {"urgent": 0, "high": 0, "medium": 1, "low": 2}

OPEN_STATUSES = ("open", "new")
PENDING_STATUSES = ("pending", "in progress", "waiting")
DONE_STATUSES = ("resolved", "closed")


# =====================================================================
# STYLES
# =====================================================================


CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');

:root {
    --bg: #f5f7fb;
    --text: #172033;
    --muted: #7d879b;
    --line: #e9edf4;
    --primary: #635bff;
    --primary-dark: #4f46e5;
    --sidebar: #111827;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background: var(--bg);
    color: var(--text);
}

/* -------------------------------------------------
   STREAMLIT HEADER AND SIDEBAR CONTROLS
-------------------------------------------------- */

[data-testid="stHeader"] {
    visibility: visible !important;
    background: transparent !important;
}

[data-testid="stDeployButton"],
[data-testid="stAppDeployButton"],
[data-testid="stStatusWidget"],
[data-testid="stDecoration"],
#MainMenu,
footer {
    display: none !important;
}

[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
    z-index: 999999 !important;
}

section[data-testid="stSidebar"] {
    background: var(--sidebar);
    border-right: 1px solid rgba(255,255,255,.06);
}

/* -------------------------------------------------
   MAIN CONTENT - RESPONSIVE CENTERING
-------------------------------------------------- */

section[data-testid="stMain"] {
    width: 100% !important;
    min-width: 0 !important;
    flex: 1 1 auto !important;
}

div[data-testid="stMainBlockContainer"] {
    box-sizing: border-box !important;
    width: 100% !important;
    max-width: 1450px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding-left: clamp(1rem, 3vw, 2.5rem) !important;
    padding-right: clamp(1rem, 3vw, 2.5rem) !important;
    padding-top: 2rem !important;
    padding-bottom: 3rem !important;
}

[data-testid="stAppViewContainer"] .main .block-container {
    box-sizing: border-box !important;
    width: 100% !important;
    max-width: 1450px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding-top: 2rem !important;
    padding-bottom: 3rem !important;
}

[data-testid="stAppViewContainer"] {
    width: 100% !important;
    max-width: 100% !important;
    overflow-x: hidden !important;
}

/* -------------------------------------------------
   TYPOGRAPHY
-------------------------------------------------- */

h1, h2, h3, h4 {
    font-family: 'Manrope', sans-serif !important;
    color: var(--text);
    letter-spacing: -.7px;
}

h1 {
    font-size: 2rem !important;
    font-weight: 800 !important;
}

h3 {
    font-size: 1.08rem !important;
    font-weight: 800 !important;
}

/* -------------------------------------------------
   SIDEBAR
-------------------------------------------------- */

[data-testid="stSidebar"] {
    background: var(--sidebar);
    border-right: 1px solid rgba(255,255,255,.06);
}

[data-testid="stSidebar"] * {
    color: #e7eaf2;
}

[data-testid="stSidebar"] .stRadio label {
    padding: 9px 12px;
    border-radius: 10px;
    font-weight: 600;
}

[data-testid="stSidebar"] .stRadio label:hover {
    background: rgba(255,255,255,.08);
}

.brand {
    font-family: 'Manrope', sans-serif;
    font-size: 1.55rem;
    font-weight: 800;
    color: #fff;
    margin: 8px 0 2px;
}

.brand span {
    color: #9b96ff;
}

.sidebar-caption {
    color: #8f9bb0 !important;
    font-size: .77rem;
    margin-bottom: 24px;
}

/* -------------------------------------------------
   CARDS
-------------------------------------------------- */

[class*="st-key-card-"] {
    background: #fff;
    border: 1px solid var(--line) !important;
    border-radius: 17px;
    padding: 8px 10px;
    box-shadow: 0 5px 18px rgba(25,35,60,.025);
}

.metric-card {
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 17px;
    padding: 19px 20px;
    min-height: 125px;
    box-shadow: 0 5px 18px rgba(25,35,60,.025);
}

.metric-label {
    color: var(--muted);
    font-size: .78rem;
    font-weight: 700;
    margin-bottom: 12px;
}

.metric-value {
    font-family: 'Manrope', sans-serif;
    font-size: 1.9rem;
    line-height: 1.1;
    font-weight: 800;
}

.metric-note {
    color: #9aa3b4;
    font-size: .72rem;
    margin-top: 8px;
}

/* -------------------------------------------------
   PAGE HEADERS
-------------------------------------------------- */

.page-eyebrow {
    color: var(--primary);
    font-size: .72rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    margin-bottom: 7px;
}

.page-subtitle {
    color: var(--muted);
    font-size: .94rem;
    margin-top: -8px;
    margin-bottom: 24px;
}

/* -------------------------------------------------
   HERO
-------------------------------------------------- */

.hero {
    background: linear-gradient(115deg,#29265f 0%,#5146c8 54%,#766bff 100%);
    padding: 30px 32px;
    border-radius: 22px;
    color: #fff;
    margin-bottom: 25px;
    position: relative;
    overflow: hidden;
    box-shadow: 0 15px 35px rgba(79,70,229,.17);
}

.hero h1 {
    color: #fff !important;
    font-size: 1.9rem !important;
    margin: 0 0 8px;
}

.hero p {
    color: rgba(255,255,255,.76);
    max-width: 650px;
    margin: 0;
}

.hero-tag {
    display: inline-block;
    font-size: .72rem;
    font-weight: 700;
    color: #e9e7ff;
    border: 1px solid rgba(255,255,255,.22);
    border-radius: 30px;
    padding: 6px 11px;
    margin-bottom: 14px;
    background: rgba(255,255,255,.08);
}

/* -------------------------------------------------
   SECTION HEADINGS
-------------------------------------------------- */

.section-heading {
    font-family: 'Manrope', sans-serif;
    font-size: 1rem;
    font-weight: 800;
    margin-bottom: 4px;
}

.section-caption {
    color: var(--muted);
    font-size: .8rem;
    margin-bottom: 15px;
}

/* -------------------------------------------------
   TICKETS
-------------------------------------------------- */

.ticket-card {
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 15px;
    padding: 17px 18px;
    margin-bottom: 6px;
    transition: .15s ease;
}

.ticket-card:hover {
    border-color: #c9c6ff;
    box-shadow: 0 7px 20px rgba(60,55,150,.06);
}

.ticket-head {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    align-items: flex-start;
}

.ticket-title {
    font-weight: 800;
    color: #202a40;
    font-size: .96rem;
    margin-bottom: 6px;
}

.ticket-description {
    color: #7e899c;
    font-size: .82rem;
    line-height: 1.5;
}

.ticket-meta {
    color: #98a1b1;
    font-size: .73rem;
    margin-top: 10px;
}

/* -------------------------------------------------
   STATUS AND PRIORITY
-------------------------------------------------- */

.status-pill {
    display: inline-block;
    padding: 5px 10px;
    border-radius: 30px;
    font-size: .68rem;
    font-weight: 800;
    text-transform: capitalize;
    background: #eef0f5;
    color: #697386;
}

.status-open {
    background: #fff4df;
    color: #b87917;
}

.status-resolved {
    background: #e4f8f0;
    color: #0b966a;
}

.status-pending {
    background: #eeeaff;
    color: #6754d9;
}

.status-closed {
    background: #edf0f4;
    color: #647084;
}

.status-other {
    background: #eaf0ff;
    color: #4969bd;
}

.priority-high {
    color: #d84e62;
    font-weight: 800;
}

.priority-medium {
    color: #d18b2e;
    font-weight: 800;
}

.priority-low {
    color: #0b9b72;
    font-weight: 800;
}

/* -------------------------------------------------
   INFO AND CHAT
-------------------------------------------------- */

.info-banner {
    background: #f0efff;
    border: 1px solid #e1dfff;
    color: #5148b5;
    border-radius: 12px;
    padding: 12px 15px;
    font-size: .83rem;
    margin: 10px 0 16px;
}

.chat-bubble {
    padding: 14px 16px;
    border-radius: 15px;
    margin: 9px 0;
    line-height: 1.55;
    font-size: .88rem;
}

.chat-user {
    background: #eeedff;
    border: 1px solid #e1dfff;
    margin-left: 12%;
    color: #28234f;
}

.chat-assistant {
    background: #fff;
    border: 1px solid var(--line);
    margin-right: 12%;
    color: #293349;
}

.chat-label {
    font-size: .69rem;
    font-weight: 800;
    opacity: .65;
    margin-bottom: 6px;
}

/* -------------------------------------------------
   AUTHENTICATION
-------------------------------------------------- */

.auth-card {
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 23px;
    padding: 30px;
    box-shadow: 0 15px 50px rgba(28,37,70,.07);
    margin-bottom: 14px;
}

.auth-logo {
    font-family: 'Manrope', sans-serif;
    font-size: 1.8rem;
    font-weight: 800;
    text-align: center;
    margin-bottom: 4px;
}

.auth-logo span {
    color: var(--primary);
}

.auth-subtitle {
    color: var(--muted);
    text-align: center;
    font-size: .85rem;
}

/* -------------------------------------------------
   BUTTONS
-------------------------------------------------- */

.stButton > button {
    border-radius: 10px;
    min-height: 42px;
    font-weight: 700;
    border: 1px solid #e6e9f0;
    transition: .15s ease;
}

.stButton > button[kind="primary"] {
    background: var(--primary);
    border-color: var(--primary);
    color: #fff;
}

.stButton > button[kind="primary"]:hover {
    background: var(--primary-dark);
    border-color: var(--primary-dark);
    box-shadow: 0 5px 15px rgba(99,91,255,.18);
}

.stButton > button:disabled {
    opacity: 1 !important;
    color: #596579 !important;
    background: #eef1f6 !important;
    border-color: #dfe4ed !important;
    cursor: not-allowed !important;
}

.stTextInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 10px !important;
}

/* -------------------------------------------------
   OTHER COMPONENTS
-------------------------------------------------- */

[data-testid="stDataFrame"] {
    border: 1px solid var(--line);
    border-radius: 12px;
    overflow: hidden;
}

.muted {
    color: var(--muted);
    font-size: .82rem;
}

.small-label {
    color: #8993a5;
    font-size: .7rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 1px;
}

.empty-state {
    background: #fff;
    border: 1px dashed #d8deea;
    border-radius: 16px;
    padding: 32px 20px;
    text-align: center;
    color: #8993a5;
}

.page-indicator {
    text-align: center;
    color: var(--muted);
    font-size: .85rem;
    font-weight: 700;
    padding-top: 10px;
}

/* -------------------------------------------------
   RESPONSIVE DESIGN
-------------------------------------------------- */

@media (max-width: 760px) {
    div[data-testid="stMainBlockContainer"] {
        padding: 1rem .8rem 2rem !important;
    }

    [data-testid="stAppViewContainer"] .main .block-container {
        padding: 1rem .8rem 2rem !important;
    }

    .hero {
        padding: 23px 20px;
    }

    .hero h1 {
        font-size: 1.5rem !important;
    }

    .metric-value {
        font-size: 1.5rem;
    }
}

/* -------------------------------------------------
   SIDEBAR BUTTONS
-------------------------------------------------- */

[data-testid="stSidebar"] .stButton > button {
    background: #1f2937 !important;
    color: #e7eaf2 !important;
    border: 1px solid #374151 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    transition: all 0.2s ease !important;
}

[data-testid="stSidebar"] .stButton > button:hover {
    background: #374151 !important;
    border-color: #635bff !important;
    color: #ffffff !important;
}

[data-testid="stSidebar"] .stButton > button:disabled {
    background: #1f2937 !important;
    color: #9ca3af !important;
    border-color: #374151 !important;
}


/* Ticket card improvements */

.ticket-card {
    background: #ffffff;
    border: 1px solid #e9edf4;
    border-radius: 15px;
    padding: 19px 20px;
    margin-bottom: 8px;
    transition: border-color .2s ease, box-shadow .2s ease;
}

.ticket-card:hover {
    border-color: #c9c6ff;
    box-shadow: 0 6px 20px rgba(60,55,150,.06);
}

.ticket-main {
    flex: 1;
    min-width: 0;
}

.ticket-id {
    color: #8b86e8;
    font-size: .68rem;
    font-weight: 800;
    letter-spacing: .8px;
    margin-bottom: 7px;
}

.ticket-title {
    color: #202a40;
    font-size: .98rem;
    font-weight: 800;
    margin-bottom: 7px;
}

.ticket-description {
    color: #7e899c;
    font-size: .82rem;
    line-height: 1.55;
}

.ticket-status {
    flex-shrink: 0;
}

.ticket-footer {
    border-top: 1px solid #f0f1f6;
    margin-top: 15px;
    padding-top: 12px;
}

.ticket-meta {
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    color: #929bad;
    font-size: .73rem;
}

.page-indicator {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 8px;
    color: #929bad;
    font-size: .76rem;
    font-weight: 700;
    padding: 10px 0;
}

.page-indicator strong {
    color: #635bff;
    font-size: .95rem;
}

/* Ticket search and filter toolbar */

[data-testid="stMain"] h3 {
    margin-bottom: 12px;
}

[data-testid="stMain"] input {
    border-radius: 10px !important;
}

[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff;
    border: 1px solid #e9edf4;
    border-radius: 15px;
    padding: 12px 16px;
}

[data-testid="stMain"] [data-testid="stSelectbox"] label,
[data-testid="stMain"] [data-testid="stTextInput"] label {
    color: #596579;
    font-weight: 700;
    font-size: .8rem;
}

/* Ticket workspace overview */

.ticket-summary-title {
    font-family: 'Manrope', sans-serif;
    font-size: 1.05rem;
    font-weight: 800;
    margin-bottom: 14px;
}

.metric-card {
    height: 100%;
    box-sizing: border-box;
}

@media (max-width: 760px) {
    .metric-card {
        min-height: 110px;
        padding: 15px;
    }

    .metric-value {
        font-size: 1.5rem;
    }
}

/* Clear ticket filters button */

[data-testid="stMain"] button[kind="secondary"] {
    transition: all .2s ease;
}

[data-testid="stMain"] button[kind="secondary"]:hover {
    border-color: #635bff !important;
    color: #635bff !important;
}

/* Ticket details overview */

.ticket-id {
    color: #766bdf;
    font-size: .7rem;
    font-weight: 800;
    letter-spacing: 1px;
    margin-bottom: 9px;
}

.ticket-card h4 {
    margin-bottom: 10px;
}

.ticket-overview {
    background: #ffffff;
    border-radius: 17px;
}

@media (max-width: 760px) {
    .ticket-details-label {
        font-size: .68rem;
    }
}


.similar-ticket-card {
    margin-top: 12px;
    margin-bottom: 8px;
    border-left: 3px solid #8b83f5;
}

.similar-ticket-card .ticket-id {
    color: #766bdf;
}

.similar-ticket-card .ticket-title {
    font-size: .92rem;
}


/* Create ticket form */
[data-testid="stExpander"] {
    border: 1px solid #e9edf4;
    border-radius: 15px;
    background: #ffffff;
}

[data-testid="stExpander"] summary {
    font-weight: 750;
    color: #273249;
}

[data-testid="stForm"] {
    border: none;
    padding: 10px 2px 2px;
}

[data-testid="stForm"] textarea {
    min-height: 130px;
}

[data-testid="stForm"] button[kind="primaryFormSubmit"] {
    border-radius: 10px;
    font-weight: 750;
}


/* SIDEBAR BRAND */
.sidebar-brand {
    padding: 8px 4px 24px;
}

.sidebar-brand .brand {
    color: #ffffff;
    font-family: 'Manrope', sans-serif;
    font-size: 1.65rem;
    font-weight: 850;
    letter-spacing: -1px;
}

.sidebar-brand .brand span {
    color: #a49cff;
}

.sidebar-caption {
    color: #929db1;
    font-size: .61rem;
    font-weight: 750;
    letter-spacing: 1.2px;
    margin-top: 5px;
}

/* USER PROFILE */
.sidebar-profile {
    background: rgba(255,255,255,.055);
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 13px;
    padding: 14px;
    margin-bottom: 20px;
}

.sidebar-profile-label {
    color: #8995aa;
    font-size: .61rem;
    font-weight: 800;
    letter-spacing: 1px;
    margin-bottom: 8px;
}

.sidebar-user-name {
    color: #ffffff;
    font-size: .88rem;
    font-weight: 800;
    overflow-wrap: anywhere;
}

.sidebar-user-email {
    color: #a5afc0;
    font-size: .72rem;
    margin-top: 4px;
    overflow-wrap: anywhere;
}

/* NAVIGATION */
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    color: #d3d9e5;
    font-size: .86rem;
    font-weight: 650;
}

/* SIDEBAR BUTTONS */
[data-testid="stSidebar"] [data-testid="stButton"] button {
    background: rgba(255,255,255,.07) !important;
    color: #e9ecf5 !important;
    border: 1px solid rgba(255,255,255,.10) !important;
    border-radius: 10px !important;
    min-height: 42px;
    font-weight: 700 !important;
    transition: all .2s ease;
}

[data-testid="stSidebar"] [data-testid="stButton"] button:hover {
    background: rgba(139,130,255,.19) !important;
    border-color: rgba(164,156,255,.45) !important;
    color: #ffffff !important;
}

/* BACKEND CONNECTION */
.sidebar-connection {
    display: flex;
    align-items: center;
    gap: 9px;
    font-size: .76rem;
    font-weight: 700;
    padding: 5px 2px;
}

.sidebar-connection.online {
    color: #62dfb0;
}

.sidebar-connection.offline {
    color: #ff9eaa;
}

.connection-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: currentColor;
    display: inline-block;
}

/* DASHBOARD SECTION SPACING */
[data-testid="stMain"] h3 {
    margin-top: 8px;
    margin-bottom: 14px;
}

/* DASHBOARD HERO */
.hero {
    margin-bottom: 24px;
}

/* DASHBOARD METRICS */
.metric-card {
    height: 100%;
    box-sizing: border-box;
    transition: transform .2s ease, box-shadow .2s ease;
}

.metric-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 24px rgba(35, 45, 85, .07);
}


/* ANALYTICS PAGE */
[data-testid="stMain"] [data-testid="stDataFrame"] {
    border: 1px solid #e9edf4;
    border-radius: 12px;
    overflow: hidden;
}

[data-testid="stMain"] [data-testid="stDataFrame"] iframe {
    border-radius: 12px;
}

[data-testid="stMain"] [data-testid="stHorizontalBlock"] {
    align-items: stretch;
}

/* ANALYTICS REFRESH BUTTON */
[data-testid="stMain"] [data-testid="stButton"] button {
    border-radius: 10px;
    font-weight: 700;
}

/* AI ASSISTANT WORKSPACE */
[data-testid="stMain"] [data-testid="stTabs"] {
    margin-top: 12px;
}

[data-testid="stMain"] [data-testid="stTabs"] button {
    font-weight: 700;
    font-size: .84rem;
}

[data-testid="stMain"] [data-testid="stTabs"] [aria-selected="true"] {
    color: #635bff;
}

[data-testid="stMain"] [data-testid="stSelectbox"] {
    margin-bottom: 4px;
}

[data-testid="stMain"] [data-testid="stSelectbox"] label {
    color: #596579;
    font-weight: 700;
    font-size: .8rem;
}

/* AI SUGGESTIONS */
.ai-suggestion-output {
    background: #ffffff;
    border: 1px solid #e9edf4;
    border-radius: 14px;
    padding: 20px;
    line-height: 1.7;
}

[data-testid="stMain"] [data-testid="stDownloadButton"] button {
    border-radius: 10px;
    font-weight: 700;
}

[data-testid="stMain"] [data-testid="stAlert"] {
    border-radius: 11px;
}

/* AI GENERATION BUTTON */
[data-testid="stMain"] button[kind="primary"] {
    border-radius: 10px;
    font-weight: 750;
}



"""

st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

# =====================================================================
# STATE & NAVIGATION
# =====================================================================

NAV_PAGES = ["Dashboard", "Support tickets", "AI assistant", "Analytics"]
NAV_PARENT = {"Ticket details": "Support tickets"}


def default_state():
    return {
        "token": None,
        "user": None,
        "page": "Dashboard",
        "nav": "Dashboard",
        "selected_ticket": None,
        "ai_suggestions": {},
        "ai_generation_errors": {},
        "chat_messages": {},
        "conversation_ids": {},
        "backend_online": None,
        "flash": None,
        "chat_loaded": {},
        "pending_nav": None,
        "pending_logout": False,
        # Per-session cache version. Bumping it invalidates this user's
        # cached API data without touching other users' caches.
        "data_version": 0,
        # Ticket list pagination.
        "ticket_page": 1,
        "ticket_filter_sig": None,
    }


def init_state():
    for key, value in default_state().items():
        st.session_state.setdefault(key, value)


init_state()


def go(page, ticket_id=None):
    st.session_state.page = page
    st.session_state.pending_nav = NAV_PARENT.get(page, page)

    if ticket_id is not None:
        st.session_state.selected_ticket = ticket_id


def on_nav_change():
    st.session_state.page = st.session_state.nav


def flash(message, icon="✅"):
    st.session_state.flash = (message, icon)


def show_flash():
    if st.session_state.flash:
        message, icon = st.session_state.flash
        st.session_state.flash = None
        st.toast(message, icon=icon)


def request_logout():
    st.session_state.pending_logout = True


def show_error(exc):
    if getattr(exc, "status_code", None) == 401 and st.session_state.token:
        request_logout()
        st.session_state.flash = (
            "Your session expired. Please sign in again.",
            "🔒",
        )
        st.rerun()

    st.error(str(exc))


def change_ticket_page(delta):
    st.session_state.ticket_page += delta


# =====================================================================
# DATA (cached per user via token + data_version)
# =====================================================================

@st.cache_data(ttl=15, show_spinner=False, max_entries=128)
def fetch_tickets(token, version):
    result = api.get_tickets(token)
    return result if isinstance(result, list) else []


@st.cache_data(ttl=15, show_spinner=False, max_entries=256)
def fetch_ticket(token, ticket_id, version):
    return api.get_ticket(token, ticket_id)


@st.cache_data(ttl=30, show_spinner=False, max_entries=64)
def fetch_dashboard_analytics(token, version):
    return api.get_dashboard_analytics(token=token)


@st.cache_data(ttl=30, show_spinner=False, max_entries=64)
def fetch_feedback_analytics(token, version):
    return api.get_feedback_analytics(token=token)


@st.cache_data(ttl=30, show_spinner=False, max_entries=64)
def fetch_suggestion_performance(token, version):
    return api.get_suggestion_performance(token=token)


def invalidate_data():
    """Invalidate this session's cached tickets and analytics only."""
    st.session_state.data_version += 1


# Backwards-compatible name used across the pages below.
invalidate_tickets = invalidate_data


def load_tickets():
    try:
        return fetch_tickets(
            st.session_state.token,
            st.session_state.data_version,
        )
    except APIError as exc:
        show_error(exc)
        return []


def normalize_status(status):
    return " ".join(
        str(status or "unknown")
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
        .split()
    )


def count_status(tickets, *statuses):
    wanted = {normalize_status(status) for status in statuses}

    return sum(
        1
        for ticket in tickets
        if isinstance(ticket, dict)
        and normalize_status(ticket.get("status")) in wanted
    )


def to_number(value, default=0.0):
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (ValueError, TypeError, OverflowError):
        return default


def backend_check():
    try:
        api.request("GET", "/")
        st.session_state.backend_online = True
    except Exception:
        st.session_state.backend_online = False


# =====================================================================
# TEXT / HTML HELPERS
# =====================================================================

def esc(value):
    return html.escape(str(value))


def safe_text(value, fallback="—"):
    if value is None or value == "" or isinstance(value, (dict, list)):
        return fallback

    return str(value)


def snippet(value, limit=240):
    text = " ".join(safe_text(value, "").split())

    if len(text) > limit:
        text = text[:limit].rstrip() + "…"

    return esc(text)


def render_html(markup):
    cleaned = "\n".join(
        line.strip()
        for line in markup.splitlines()
        if line.strip()
    )

    st.markdown(cleaned, unsafe_allow_html=True)


def card(name):
    return st.container(border=True, key=f"card-{name}")


def status_class(status):
    v = str(status or "").lower()

    if "resolve" in v:
        return "status-resolved"
    if "pending" in v or "progress" in v or "waiting" in v:
        return "status-pending"
    if "open" in v or "new" in v:
        return "status-open"
    if "closed" in v:
        return "status-closed"

    return "status-other"


def status_badge(status):
    return (
        f'<span class="status-pill {status_class(status)}">'
        f'{esc(status or "Unknown")}</span>'
    )


def priority_class(priority):
    v = str(priority or "").lower()

    if v in ("high", "urgent"):
        return "priority-high"

    return {
        "medium": "priority-medium",
        "low": "priority-low",
    }.get(v, "")


def ticket_date(ticket):
    value = ticket.get("created_at") or ticket.get("created_on")

    if not value:
        return "Date not available"

    try:
        return datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        ).strftime("%d %b %Y")
    except (ValueError, TypeError):
        return str(value)





def extract_text(value):
    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (int, float)):
        return str(value)

    if isinstance(value, list):
        return "\n\n".join(
            text for text in (extract_text(item) for item in value)
            if text
        )

    if isinstance(value, dict):
        sections = []

        # Handle the confidence section.
        confidence = value.get("confidence")

        if isinstance(confidence, dict):
            score = confidence.get("score")
            level = confidence.get("level")
            reason = confidence.get("reason")

            if score is not None:
                sections.append(f"**Confidence score:** {score}")

            if level:
                sections.append(f"**Confidence level:** {level}")

            if reason:
                sections.append(f"**Confidence reason:** {reason}")

        # Handle nested suggestions.
        suggestions = value.get("suggestions")

        if isinstance(suggestions, dict):
            for key, heading in [
                ("likely_causes", "Likely causes"),
                ("initial_steps", "Initial troubleshooting steps"),
                ("further_investigation", "Further investigation"),
            ]:
                items = suggestions.get(key, [])

                if not items:
                    continue

                formatted_items = []

                for index, item in enumerate(items, start=1):
                    if isinstance(item, dict):
                        suggestion = item.get("suggestion", "")

                        if isinstance(suggestion, dict):
                            text = suggestion.get("action", "")

                            expected = suggestion.get("expected_result", "")
                            if expected:
                                text += f"\n   Expected result: {expected}"
                        else:
                            text = str(suggestion)

                        status = item.get("status")
                        reason = item.get("reason")

                        if status:
                            text += f"\n   Status: {status}"

                        if reason:
                            text += f"\n   Reason: {reason}"
                    else:
                        text = extract_text(item)

                    if text:
                        formatted_items.append(f"{index}. {text}")

                if formatted_items:
                    sections.append(
                        f"**{heading}**\n\n" +
                        "\n\n".join(formatted_items)
                    )

        # Handle historical summary and escalation criteria.
        for key, heading in [
            ("historical_resolution_summary", "Historical resolution summary"),
            ("escalation_criteria", "Escalation criteria"),
        ]:
            text = extract_text(value.get(key))

            if text:
                sections.append(f"**{heading}**\n\n{text}")

        if sections:
            return "\n\n".join(sections)

        # Handle common API response wrappers.
        for key in (
            "response", "message", "content",
            "text", "answer", "result", "reply"
        ):
            if key in value:
                result = extract_text(value[key])
                if result:
                    return result

        return ""

    return str(value)



# =====================================================================
# TICKET FILTERING / SORTING
# =====================================================================

def created_key(ticket):
    return str(ticket.get("created_at") or ticket.get("created_on") or "")


def sort_tickets(tickets, mode="Newest first"):
    if mode == "Oldest first":
        return sorted(tickets, key=created_key)

    newest_first = sorted(tickets, key=created_key, reverse=True)

    if mode == "Highest priority":
        # Sorting is stable, so newest stays first within each priority.
        return sorted(
            newest_first,
            key=lambda t: PRIORITY_RANK.get(
                normalize_status(t.get("priority")), 3
            ),
        )

    return newest_first


def filter_tickets(tickets, query, status, priority):
    query = query.lower().strip()
    result = []

    for t in tickets:
        if not isinstance(t, dict):
            continue

        haystack = (
            f"{t.get('title') or ''} {t.get('description') or ''}"
        ).lower()

        if query and query not in haystack:
            continue

        if (
            status != ALL_STATUSES
            and normalize_status(t.get("status")) != status
        ):
            continue

        if (
            priority != ALL_PRIORITIES
            and normalize_status(t.get("priority")) != priority
        ):
            continue

        result.append(t)

    return result


def extract_similar(raw, current_id, limit=3):
    """Normalise the similar-ticket response and drop the current ticket."""
    items = raw.get("results", []) if isinstance(raw, dict) else raw

    if not isinstance(items, list):
        return []

    result = []

    for item in items:
        if not isinstance(item, dict):
            continue

        item_id = item.get("id", item.get("ticket_id"))

        if item_id is not None and str(item_id) == str(current_id):
            continue

        result.append(item)

    return result[:limit]


# =====================================================================
# UI COMPONENTS
# =====================================================================

def page_header(eyebrow, title, subtitle):
    st.markdown(
        f'<div class="page-eyebrow">{esc(eyebrow)}</div>',
        unsafe_allow_html=True,
    )

    st.title(title)

    st.markdown(
        f'<div class="page-subtitle">{esc(subtitle)}</div>',
        unsafe_allow_html=True,
    )


def section_title(title, caption=None):
    st.markdown(
        f'<div class="section-heading">{esc(title)}</div>',
        unsafe_allow_html=True,
    )

    if caption:
        st.markdown(
            f'<div class="section-caption">{esc(caption)}</div>',
            unsafe_allow_html=True,
        )


def metric_card(label, value, note=""):
    render_html(f"""
        <div class="metric-card">
            <div class="metric-label">{esc(label)}</div>
            <div class="metric-value">{esc(value)}</div>
            <div class="metric-note">{esc(note)}</div>
        </div>
    """)


def empty_state(title, message):
    render_html(f"""
        <div class="empty-state">
            <div style="font-size:1.8rem;margin-bottom:8px;">✦</div>
            <div style="font-weight:800;color:#344057;margin-bottom:5px;">
                {esc(title)}
            </div>
            <div style="font-size:.82rem;">{esc(message)}</div>
        </div>
    """)


def info_banner(text):
    st.markdown(
        f'<div class="info-banner">{esc(text)}</div>',
        unsafe_allow_html=True,
    )




def chat_bubble(role, content, placeholder=None):
    css = "chat-user" if role == "user" else "chat-assistant"
    label = "You" if role == "user" else "OmniCopy AI"

    target = placeholder if placeholder is not None else st.empty()

    with target.container():
        st.markdown(
            f'<div class="chat-bubble {css}">'
            f'<div class="chat-label">{label}</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(content)



def ticket_card(ticket):
    tid = ticket.get("id")
    priority = safe_text(ticket.get("priority"), "Normal")
    title = safe_text(ticket.get("title"), "Untitled ticket")
    description = snippet(
        ticket.get("description") or "No description provided."
    )
    created = ticket_date(ticket)

    render_html(f"""
        <div class="ticket-card">
            <div class="ticket-head">
                <div class="ticket-main">
                    <div class="ticket-id">TICKET #{esc(tid)}</div>

                    <div class="ticket-title">
                        {esc(title)}
                    </div>

                    <div class="ticket-description">
                        {description}
                    </div>
                </div>

                <div class="ticket-status">
                    {status_badge(ticket.get("status"))}
                </div>
            </div>

            <div class="ticket-footer">
                <div class="ticket-meta">
                    <span>Created {esc(created)}</span>
                    <span class="{priority_class(ticket.get("priority"))}">
                        {esc(priority)} priority
                    </span>
                </div>
            </div>
        </div>
    """)

    st.button(
        "Open ticket →",
        key=f"open_ticket_{tid}",
        use_container_width=True,
        on_click=go,
        args=("Ticket details", tid),
    )

    st.write("")



def pagination_controls(page, total_pages):
    if total_pages <= 1:
        return

    st.write("")

    prev_col, label_col, next_col = st.columns([1, 2, 1])

    prev_col.button(
        "← Previous",
        key="tickets_prev_page",
        disabled=page <= 1,
        use_container_width=True,
        on_click=change_ticket_page,
        args=(-1,),
    )

    label_col.markdown(
        f'''
        <div class="page-indicator">
            <span>PAGE</span>
            <strong>{page}</strong>
            <span>OF</span>
            <strong>{total_pages}</strong>
        </div>
        ''',
        unsafe_allow_html=True,
    )

    next_col.button(
        "Next →",
        key="tickets_next_page",
        disabled=page >= total_pages,
        use_container_width=True,
        on_click=change_ticket_page,
        args=(1,),
    )

    st.write("")


# =====================================================================
# AUTH
# =====================================================================

def login_form():
    with st.form("login_form"):
        email = st.text_input(
            "Email address",
            placeholder="you@example.com",
        )

        password = st.text_input(
            "Password",
            type="password",
        )

        submitted = st.form_submit_button(
            "Sign in to OmniCopy",
            type="primary",
            use_container_width=True,
        )

    if not submitted:
        return

    if not email.strip() or not password:
        st.warning("Enter your email and password.")
        return

    with st.spinner("Signing you in..."):
        try:
            result = api.login_user(email.strip(), password)

            token = (
                result.get("access_token")
                if isinstance(result, dict)
                else None
            )

            if not token:
                st.error("The server did not return an access token.")
                return

            st.session_state.user = api.get_current_user(token)
            st.session_state.token = token

            go("Dashboard")
            flash("Welcome to OmniCopy.", "👋")
            st.rerun()

        except APIError as exc:
            show_error(exc)


def register_form():
    with st.form("register_form"):
        name = st.text_input(
            "Full name",
            placeholder="Your name",
        )

        email = st.text_input(
            "Email address",
            placeholder="you@example.com",
        )

        password = st.text_input(
            "Password",
            type="password",
        )

        confirm = st.text_input(
            "Confirm password",
            type="password",
        )

        submitted = st.form_submit_button(
            "Create account",
            type="primary",
            use_container_width=True,
        )

    if not submitted:
        return

    if not name.strip() or not email.strip() or not password:
        st.warning("Complete all fields.")

    elif password != confirm:
        st.warning("The passwords do not match.")

    else:
        with st.spinner("Creating your account..."):
            try:
                api.register_user(
                    name.strip(),
                    email.strip(),
                    password,
                )

                st.success("Account created. You can now sign in.")

            except APIError as exc:
                show_error(exc)


def auth_screen():
    _, center, _ = st.columns([1, 1.15, 1])

    with center:
        st.write("")

        render_html("""
            <div class="auth-card">
                <div class="auth-logo">
                    Omni<span>Copy</span> ✦
                </div>
                <div class="auth-subtitle">
                    Support intelligence, designed for faster resolutions.
                </div>
            </div>
        """)

        mode = st.radio(
            "Authentication",
            ["Sign in", "Create account"],
            horizontal=True,
            label_visibility="collapsed",
        )

        if mode == "Sign in":
            login_form()
        else:
            register_form()

        st.markdown(
            '<div style="text-align:center;color:#9aa3b4;'
            'font-size:.72rem;margin-top:20px;">'
            'OmniCopy · AI-powered support workspace</div>',
            unsafe_allow_html=True,
        )


# =====================================================================
# SIDEBAR
# =====================================================================


def render_sidebar():
    with st.sidebar:
        # BRAND
        render_html("""
            <div class="sidebar-brand">
                <div class="brand">Omni<span>Copy</span> ✦</div>
                <div class="sidebar-caption">
                    SUPPORT INTELLIGENCE PLATFORM
                </div>
            </div>
        """)

        # USER PROFILE
        user = st.session_state.user or {}

        render_html(f"""
            <div class="sidebar-profile">
                <div class="sidebar-profile-label">WORKSPACE ACCOUNT</div>
                <div class="sidebar-user-name">
                    {esc(safe_text(user.get("name"), "Workspace user"))}
                </div>
                <div class="sidebar-user-email">
                    {esc(safe_text(user.get("email"), ""))}
                </div>
            </div>
        """)

        # NAVIGATION
        st.radio(
            "Workspace",
            NAV_PAGES,
            key="nav",
            on_change=on_nav_change,
            label_visibility="collapsed",
        )

        st.markdown("---")

        # WORKSPACE ACTIONS
        if st.button(
            "↻  Refresh workspace",
            key="sidebar_refresh",
            use_container_width=True,
        ):
            invalidate_data()
            st.session_state.backend_online = None
            st.rerun()

        st.button(
            "⇥  Sign out",
            key="sidebar_signout",
            use_container_width=True,
            on_click=request_logout,
        )

        st.markdown("---")

        # BACKEND STATUS
        if st.session_state.backend_online is None:
            backend_check()

        if st.session_state.backend_online:
            render_html("""
                <div class="sidebar-connection online">
                    <span class="connection-dot"></span>
                    Backend connected
                </div>
            """)
        else:
            render_html("""
                <div class="sidebar-connection offline">
                    <span class="connection-dot"></span>
                    Backend unavailable
                </div>
            """)

            st.caption(f"Cannot reach the API at {api.BASE_URL}.")

# =====================================================================
# DASHBOARD
# =====================================================================


def dashboard_page():
    page_header(
        "OVERVIEW",
        "Your support workspace",
        "A clear view of your tickets, team workload and AI-assisted resolutions.",
    )

    # PERSONALIZED GREETING
    first_name = safe_text(
        (st.session_state.user or {}).get("name"),
        "there",
    ).strip().split(" ")[0] or "there"

    render_html(f"""
        <div class="hero">
            <div class="hero-tag">✦ OMNICOPY INTELLIGENCE</div>
            <h1>Good to have you here, {esc(first_name)}.</h1>
            <p>
                Stay on top of incoming issues, discover patterns and
                resolve support requests with AI assistance.
            </p>
        </div>
    """)

    # LOAD TICKETS
    tickets = [
        t for t in load_tickets()
        if isinstance(t, dict)
    ]

    total = len(tickets)
    open_n = count_status(tickets, *OPEN_STATUSES)
    pending_n = count_status(tickets, *PENDING_STATUSES)
    resolved_n = count_status(tickets, *DONE_STATUSES)

    # WORKSPACE METRICS
    st.markdown("### Workspace overview")

    cols = st.columns(4)

    with cols[0]:
        metric_card(
            "Total tickets",
            total,
            "All tickets in your workspace",
        )

    with cols[1]:
        metric_card(
            "Open tickets",
            open_n,
            "Awaiting action",
        )

    with cols[2]:
        metric_card(
            "Pending tickets",
            pending_n,
            "In progress or waiting",
        )

    with cols[3]:
        metric_card(
            "Resolved tickets",
            resolved_n,
            "Completed requests",
        )

    st.write("")

    # ACTIVITY AND QUICK ACTIONS
    left, right = st.columns([1.35, 1])

    with left, card("activity"):
        section_title(
            "Ticket activity",
            "Current distribution by ticket status",
        )

        if tickets:
            other = max(
                total - open_n - pending_n - resolved_n,
                0,
            )

            chart_data = pd.DataFrame({
                "Status": [
                    "Open",
                    "Pending",
                    "Resolved",
                    "Other",
                ],
                "Tickets": [
                    open_n,
                    pending_n,
                    resolved_n,
                    other,
                ],
            }).set_index("Status")

            st.bar_chart(
                chart_data,
                height=250,
            )

            st.caption(
                f"Showing the distribution of all {total} tickets."
            )

        else:
            empty_state(
                "No ticket activity yet",
                "Create a ticket to start tracking support requests.",
            )

    with right, card("quick-actions"):
        section_title(
            "Quick actions",
            "Common tasks, one click away",
        )

        st.button(
            "＋ Create a support ticket",
            type="primary",
            use_container_width=True,
            on_click=go,
            args=("Support tickets",),
        )

        st.button(
            "✦ Open AI assistant",
            use_container_width=True,
            on_click=go,
            args=("AI assistant",),
        )

        st.button(
            "▥ View analytics",
            use_container_width=True,
            on_click=go,
            args=("Analytics",),
        )

    # RECENT TICKETS
    st.markdown("### Recent tickets")

    st.caption("The five most recently created support tickets.")

    recent = sort_tickets(
        tickets,
        "Newest first",
    )[:5]

    if not recent:
        empty_state(
            "Nothing here yet",
            "Your latest support tickets will appear here.",
        )

    else:
        for ticket in recent:
            ticket_card(ticket)

# =====================================================================
# TICKETS
# =====================================================================


def create_ticket_form():
    with st.expander("＋ Create a new ticket", expanded=False):
        st.markdown("### Create support ticket")
        st.caption(
            "Describe the issue clearly so your support team can understand it."
        )

        with st.form("create_ticket_form"):
            title = st.text_input(
                "Ticket title",
                placeholder="e.g. Unable to log in to my account",
                max_chars=150,
            )

            description = st.text_area(
                "Issue description",
                height=150,
                placeholder=(
                    "Explain what happened, when it started, "
                    "and any relevant details..."
                ),
                max_chars=3000,
            )

            st.caption("Provide a short title and a clear description.")

            submitted = st.form_submit_button(
                "＋ Create ticket",
                type="primary",
                use_container_width=True,
            )

        if not submitted:
            return

        title = title.strip()
        description = description.strip()

        if not title or not description:
            st.warning("Please enter both a title and a description.")
            return

        try:
            with st.spinner("Creating your ticket..."):
                api.create_ticket(
                    st.session_state.token,
                    title,
                    description,
                )

            invalidate_data()
            flash("Ticket created successfully.")
            st.rerun()

        except APIError as exc:
            show_error(exc)


def clear_ticket_filters():
    st.session_state.ticket_search = ""
    st.session_state.ticket_status_filter = ALL_STATUSES
    st.session_state.ticket_priority_filter = ALL_PRIORITIES
    st.session_state.ticket_sort_filter = "Newest first"

    st.session_state.ticket_page = 1
    st.session_state.ticket_filter_sig = None


def tickets_page():
    page_header(
        "WORKSPACE",
        "Support tickets",
        "Create, organize and resolve customer support requests.",
    )

    create_ticket_form()

    tickets = [t for t in load_tickets() if isinstance(t, dict)]


    # Ticket summary
    total = len(tickets)

    open_n = count_status(tickets, *OPEN_STATUSES)
    pending_n = count_status(tickets, *PENDING_STATUSES)
    resolved_n = count_status(tickets, *DONE_STATUSES)

    st.markdown("### Workspace overview")

    summary_cols = st.columns(4)

    with summary_cols[0]:
        metric_card(
            "Total tickets",
            total,
            "All support requests",
        )

    with summary_cols[1]:
        metric_card(
            "Open tickets",
            open_n,
            "Awaiting action",
        )

    with summary_cols[2]:
        metric_card(
            "Pending tickets",
            pending_n,
            "In progress or waiting",
        )

    with summary_cols[3]:
        metric_card(
            "Resolved tickets",
            resolved_n,
            "Completed requests",
        )

    st.write("")


# Search bar
    st.markdown("### Find a ticket")

    query = st.text_input(
        "Search tickets",
        placeholder="Search by ticket title or description...",
        help="Search across your support tickets.",
        key="ticket_search",
    )

    # Filter toolbar
    with st.container(border=True):
        st.markdown("**Filter and organize**")

        c1, c2, c3 = st.columns(3)

        statuses = sorted({
            normalize_status(t.get("status"))
            for t in tickets
        })

        priorities = sorted({
            normalize_status(t.get("priority"))
            for t in tickets
        })

        status = c1.selectbox(
            "Status",
            [ALL_STATUSES] + statuses,
            format_func=lambda s: (
                s if s == ALL_STATUSES else s.title()
            ),
            key="ticket_status_filter",
        )

        priority = c2.selectbox(
            "Priority",
            [ALL_PRIORITIES] + priorities,
            format_func=lambda p: (
                p if p == ALL_PRIORITIES else p.title()
            ),
            key="ticket_priority_filter",
        )

        sort_mode = c3.selectbox(
            "Sort by",
            SORT_OPTIONS,
            key="ticket_sort_filter",
        )


        st.button(
            "↺ Clear filters",
            key="clear_ticket_filters",
            on_click=clear_ticket_filters,
            use_container_width=True,
        )



    filtered = sort_tickets(
        filter_tickets(tickets, query, status, priority),
        sort_mode,
    )

    # Reset to the first page whenever the filters or sorting change.
    signature = (query.strip().lower(), status, priority, sort_mode)

    if st.session_state.ticket_filter_sig != signature:
        st.session_state.ticket_filter_sig = signature
        st.session_state.ticket_page = 1

    total_pages = max(math.ceil(len(filtered) / PAGE_SIZE), 1)
    page = min(max(st.session_state.ticket_page, 1), total_pages)
    st.session_state.ticket_page = page

    start = (page - 1) * PAGE_SIZE
    visible = filtered[start:start + PAGE_SIZE]

    if filtered:
        summary = (
            f"Showing {start + 1}–{start + len(visible)} "
            f"of {len(filtered)} matching tickets"
        )
        if len(filtered) != len(tickets):
            summary += f" ({len(tickets)} total)"
    else:
        summary = f"Showing 0 of {len(tickets)} tickets"

    st.markdown(
        f'<div class="muted" style="margin:14px 0;">{esc(summary)}</div>',
        unsafe_allow_html=True,
    )

    if not filtered:
        empty_state(
            "No matching tickets",
            "Try changing your search or filters, or create a new ticket.",
        )

    for ticket in visible:
        ticket_card(ticket)

    pagination_controls(page, total_pages)



def ticket_details_page():
    ticket_id = st.session_state.selected_ticket

    if not ticket_id:
        st.info("Choose a ticket from the Support tickets page first.")

        st.button(
            "Go to tickets",
            on_click=go,
            args=("Support tickets",),
        )
        return

    token = st.session_state.token

    try:
        ticket = fetch_ticket(
            token,
            ticket_id,
            st.session_state.data_version,
        )

    except APIError as exc:
        show_error(exc)

        st.button(
            "← Back to tickets",
            on_click=go,
            args=("Support tickets",),
        )
        return

    # Page heading
    page_header(
        f"TICKET #{ticket_id}",
        safe_text(ticket.get("title"), "Ticket details"),
        "Review the issue, update its status and manage the resolution.",
    )

    st.button(
        "← Back to tickets",
        on_click=go,
        args=("Support tickets",),
    )

    # -------------------------------------------------
    # TICKET OVERVIEW
    # -------------------------------------------------

    with card("ticket-overview"):

        left, right = st.columns([3, 1])

        with left:
            st.markdown(
                f'<div class="ticket-id">TICKET #{esc(ticket_id)}</div>',
                unsafe_allow_html=True,
            )

            st.markdown("#### Issue description")

            st.write(
                safe_text(
                    ticket.get("description"),
                    "No description available.",
                )
            )

        with right:
            st.markdown("#### Status")

            st.markdown(
                status_badge(ticket.get("status")),
                unsafe_allow_html=True,
            )

            st.markdown("#### Priority")

            st.markdown(
                f'<span class="{priority_class(ticket.get("priority"))}">'
                f'{esc(safe_text(ticket.get("priority"), "Normal"))}'
                f'</span>',
                unsafe_allow_html=True,
            )

        st.divider()

        st.markdown("#### Ticket information")

        m1, m2, m3 = st.columns(3)

        with m1:
            st.markdown("**Ticket ID**")
            st.write(f"#{ticket.get('id', ticket_id)}")

        with m2:
            st.markdown("**Created by**")
            st.write(safe_text(ticket.get("created_by")))

        with m3:
            st.markdown("**Created on**")
            st.write(ticket_date(ticket))

        if ticket.get("resolution"):
            st.divider()
            st.markdown("#### Resolution")
            st.success(str(ticket["resolution"]))

    # -------------------------------------------------
    # STATUS AND RESOLUTION MANAGEMENT
    # -------------------------------------------------

    left, right = st.columns(2)

    with left, card("update-status"):
        section_title(
            "Update status",
            "Change the current ticket status.",
        )

        current = safe_text(ticket.get("status"), "open")

        options = list(dict.fromkeys([
            str(current or "OPEN").upper().replace(" ", "_"),
            "OPEN",
            "PENDING",
            "IN_PROGRESS",
            "CLOSED",
            *(
                ["RESOLVED"]
                if str(current or "").upper() == "RESOLVED"
                else []
            ),
        ]))

        new_status = st.selectbox(
            "Ticket status",
            options,
            key=f"status_{ticket_id}",
        )

        if st.button(
            "Save status",
            type="primary",
            use_container_width=True,
        ):
            try:
                api.update_ticket_status(
                    token,
                    ticket_id,
                    new_status,
                )

                invalidate_data()
                flash("Ticket status updated.")
                st.rerun()

            except APIError as exc:
                show_error(exc)

    with right, card("resolve-ticket"):
        section_title(
            "Resolve ticket",
            "Save the final resolution.",
        )

        resolution = st.text_area(
            "Resolution notes",
            value=safe_text(ticket.get("resolution"), ""),
            placeholder="Describe how the issue was resolved...",
            height=100,
            key=f"resolution_{ticket_id}",
        )

        if st.button(
            "Mark as resolved",
            type="primary",
            use_container_width=True,
        ):
            if not resolution.strip():
                st.warning("Enter resolution notes first.")

            else:
                try:
                    api.resolve_ticket(
                        token,
                        ticket_id,
                        resolution.strip(),
                    )

                    invalidate_data()
                    flash("Ticket resolved.")
                    st.rerun()

                except APIError as exc:
                    show_error(exc)


    # SIMILAR TICKETS
    st.markdown("### Similar tickets")
    st.caption("Find previously reported issues related to this ticket.")

    if st.button(
        "✦ Find similar tickets",
        key=f"find_similar_{ticket_id}",
        use_container_width=True,
    ):
        try:
            with st.spinner("Finding related tickets..."):
                raw = api.search_similar_tickets(
                    st.session_state.token,
                    safe_text(
                        ticket.get("description"),
                        ticket.get("title", ""),
                    )[:500],
                    limit=4,
                )

            st.session_state[f"similar_{ticket_id}"] = extract_similar(
                raw,
                ticket_id,
            )

        except APIError as exc:
            show_error(exc)

    similar = st.session_state.get(f"similar_{ticket_id}")

    if similar is None:
        st.info("Click the button above to discover related support tickets.")

    elif not similar:
        st.info("No similar tickets found.")

    else:
        st.markdown(f"**{len(similar)} related tickets found**")

        for item in similar:
            item_id = item.get("id", item.get("ticket_id"))
            item_title = safe_text(item.get("title"), "Related ticket")
            item_description = snippet(
                item.get("description") or "No description available."
            )

            render_html(f"""
                <div class="ticket-card similar-ticket-card">
                    <div class="ticket-id">
                        RELATED TICKET #{esc(item_id)}
                    </div>
                    <div class="ticket-title">
                        {esc(item_title)}
                    </div>
                    <div class="ticket-description">
                        {item_description}
                    </div>
                </div>
            """)

            if item_id is not None:
                st.button(
                    "View related ticket →",
                    key=f"open_similar_{ticket_id}_{item_id}",
                    use_container_width=True,
                    on_click=go,
                    args=("Ticket details", item_id),
                )


    # -------------------------------------------------
    # DANGER ZONE
    # -------------------------------------------------

    with st.expander("Danger zone"):
        st.warning("Deleting a ticket cannot be undone.")

        confirmed = st.checkbox(
            "I understand that this ticket will be permanently deleted.",
            key=f"confirm_delete_{ticket_id}",
        )

        if st.button(
            "Delete ticket",
            disabled=not confirmed,
        ):
            try:
                api.delete_ticket(token, ticket_id)

                invalidate_data()
                st.session_state.selected_ticket = None

                go("Support tickets")
                flash("Ticket deleted.", "🗑️")
                st.rerun()

            except APIError as exc:
                show_error(exc)

# =====================================================================
# AI ASSISTANT
# =====================================================================

def suggestions_tab(ticket_id):
    with card("ai-suggestions"):
        section_title(
            "AI incident report",
            "Review the symptoms, diagnostic steps and supporting evidence.",
        )

        # GENERATE SUGGESTIONS
        if st.button(
            "✦ Generate report",
            type="primary",
            use_container_width=True,
            key=f"generate_suggestions_{ticket_id}",
        ):
            placeholder = st.empty()
            latest_snapshot = [""]

            st.session_state.ai_generation_errors.pop(ticket_id, None)

            def on_snapshot(snapshot):
                latest_snapshot[0] = snapshot
                placeholder.text("Draft · Awaiting validation\n\n" + snapshot)

            try:
                result = api.stream_ticket_suggestions(
                    st.session_state.token,
                    ticket_id,
                    on_snapshot=on_snapshot,
                )

                if not isinstance(result, dict):
                    result = {}

                placeholder.empty()

                if isinstance(result.get("suggestions"), dict):
                    st.session_state.ai_suggestions[ticket_id] = result

                elif latest_snapshot[0]:
                    st.session_state.ai_suggestions[ticket_id] = (
                        latest_snapshot[0]
                    )
                else:
                    st.warning(
                        "The AI response was empty. Please try again."
                    )

            except APIError as exc:
                placeholder.empty()

                st.session_state.ai_generation_errors[ticket_id] = str(exc)

                if getattr(exc, "status_code", None) == 401:
                    show_error(exc)

        # GENERATION ERROR
        generation_error = st.session_state.ai_generation_errors.get(
            ticket_id
        )

        if generation_error:
            st.error(
                f"Suggestion generation failed: {generation_error}"
            )

            st.caption(
                "Your previous suggestions, if any, are preserved."
            )

        # GENERATED SUGGESTION
        saved = st.session_state.ai_suggestions.get(ticket_id)

        st.markdown("---")

        if saved:
            if isinstance(saved, dict):
                report = saved
                suggestions = report.get("suggestions", {})
                confidence = report.get("confidence", {})

                if not isinstance(suggestions, dict):
                    suggestions = {}

                if not isinstance(confidence, dict):
                    confidence = {}

                validation = report.get("validation") or {}
                if validation.get("status") != "COMPLETED":
                    st.warning(validation.get("message") or "Review each item manually.")
                st.markdown("### Incident summary")
                st.write(suggestions.get("incident_summary") or "No summary available.")
                if confidence.get("evaluation_status") == "PARTIAL":
                    st.warning(
                        f"Historical review incomplete. Checked {confidence.get('evaluated_count', 0)} "
                        f"of {confidence.get('total_count', 0)} prior resolutions."
                    )

                score = confidence.get("score")
                if score is not None:
                    level = str(confidence.get("level", "Unknown")).title()
                    with st.expander(f"Evidence strength · {score}/100 · {level}"):
                        st.caption(confidence.get("reason") or "Review the evidence before acting.")
                        for key, value in (confidence.get("score_breakdown") or {}).items():
                            st.write(f"{key.replace('_', ' ').capitalize()} · {value}")

                for source in (report.get("knowledge") or {}).get("sources", []):
                    st.caption(f"{source['ref']} · {source['title']} · Section {source['section']}")
                st.markdown("### Troubleshooting steps")
                steps = suggestions.get("initial_steps") or []
                if not steps:
                    st.info("No checks were provided.")
                opened = False
                for index, item in enumerate(steps, 1):
                    step = item.get("suggestion") or {}
                    status = item.get("status") or "UNVERIFIED"
                    expand = not opened and status != "UNSUPPORTED"
                    opened = opened or expand
                    number = item.get("step_number", index)
                    title = step.get("action") or "Action unavailable"
                    with st.expander(f"{number}. {title} · {status.title()}", expanded=expand):
                        st.caption(f"{step.get('priority', 'Medium').title()} priority")
                        if status == "UNSUPPORTED":
                            st.error("Do not rely on this suggestion.")
                        if item.get("reason"):
                            st.caption(item["reason"])
                        st.markdown("**Expected result**")
                        st.write(step.get("expected_result") or "No result specified.")
                        yes, no = st.columns(2)
                        with yes:
                            st.markdown("**If you see this**")
                            st.write(step.get("if_result_positive") or "Record the result.")
                        with no:
                            st.markdown("**If you don’t**")
                            st.write(step.get("if_result_negative") or "Record what happened instead.")

                if suggestions.get("escalation_criteria"):
                    st.markdown("### When to escalate")
                    st.write(suggestions["escalation_criteria"])

                for key, heading, field in (
                    ("likely_causes", "Possible causes", "cause"),
                    ("further_investigation", "Further investigation", "area"),
                ):
                    items = suggestions.get(key) or []
                    if not items:
                        continue
                    st.markdown(f"### {heading}")
                    for item in items:
                        detail = item.get("suggestion") or {}
                        status = item.get("status") or "UNVERIFIED"
                        with st.expander(f"{detail.get(field, heading)} · {status.title()}"):
                            if field == "cause":
                                st.write(detail.get("evidence") or "No supporting evidence supplied.")
                                source = str(detail.get("evidence_source", "Unknown"))
                                st.caption(f"Source · {source.replace('_', ' ').capitalize()}")
                            else:
                                st.write(detail.get("action") or "Action unavailable.")
                                st.write(detail.get("purpose") or "")
                            if item.get("reason"):
                                st.caption(item["reason"])

                st.markdown("### Previous resolutions")
                st.write(suggestions.get("historical_resolution_summary") or "No prior resolution supplied.")

                # DOWNLOAD REPORT
                import json

                download_data = json.dumps(
                    report,
                    indent=2,
                    ensure_ascii=False,
                )

                st.download_button(
                    "↓ Download incident report (JSON)",
                    data=download_data,
                    file_name=f"ticket_{ticket_id}_incident_report.json",
                    mime="application/json",
                    use_container_width=True,
                    key=f"download_suggestion_{ticket_id}",
                )

            else:
                # BACKWARD COMPATIBILITY
                with card("generated-suggestion"):
                    st.text(saved)

                st.download_button(
                    "↓ Download suggestion",
                    data=saved,
                    file_name=f"ticket_{ticket_id}_suggestion.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key=f"download_suggestion_{ticket_id}",
                )

        else:
            info_banner(
                "Your generated response will appear here. "
                "Select the button above to start."
            )


def chat_tab(ticket_id):
    with card("ai-chat"):
        section_title(
            "Chat about this ticket",
            "Ask questions, explore possible causes or refine a support response.",
        )

        token = st.session_state.token
        messages = st.session_state.chat_messages.setdefault(
            ticket_id,
            [],
        )

        if st.button(
            "＋ New chat",
            key=f"new_chat_{ticket_id}",
        ):
            st.session_state.conversation_ids.pop(ticket_id, None)
            messages.clear()
            st.session_state.chat_loaded[ticket_id] = True
            st.rerun()

        if ticket_id not in st.session_state.chat_loaded:
            try:
                convs = api.list_ticket_conversations(
                    token,
                    ticket_id,
                )

                if isinstance(convs, list) and convs and not messages:
                    latest = max(
                        convs,
                        key=lambda item: int(item.get("id") or 0),
                    )

                    history = api.get_conversation(
                        token,
                        latest["id"],
                    ) or {}

                    st.session_state.conversation_ids[ticket_id] = (
                        latest["id"]
                    )

                    history_messages = history.get("messages", [])

                    if isinstance(history_messages, list):
                        messages.extend(
                            {
                                "role": item.get("role", "assistant"),
                                "content": extract_text(
                                    item.get("content", "")
                                ),
                            }
                            for item in history_messages
                            if isinstance(item, dict)
                        )

                st.session_state.chat_loaded[ticket_id] = True

            except APIError as exc:
                show_error(exc)

        # Display existing conversation.
        for message in messages:
            chat_bubble(
                message["role"],
                message["content"],
            )

        # Chat input.
        with st.form(
            f"chat_form_{ticket_id}",
            clear_on_submit=True,
        ):
            text = st.text_area(
                "Your message",
                height=85,
                label_visibility="collapsed",
                placeholder="Ask OmniCopy something about this ticket...",
            )

            send = st.form_submit_button(
                "Send message",
                type="primary",
                use_container_width=True,
            )

        if not send:
            return

        text = text.strip()

        if not text:
            st.warning("Type a message first.")
            return

        # Save the user's message.
        messages.append({
            "role": "user",
            "content": text,
        })

        chat_bubble("user", text)

        placeholder = st.empty()
        collected = []
        last_rendered_length = 0

        # Render only when enough new content has arrived.
        def render_streamed_answer(force=False):
            nonlocal last_rendered_length

            current_text = "".join(collected)

            new_content = current_text[last_rendered_length:]

            should_render = (
                force
                or len(new_content) >= 40
                or "\n" in new_content
            )

            if should_render and current_text:
                chat_bubble(
                    "assistant",
                    current_text,
                    placeholder,
                )

                last_rendered_length = len(current_text)

        def on_chat_delta(delta):
            collected.append(delta)
            render_streamed_answer()

        try:
            result = api.chat_with_ticket(
                token,
                ticket_id,
                text,
                conversation_id=st.session_state.conversation_ids.get(
                    ticket_id
                ),
                on_delta=on_chat_delta,
            )

        except APIError as exc:
            placeholder.empty()
            show_error(exc)
            return

        # Update the conversation ID.
        if isinstance(result, dict) and result.get("conversation_id"):
            st.session_state.conversation_ids[ticket_id] = (
                result["conversation_id"]
            )

        elif ticket_id not in st.session_state.conversation_ids:
            try:
                convs = api.list_ticket_conversations(
                    token,
                    ticket_id,
                )

                if convs:
                    st.session_state.conversation_ids[ticket_id] = max(
                        c.get("id", 0) for c in convs
                    )

            except APIError:
                pass

        # Get the final answer.
        answer = (
            "".join(collected)
            or extract_text(result)
            or "I couldn't generate a response. Please try again."
        )

        # Always render the remaining text.
        collected = [answer]
        render_streamed_answer(force=True)

        # Save the completed assistant response.
        messages.append({
            "role": "assistant",
            "content": answer,
        })

        st.rerun()

def feedback_tab(ticket_id):
    with card("ai-feedback"):
        section_title(
            "Suggestion feedback",
            "Tell us whether an AI-generated suggestion helped resolve the issue.",
        )

        suggestion = st.session_state.ai_suggestions.get(
            ticket_id,
            "",
        )

        if not suggestion:
            st.info(
                "Generate an AI suggestion before submitting feedback."
            )
            return

        info_banner(
            "Feedback helps measure suggestion quality "
            "and improve support workflows."
        )

        with st.form(f"feedback_form_{ticket_id}"):
            st.text_area(
                "Suggestion being evaluated",
                value=suggestion,
                height=150,
                disabled=True,
            )

            worked = st.radio(
                "Did this suggestion help?",
                ["Yes, it helped", "No, it did not help"],
                horizontal=True,
            )

            comments = st.text_area(
                "Additional comments (optional)",
                placeholder="What worked well? What could be improved?",
            )

            submit = st.form_submit_button(
                "Submit feedback",
                type="primary",
                use_container_width=True,
            )

        if submit:
            try:
                api.submit_feedback(
                    st.session_state.token,
                    ticket_id,
                    suggestion,
                    worked=(worked == "Yes, it helped"),
                    comments=comments.strip() or None,
                )

                # Feedback changes the analytics numbers.
                invalidate_data()

                st.success(
                    "Thank you. Your feedback has been submitted."
                )

            except APIError as exc:
                show_error(exc)



def ai_assistant_page():
    page_header(
        "AI WORKSPACE",
        "AI assistant",
        "Generate response suggestions, chat about a ticket and collect feedback.",
    )

    # LOAD TICKETS
    tickets = [
        t for t in load_tickets()
        if isinstance(t, dict)
    ]

    if not tickets:
        empty_state(
            "No tickets available",
            "Create a support ticket before using the AI assistant.",
        )
        return

    # TICKET SELECTION
    options = {
        f"#{t.get('id')} · {safe_text(t.get('title'), 'Untitled ticket')}": t.get("id")
        for t in tickets
    }

    labels = list(options)
    option_ids = list(options.values())

    default = 0
    selected = st.session_state.selected_ticket

    if selected in option_ids:
        default = option_ids.index(selected)

    with card("ai-ticket-selector"):
        section_title(
            "Select a support ticket",
            "Choose which ticket you want the AI assistant to work with.",
        )

        label = st.selectbox(
            "Support ticket",
            labels,
            index=default,
            key="ai_ticket_selector",
        )

        ticket_id = options[label]

        st.caption(
            "Your AI suggestions, conversation and feedback will relate to this ticket."
        )

    st.write("")

    # AI WORKSPACE TABS
    tab_suggest, tab_chat, tab_feedback = st.tabs([
        "✦ AI suggestions",
        "◉ Ticket chat",
        "♡ Feedback",
    ])

    with tab_suggest:
        suggestions_tab(ticket_id)

    with tab_chat:
        chat_tab(ticket_id)

    with tab_feedback:
        feedback_tab(ticket_id)

# =====================================================================
# ANALYTICS
# =====================================================================

def safe_fetch(fn, default, label, errors):
    try:
        return fn() or default

    except APIError as exc:
        # An expired session should log the user out, not show a warning.
        if getattr(exc, "status_code", None) == 401:
            show_error(exc)

        errors.append(f"{label}: {exc}")
        return default

    except Exception as exc:
        errors.append(f"{label}: {exc}")
        return default



def analytics_page():
    page_header(
        "INSIGHTS",
        "Analytics",
        "Understand ticket volume, feedback quality and AI suggestion performance.",
    )

    # REFRESH
    if st.button(
        "↻ Refresh analytics",
        key="refresh_analytics",
        use_container_width=False,
    ):
        invalidate_data()
        st.rerun()

    errors = []

    token = st.session_state.token
    version = st.session_state.data_version

    # FETCH ANALYTICS
    dashboard = safe_fetch(
        lambda: fetch_dashboard_analytics(token, version),
        {},
        "Dashboard analytics",
        errors,
    )

    feedback = safe_fetch(
        lambda: fetch_feedback_analytics(token, version),
        {},
        "Feedback analytics",
        errors,
    )

    performance = safe_fetch(
        lambda: fetch_suggestion_performance(token, version),
        [],
        "Suggestion performance",
        errors,
    )

    for error in errors:
        st.warning(error)

    # SUPPORT METRICS
    tickets = [
        t for t in load_tickets()
        if isinstance(t, dict)
    ]

    total = len(tickets)
    open_n = count_status(tickets, *OPEN_STATUSES)
    resolved_n = count_status(tickets, *DONE_STATUSES)

    if isinstance(dashboard, dict):
        total = int(to_number(
            dashboard.get("total_tickets", dashboard.get("total", total)),
            total,
        ))

        open_n = int(to_number(
            dashboard.get("open_tickets", dashboard.get("open", open_n)),
            open_n,
        ))

        resolved_n = int(to_number(
            dashboard.get(
                "resolved_tickets",
                dashboard.get("resolved", resolved_n),
            ),
            resolved_n,
        ))

    if not isinstance(feedback, dict):
        feedback = {}

    fb_total = int(to_number(feedback.get("total_feedback")))
    fb_ok = int(to_number(feedback.get("successful_feedback")))
    fb_bad = int(to_number(feedback.get("failed_feedback")))
    fb_rate = to_number(feedback.get("success_rate"))

    # SUPPORT OVERVIEW
    st.markdown("### Support overview")
    st.caption("A snapshot of your workspace performance.")

    cols = st.columns(4)

    with cols[0]:
        metric_card(
            "Total tickets",
            total,
            "Tickets in the workspace",
        )

    with cols[1]:
        metric_card(
            "Open tickets",
            open_n,
            "Still requiring attention",
        )

    with cols[2]:
        metric_card(
            "Resolved tickets",
            resolved_n,
            "Marked as resolved or closed",
        )

    with cols[3]:
        rate = (
            f"{resolved_n / total * 100:.1f}%"
            if total else "0%"
        )

        metric_card(
            "Resolution rate",
            rate,
            "Based on current ticket totals",
        )

    st.write("")

    # TICKET DISTRIBUTION
    st.markdown("### Ticket distribution")
    st.caption("Understand the status of your support requests.")

    left, right = st.columns(2)

    with left, card("analytics-status"):
        section_title(
            "Ticket status",
            "Current number of tickets by status.",
        )

        counts = {}

        for ticket in tickets:
            key = normalize_status(
                ticket.get("status")
            ).title()

            counts[key] = counts.get(key, 0) + 1

        if counts:
            status_df = pd.DataFrame({
                "Tickets": counts,
            })

            st.bar_chart(
                status_df,
                height=250,
            )

            st.caption(
                f"Distribution based on {len(tickets)} tickets."
            )

        else:
            empty_state(
                "No ticket data",
                "Ticket status analytics will appear once tickets exist.",
            )

    with right, card("analytics-feedback"):
        section_title(
            "AI feedback quality",
            "How often suggestions were marked helpful.",
        )

        f1, f2 = st.columns(2)

        with f1:
            metric_card(
                "Success rate",
                f"{fb_rate:.1f}%",
                "Helpful suggestion feedback",
            )

        with f2:
            metric_card(
                "Total feedback",
                fb_total,
                "Responses received",
            )

        if fb_total:
            feedback_df = pd.DataFrame({
                "Responses": {
                    "Helpful": fb_ok,
                    "Not helpful": fb_bad,
                }
            })

            st.bar_chart(
                feedback_df,
                height=180,
            )

        else:
            info_banner(
                "No feedback has been submitted yet."
            )

    # SUGGESTION PERFORMANCE
    st.markdown("### Suggestion performance")
    st.caption(
        "Compare how users rated your AI-generated suggestions."
    )

    if isinstance(performance, dict):
        items = performance.get(
            "suggestions",
            performance.get("results", []),
        )
    else:
        items = (
            performance
            if isinstance(performance, list)
            else []
        )

    if not isinstance(items, list):
        items = []

    rows = [
        {
            "Suggestion": safe_text(
                item.get("suggestion"),
                "Unnamed suggestion",
            ),
            "Total feedback": int(
                to_number(item.get("total_feedback"))
            ),
            "Helpful": int(
                to_number(item.get("successful"))
            ),
            "Not helpful": int(
                to_number(item.get("failed"))
            ),
            "Success rate (%)": round(
                to_number(item.get("success_rate")),
                1,
            ),
        }
        for item in items
        if isinstance(item, dict)
    ]

    if rows:
        df = pd.DataFrame(rows)

        with card("suggestion-performance"):
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Suggestion": st.column_config.TextColumn(
                        "Suggestion",
                        width="large",
                    ),
                    "Total feedback": st.column_config.NumberColumn(
                        "Total feedback",
                        format="%d",
                    ),
                    "Helpful": st.column_config.NumberColumn(
                        "Helpful",
                        format="%d",
                    ),
                    "Not helpful": st.column_config.NumberColumn(
                        "Not helpful",
                        format="%d",
                    ),
                    "Success rate (%)": st.column_config.NumberColumn(
                        "Success rate (%)",
                        format="%.1f%%",
                    ),
                },
            )

        st.markdown("#### Success rate by suggestion")

        chart_df = df.assign(
            Suggestion=df["Suggestion"].str.slice(0, 28)
        )

        st.bar_chart(
            chart_df.set_index("Suggestion")[
                ["Success rate (%)"]
            ],
            height=280,
        )

    else:
        empty_state(
            "No suggestion performance yet",
            "Generate AI suggestions and collect feedback to build this report.",
        )

    # FOOTNOTE
    st.markdown(
        '<div class="muted" style="margin-top:18px;">'
        "Analytics come from your FastAPI backend. "
        "Ticket counts fall back to the ticket list when aggregates aren't supplied."
        "</div>",
        unsafe_allow_html=True,
    )

PAGES = {
    "Dashboard": dashboard_page,
    "Support tickets": tickets_page,
    "Ticket details": ticket_details_page,
    "AI assistant": ai_assistant_page,
    "Analytics": analytics_page,
}

def main():
    if st.session_state.pending_logout:
        # No global cache clear: other users' cached data must stay intact.
        # Cache entries are keyed by token, and the token is dropped below.
        flash_msg = st.session_state.get("flash")

        st.session_state.clear()
        init_state()

        st.session_state.flash = flash_msg

    if st.session_state.pending_nav:
        st.session_state.nav = st.session_state.pending_nav
        st.session_state.pending_nav = None

    show_flash()

    if not st.session_state.token:
        auth_screen()
        return

    render_sidebar()

    PAGES.get(
        st.session_state.page,
        dashboard_page,
    )()


if __name__ == "__main__":
    main()
