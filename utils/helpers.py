"""Shared UI helper functions and session state management for CareerLens."""

from html import escape
from pathlib import Path
from typing import Any, Dict, Optional
import plotly.graph_objects as go
import streamlit as st

from utils.constants import DEFAULT_SESSION_STATE


def load_css(css_path: str = "assets/styles.css") -> None:
    """Load custom CSS from the assets directory into the Streamlit app."""
    path = Path(css_path)
    if not path.is_absolute() and not path.exists():
        path = Path(__file__).resolve().parent.parent / css_path
    if path.exists():
        st.html(path)


def render_clean_html(markup: str) -> None:
    """Render HTML directly via st.html without Markdown/CommonMark parsing.

    Using st.html avoids CommonMark rules that can break indented or blank-line
    HTML blocks into visible raw tags.
    """
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    if compact:
        st.html(compact)


def init_session_state() -> None:
    """Initialize required keys in Streamlit session_state if missing."""
    for key, default_val in DEFAULT_SESSION_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = default_val


def navigate_to(page_key: str) -> None:
    """Switch the active page key and trigger a rerun."""
    st.session_state["current_page"] = page_key
    st.rerun()


def clear_ai_session_outputs() -> None:
    """Reset cached Gemini AI outputs when resume, JD, or match context changes."""
    for key in (
        "ai_resume_feedback",
        "ai_skill_gap_advice",
        "ai_career_recommendations",
        "ai_roadmap",
        "interview_questions",
    ):
        st.session_state[key] = None


def sync_history_from_db() -> list[dict]:
    """Load saved analyses from SQLite into session_state safely."""
    from modules.database import get_all_analyses

    res = get_all_analyses()
    if res["success"]:
        st.session_state["db_initialized"] = True
        st.session_state["db_error"] = None
        st.session_state["history_records"] = res["records"]
        return res["records"]

    st.session_state["db_error"] = res.get("error_message")
    return st.session_state.get("history_records", [])


def render_save_analysis_bar(key_prefix: str = "jm") -> None:
    """Reusable UI bar to save the active match and optional AI outputs to SQLite."""
    from modules.database import save_analysis

    match_result = st.session_state.get("match_result")
    if not match_result:
        return

    s_col1, s_col2 = st.columns([1.2, 1.8])
    with s_col1:
        save_clicked = st.button(
            "💾 Save Analysis to History",
            key=f"{key_prefix}_save_history_btn",
            type="secondary",
            width="stretch",
        )
    with s_col2:
        last_id = st.session_state.get("last_saved_analysis_id")
        if last_id:
            st.caption(f"Last saved record: `{last_id}` (excludes raw resume text & personal PII).")
        else:
            st.caption("Saves scores, skills, and generated AI outputs to local SQLite (no raw resume or PII).")

    if save_clicked:
        res = save_analysis(
            match_result=match_result,
            skill_gap_advice=st.session_state.get("ai_skill_gap_advice"),
            career_recommendations=st.session_state.get("ai_career_recommendations"),
            learning_roadmap=st.session_state.get("ai_roadmap"),
            interview_questions=st.session_state.get("interview_questions"),
        )
        if res["success"]:
            st.session_state["last_saved_analysis_id"] = res["analysis_id"]
            sync_history_from_db()
            st.success(f"Analysis saved to history as **{res['analysis_id']}**.")
        else:
            st.error(res["error_message"])


def render_page_header(title: str, subtitle: str, badge_text: Optional[str] = None) -> None:
    """Render a consistent header block at the top of each page."""
    badge_html = (
        f'<div class="cl-badge cl-badge-indigo" style="margin-bottom:0.55rem;">{escape(badge_text)}</div>'
        if badge_text
        else ""
    )
    render_clean_html(
        f"""
        <div class="cl-page-header">
            {badge_html}
            <h1>{escape(title)}</h1>
            <p>{escape(subtitle)}</p>
        </div>
        """
    )


def render_metric_card(label: str, value: str, subtext: str = "") -> None:
    """Render a clean KPI metric card without fabricating data."""
    sub_html = f'<div class="cl-metric-sub">{escape(subtext)}</div>' if subtext else ""
    render_clean_html(
        f"""
        <div class="cl-metric-card">
            <div class="cl-metric-label">{escape(label)}</div>
            <div class="cl-metric-value">{escape(value)}</div>
            {sub_html}
        </div>
        """
    )


def render_info_card(
    title: str,
    body: str,
    badge: Optional[str] = None,
    badge_variant: str = "neutral",
    allow_html_body: bool = False,
) -> None:
    """Render a reusable SaaS-style informational card."""
    badge_html = (
        f'<span class="cl-badge cl-badge-{badge_variant}">{escape(badge)}</span>'
        if badge
        else ""
    )
    safe_body = body if allow_html_body else escape(body)
    render_clean_html(
        f"""
        <div class="cl-card">
            <div class="cl-card-header">
                <div class="cl-card-title">{escape(title)}</div>
                {badge_html}
            </div>
            <p class="cl-card-muted">{safe_body}</p>
        </div>
        """
    )


def render_empty_state(
    icon: str,
    title: str,
    description: str,
    badge_text: Optional[str] = None,
) -> None:
    """Render a clear, honest empty state for unpopulated or upcoming features."""
    badge_html = (
        f'<div style="margin-top:0.65rem;"><span class="cl-badge cl-badge-info">{escape(badge_text)}</span></div>'
        if badge_text
        else ""
    )
    render_clean_html(
        f"""
        <div class="cl-empty-state">
            <div class="cl-empty-icon">{escape(icon)}</div>
            <div class="cl-empty-title">{escape(title)}</div>
            <div class="cl-empty-desc">{escape(description)}</div>
            {badge_html}
        </div>
        """
    )


def render_disclaimer(text: str) -> None:
    """Render a styled notice / disclaimer banner."""
    render_clean_html(f'<div class="cl-disclaimer">{text}</div>')


def render_skill_badges(
    title: str,
    skills: list[str],
    soft_style: bool = False,
    badge_variant: str = "neutral",
    empty_message: str = "None detected.",
) -> None:
    """Render a card displaying a group of skills as clean wrapped pills."""
    pill_class = "cl-skill-pill cl-skill-pill-soft" if soft_style else "cl-skill-pill"
    if skills:
        body_html = (
            '<div class="cl-skills-wrap">'
            + "".join(f'<span class="{pill_class}">{escape(skill)}</span>' for skill in skills)
            + "</div>"
        )
    else:
        body_html = f'<p class="cl-card-muted">{escape(empty_message)}</p>'

    render_clean_html(
        f"""
        <div class="cl-card">
            <div class="cl-card-header">
                <div class="cl-card-title">{escape(title)}</div>
                <span class="cl-badge cl-badge-{badge_variant}">{len(skills)}</span>
            </div>
            {body_html}
        </div>
        """
    )


def build_score_breakdown_chart(match_result: Dict[str, Any]) -> go.Figure:
    """Create a horizontal Plotly bar chart summarizing compatibility components."""
    labels = ["Overall Match", "Text Similarity (TF-IDF)"]
    values = [match_result["overall_score"], match_result["text_similarity_score"]]
    colors = ["#4F46E5", "#0284C7"]

    if match_result.get("required_skill_score") is not None:
        labels.insert(1, "Required Skill Match")
        values.insert(1, match_result["required_skill_score"])
        colors.insert(1, "#059669")

    if match_result.get("preferred_skill_score") is not None:
        labels.append("Preferred Skill Match")
        values.append(match_result["preferred_skill_score"])
        colors.append("#7C3AED")

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors, line=dict(width=0)),
            text=[f"{v:.1f}%" for v in values],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.update_layout(
        title="Compatibility Score Breakdown",
        xaxis=dict(range=[0, 112], title="Score (%)", gridcolor="#E2E8F0"),
        yaxis=dict(autorange="reversed"),
        margin=dict(l=10, r=35, t=42, b=32),
        height=270,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#1E1B4B", size=12),
    )
    return fig


def build_skill_distribution_donut(match_result: Dict[str, Any]) -> go.Figure:
    """Create a Plotly donut chart comparing matched, missing, and additional skills."""
    matched_req = len(match_result.get("matched_required_skills", []))
    missing_req = len(match_result.get("missing_required_skills", []))
    additional = len(match_result.get("additional_resume_skills", []))

    labels = ["Matched Required", "Missing Required", "Extra Skills"]
    values = [matched_req, missing_req, additional]
    colors = ["#059669", "#D97706", "#4F46E5"]

    if sum(values) == 0:
        labels = ["No Skills Classified"]
        values = [1]
        colors = ["#CBD5E1"]

    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.58,
            marker=dict(colors=colors),
            textinfo="value+percent" if sum(values) > 0 and labels[0] != "No Skills Classified" else "label",
            hovertemplate="%{label}: %{value} skill(s)<extra></extra>",
        )
    )
    fig.update_layout(
        title="Skill Overlap Distribution",
        margin=dict(l=10, r=10, t=42, b=16),
        height=270,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#1E1B4B", size=12),
    )
    return fig


def render_bullet_improver_widget(
    job_data: Optional[Dict[str, Any]],
    key_prefix: str = "rec",
) -> None:
    """Shared Resume Bullet Point Improver UI widget used across pages."""
    from modules.ai_service import improve_resume_bullet

    st.markdown("#### ✍️ Resume Bullet Point Improver")
    with st.container(border=True):
        st.caption(
            "Paste an existing bullet point from your resume to improve action verbs, clarity, and structure. "
            "Original facts are preserved — no numbers or fake impact are ever invented."
        )
        bullet_input = st.text_area(
            "Original resume bullet point",
            key=f"{key_prefix}_bullet_input",
            height=90,
            placeholder="e.g., Worked on a machine learning project in Python to classify customer reviews.",
        )

        b_col1, b_col2 = st.columns([1.2, 1.8])
        with b_col1:
            improve_clicked = st.button(
                "✨ Improve Resume Bullet",
                key=f"{key_prefix}_improve_bullet_btn",
                type="primary",
                width="stretch",
            )
        with b_col2:
            if job_data:
                st.caption(f"Will tailor tone toward: **{job_data['job_title']}**")
            else:
                st.caption("Optional: Analyze a JD on Job Matcher to tailor phrasing to that role.")

        if improve_clicked:
            with st.spinner("Improving bullet point with Gemini..."):
                res = improve_resume_bullet(bullet_input, job_data=job_data)
                if not res["success"]:
                    st.error(res["error_message"])
                else:
                    st.session_state["ai_bullet_result"] = res["data"]

        bullet_res = st.session_state.get("ai_bullet_result")
        if bullet_res:
            col_orig, col_imp = st.columns(2, gap="medium")
            with col_orig:
                with st.container(border=True):
                    st.markdown("**Original Bullet**")
                    st.write(bullet_res.get("original_bullet", ""))
            with col_imp:
                with st.container(border=True):
                    st.markdown("**Improved Bullet**")
                    st.success(bullet_res.get("improved_bullet", ""))

            explanations = bullet_res.get("improvements_explanation", [])
            if explanations:
                st.markdown("**Why It Improved:**")
                for exp in explanations:
                    st.markdown(f"- {exp}")

