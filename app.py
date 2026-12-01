"""Main entry point for CareerLens – AI Resume & Job Matching Assistant."""

import sys
from pathlib import Path

# Ensure project root is always first on sys.path (local and Streamlit Cloud)
_PROJECT_ROOT = str(Path(__file__).resolve().parent)
if _PROJECT_ROOT in sys.path:
    sys.path.remove(_PROJECT_ROOT)
sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st

from modules.ai_service import load_project_env
from modules.database import init_db
from pages import (
    about,
    dashboard,
    history,
    interview_prep,
    job_matcher,
    recommendations,
    resume_analyzer,
    skill_gap,
)
from utils.constants import APP_SUBTITLE, APP_TITLE, APP_VERSION, NAV_PAGES
from utils.helpers import init_session_state, load_css, render_clean_html, sync_history_from_db

# Must be the first Streamlit command
st.set_page_config(
    page_title=f"{APP_TITLE} – {APP_SUBTITLE}",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Map page keys to their modular render functions
PAGE_ROUTES = {
    "dashboard": dashboard.render,
    "resume_analyzer": resume_analyzer.render,
    "job_matcher": job_matcher.render,
    "skill_gap": skill_gap.render,
    "recommendations": recommendations.render,
    "interview_prep": interview_prep.render,
    "history": history.render,
    "about": about.render,
}


def render_sidebar() -> str:
    """Render the custom SaaS sidebar navigation and session status panel."""
    with st.sidebar:
        render_clean_html(
            f"""
            <div class="cl-sidebar-brand">
                <div class="cl-sidebar-brand-title">🔍 {APP_TITLE}</div>
                <div class="cl-sidebar-brand-sub">{APP_SUBTITLE}</div>
            </div>
            """
        )

        render_clean_html('<div class="cl-nav-label">Navigation</div>')

        active_page = st.session_state.get("current_page", "dashboard")
        for page_key, label, icon, _ in NAV_PAGES:
            is_active = active_page == page_key
            if st.button(
                f"{icon}  {label}",
                key=f"nav_{page_key}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["current_page"] = page_key
                st.rerun()

        # Live workspace status summary
        resume_badge = (
            '<span class="cl-badge cl-badge-success">Selected</span>'
            if st.session_state.get("resume_uploaded")
            else '<span class="cl-badge cl-badge-neutral">None</span>'
        )
        jd_badge = (
            '<span class="cl-badge cl-badge-success">Ready</span>'
            if st.session_state.get("job_description", "").strip()
            else '<span class="cl-badge cl-badge-neutral">Empty</span>'
        )
        match_badge = (
            '<span class="cl-badge cl-badge-indigo">Computed</span>'
            if st.session_state.get("match_result") is not None
            else '<span class="cl-badge cl-badge-neutral">Pending</span>'
        )

        render_clean_html(
            f"""
            <div class="cl-sidebar-status">
                <div class="cl-nav-label" style="margin-top:0;">Session Status</div>
                <div class="cl-status-row"><span>Resume PDF</span>{resume_badge}</div>
                <div class="cl-status-row"><span>Job Description</span>{jd_badge}</div>
                <div class="cl-status-row"><span>Match Engine</span>{match_badge}</div>
            </div>
            """
        )

        st.caption(f"CareerLens v{APP_VERSION} • Privacy-First")

    return st.session_state.get("current_page", "dashboard")


def main() -> None:
    """Load environment config, initialize state/DB, apply styling, and render active page."""
    load_project_env()
    init_session_state()
    if not st.session_state.get("db_initialized"):
        db_res = init_db()
        if db_res["success"]:
            sync_history_from_db()
        else:
            st.session_state["db_error"] = db_res.get("error_message")
    load_css()
    current_page = render_sidebar()
    render_fn = PAGE_ROUTES.get(current_page, dashboard.render)
    render_fn()


if __name__ == "__main__":
    main()
