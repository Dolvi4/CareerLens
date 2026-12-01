"""Dashboard page for CareerLens."""

import streamlit as st

from utils.constants import CAREER_TIPS
from utils.helpers import (
    navigate_to,
    render_clean_html,
    render_disclaimer,
    render_empty_state,
    render_info_card,
    render_metric_card,
    sync_history_from_db,
)


def render() -> None:
    """Render the main CareerLens Dashboard."""
    # Hero Welcome Section
    render_clean_html(
        """
        <div class="cl-hero">
            <div class="cl-hero-badge">AI Career Assistant • NLP &amp; ML Powered</div>
            <h1>Welcome to CareerLens</h1>
            <p>
                Evaluate how well your resume aligns with a target job description using
                transparent NLP skill extraction, TF-IDF cosine similarity, and personalized
                Google Gemini career guidance.
            </p>
        </div>
        """
    )

    # Quick Action Strip
    action_col1, action_col2, action_col3 = st.columns(3, gap="medium")
    with action_col1:
        if st.button("📄 Start Resume Analysis", type="primary", width="stretch"):
            navigate_to("resume_analyzer")
    with action_col2:
        if st.button("🎯 Go to Job Matcher", type="secondary", width="stretch"):
            navigate_to("job_matcher")
    with action_col3:
        if st.button("🗂️ View Analysis History", type="secondary", width="stretch"):
            navigate_to("history")

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # Real KPI Metrics (Derived strictly from active session + SQLite database; no fake stats)
    history_records = sync_history_from_db()
    match_result = st.session_state.get("match_result")
    resume_data = st.session_state.get("resume_data")

    total_analyses = str(len(history_records))
    if match_result and "overall_score" in match_result:
        latest_score = f"{match_result['overall_score']:.1f}%"
        latest_score_sub = "Current session match score"
    elif history_records:
        latest_score = f"{history_records[0]['overall_score']:.1f}%"
        latest_score_sub = f"From saved run {history_records[0]['analysis_id']}"
    else:
        latest_score = "—"
        latest_score_sub = "Run a match to compute"

    recent_role = (
        match_result.get("job_title", "Not analyzed")
        if match_result
        else (history_records[0].get("job_title", "Not analyzed") if history_records else "None yet")
    )
    skills_count = str(len(resume_data.get("all_skills", []))) if resume_data else "0"

    m1, m2, m3, m4 = st.columns(4, gap="medium")
    with m1:
        render_metric_card(
            "Total Analyses",
            total_analyses,
            "Saved compatibility runs" if history_records else "No saved analyses yet",
        )
    with m2:
        render_metric_card(
            "Latest Match Score",
            latest_score,
            latest_score_sub,
        )
    with m3:
        render_metric_card(
            "Recent Job Role",
            recent_role,
            "Latest target position" if match_result or history_records else "Awaiting job description",
        )
    with m4:
        render_metric_card(
            "Skills Identified",
            skills_count,
            "Detected from current resume" if resume_data else "Upload a PDF resume first",
        )

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # End-to-End Analysis Workflow (2x2 clean grid)
    st.subheader("End-to-End Analysis Workflow")
    wf_steps = [
        (
            "1",
            "Upload PDF Resume",
            "Extract text in-memory with PyMuPDF and identify skills, education, projects, and experience.",
        ),
        (
            "2",
            "Paste Job Description",
            "Parse job title, required skills, preferred qualifications, and domain keywords.",
        ),
        (
            "3",
            "Compute Match & Gaps",
            "Score compatibility using 70% Skill Match + 30% TF-IDF Cosine Similarity and visualize skill gaps.",
        ),
        (
            "4",
            "AI Roadmap & Prep",
            "Generate tailored resume improvements, a 4-week learning plan, and interview questions via Gemini.",
        ),
    ]

    for row_start in range(0, len(wf_steps), 2):
        col_a, col_b = st.columns(2, gap="medium")
        for col, (num, title, desc) in zip((col_a, col_b), wf_steps[row_start : row_start + 2]):
            with col:
                render_clean_html(
                    f"""
                    <div class="cl-step-card">
                        <div class="cl-step-num">{num}</div>
                        <div class="cl-card-title">{title}</div>
                        <p class="cl-card-muted">{desc}</p>
                    </div>
                    """
                )

    st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)

    # Helpful Career Tips (Responsive 2-column grid using native Streamlit containers)
    st.subheader("Helpful Career Tips")
    for row_start in range(0, len(CAREER_TIPS), 2):
        tip_cols = st.columns(2, gap="medium")
        for col, tip in zip(tip_cols, CAREER_TIPS[row_start : row_start + 2]):
            with col:
                with st.container(border=True):
                    st.markdown(f"**💡 {tip['title']}**")
                    st.markdown(tip["body"])

    st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)

    # Recent Activity
    st.subheader("Recent Activity")
    if not history_records:
        render_empty_state(
            icon="📊",
            title="No Recent Analyses Recorded",
            description=(
                "Your compatibility checks and saved history will appear here once you "
                "analyze a resume, run a job match, and save it to SQLite history."
            ),
            badge_text="Save a Match to Record Activity",
        )
    else:
        for item in history_records[:5]:
            render_info_card(
                title=f"{item.get('job_title', 'Untitled Role')} ({item.get('analysis_id', '')})",
                body=(
                    f"Analyzed on {item.get('created_at', 'N/A')} • "
                    f"Overall Score: {item.get('overall_score', 0):.1f}% • "
                    f"Matched Required: {len(item.get('matched_required_skills', []))}"
                ),
                badge="Saved",
                badge_variant="success",
            )

    render_disclaimer(
        "<strong>Transparency Note:</strong> CareerLens provides an estimated educational compatibility "
        "score and AI-assisted preparation tips. It is <strong>not</strong> an official Applicant Tracking "
        "System (ATS) score and does not predict or guarantee job selection."
    )
