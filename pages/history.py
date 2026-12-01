"""Analysis History page UI and SQLite persistence integration for CareerLens (Phase 6)."""

import streamlit as st

from modules.database import clear_all_analyses, delete_analysis, get_analysis_by_id
from utils.helpers import (
    navigate_to,
    render_disclaimer,
    render_empty_state,
    render_metric_card,
    render_page_header,
    render_skill_badges,
    sync_history_from_db,
)


def _render_saved_record_details(record: dict) -> None:
    """Render full details of a selected saved analysis record."""
    st.markdown(f"### 📂 Saved Analysis Details — `{record['analysis_id']}`")
    with st.container(border=True):
        req_str = (
            f"{record['required_skill_score']:.1f}%"
            if record.get("required_skill_score") is not None
            else "N/A"
        )
        pref_str = (
            f"{record['preferred_skill_score']:.1f}%"
            if record.get("preferred_skill_score") is not None
            else "N/A"
        )

        st.markdown(f"**Job Title:** {record['job_title']}  •  **Analyzed At:** {record['created_at']}")

        d1, d2, d3, d4 = st.columns(4, gap="medium")
        with d1:
            render_metric_card("Overall Score", f"{record['overall_score']:.1f}%", record.get("band_label", ""))
        with d2:
            render_metric_card("Required Skill Match", req_str, "Skill overlap")
        with d3:
            render_metric_card("Text Similarity", f"{record['text_similarity_score']:.1f}%", "TF-IDF Cosine")
        with d4:
            render_metric_card("Preferred Match", pref_str, "Nice-to-have skills")

        tabs = st.tabs(
            [
                "Skills & Gaps",
                "AI Career Recommendations",
                "4-Week Learning Roadmap",
                "Interview Questions",
            ]
        )

        with tabs[0]:
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                render_skill_badges(
                    "✅ Matched Required Skills",
                    record.get("matched_required_skills", []),
                    soft_style=True,
                    badge_variant="success",
                    empty_message="No matched required skills recorded.",
                )
            with c2:
                render_skill_badges(
                    "⚠️ Missing Required Skills",
                    record.get("missing_required_skills", []),
                    badge_variant="warning",
                    empty_message="No missing required skills recorded.",
                )

            c3, c4 = st.columns(2, gap="medium")
            with c3:
                render_skill_badges(
                    "🌟 Matched Preferred Skills",
                    record.get("matched_preferred_skills", []),
                    soft_style=True,
                    badge_variant="info",
                    empty_message="None recorded.",
                )
            with c4:
                render_skill_badges(
                    "➕ Additional Resume Skills",
                    record.get("additional_resume_skills", []),
                    badge_variant="indigo",
                    empty_message="None recorded.",
                )

            sg_bundle = record.get("skill_gap_analysis") or {}
            ai_sg = sg_bundle.get("ai_skill_gap_advice") if isinstance(sg_bundle, dict) else None
            if ai_sg and ai_sg.get("recommendations"):
                st.markdown("#### AI Skill Gap Priorities")
                for item in ai_sg["recommendations"]:
                    st.markdown(
                        f"- **#{item.get('learning_order', '')} {item.get('skill_name', '')}** "
                        f"({item.get('priority', 'High')}): {item.get('why_it_matters', '')}"
                    )

        with tabs[1]:
            ca = record.get("career_recommendations")
            if not ca:
                st.caption("No AI career recommendations were saved with this analysis.")
            else:
                for label, key in (
                    ("Relevant Strengths", "relevant_strengths"),
                    ("Skills to Prioritize", "skills_to_prioritize"),
                    ("Portfolio Suggestions", "portfolio_suggestions"),
                    ("Career Preparation Advice", "career_preparation_advice"),
                ):
                    items = ca.get(key, [])
                    if items:
                        st.markdown(f"**{label}:**")
                        for entry in items:
                            st.markdown(f"- {entry}")
                projects = ca.get("project_ideas", [])
                if projects:
                    st.markdown("**Project Ideas:**")
                    for proj in projects:
                        if isinstance(proj, dict):
                            st.markdown(f"- **{proj.get('title', 'Project')}:** {proj.get('description', '')}")

        with tabs[2]:
            rm = record.get("learning_roadmap")
            if not rm or not rm.get("weeks"):
                st.caption("No 4-week learning roadmap was saved with this analysis.")
            else:
                for week in rm["weeks"]:
                    with st.container(border=True):
                        st.markdown(f"**{week.get('week_label', 'Week')}**")
                        if week.get("learning_topics"):
                            st.markdown("Topics: " + ", ".join(week["learning_topics"]))
                        if week.get("expected_outcome"):
                            st.caption(f"Outcome: {week['expected_outcome']}")

        with tabs[3]:
            iq = record.get("interview_questions")
            if not iq:
                st.caption("No interview preparation output was saved with this analysis.")
            else:
                for cat_label, cat_key in (
                    ("Technical Questions", "technical_questions"),
                    ("Project-Based Questions", "project_questions"),
                    ("HR Questions", "hr_questions"),
                    ("Skill Gap Questions", "skill_gap_questions"),
                ):
                    qs = iq.get(cat_key, [])
                    if qs:
                        st.markdown(f"**{cat_label}:**")
                        for q in qs:
                            st.markdown(f"- {q.get('question', '')} *(Difficulty: {q.get('difficulty', 'Medium')})*")


def render() -> None:
    """Render the Analysis History page UI."""
    render_page_header(
        title="🗂️ Analysis History",
        subtitle="Review past compatibility checks, reopen saved results, or delete records from local SQLite storage.",
        badge_text="SQLite Persistence • Metadata Only",
    )

    db_error = st.session_state.get("db_error")
    if db_error:
        st.error(db_error)

    records = sync_history_from_db()

    latest_score_val = f"{records[0]['overall_score']:.1f}%" if records else "—"
    m1, m2, m3 = st.columns(3, gap="medium")
    with m1:
        render_metric_card("Saved Records", str(len(records)), "Stored in local SQLite database")
    with m2:
        render_metric_card(
            "Latest Saved Score",
            latest_score_val,
            records[0]["job_title"] if records else "No saved runs yet",
        )
    with m3:
        render_metric_card("Storage Mode", "Metadata Only", "No raw PDFs or PII stored")

    st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)

    ctrl1, ctrl2, ctrl3 = st.columns([1.0, 1.3, 1.7])
    with ctrl1:
        if st.button("🔄 Refresh History", type="secondary", width="stretch"):
            sync_history_from_db()
            st.rerun()
    with ctrl2:
        confirm_clear = st.checkbox(
            "Confirm clear all",
            key="confirm_clear_history",
            disabled=(len(records) == 0),
        )
    with ctrl3:
        if st.button(
            "🗑️ Clear All History",
            type="secondary",
            width="stretch",
            disabled=(len(records) == 0 or not confirm_clear),
        ):
            res = clear_all_analyses()
            if res["success"]:
                st.session_state["selected_history_id"] = None
                st.session_state["last_saved_analysis_id"] = None
                sync_history_from_db()
                st.success("All saved analysis records have been cleared.")
                st.rerun()
            else:
                st.error(res["error_message"])

    if not records:
        render_empty_state(
            icon="🗂️",
            title="No Saved Analyses Yet",
            description=(
                "Run a compatibility match on Job Matcher and click Save Analysis to History. "
                "CareerLens stores only the analysis ID, job title, timestamp, scores, skill comparisons, "
                "and optional AI outputs — never raw resumes or personal contact information."
            ),
            badge_text="Privacy-Preserving SQLite Storage",
        )
    else:
        st.subheader("Saved Analyses")
        for rec in records:
            aid = rec["analysis_id"]
            req_txt = (
                f"{rec['required_skill_score']:.1f}%"
                if rec.get("required_skill_score") is not None
                else "N/A"
            )
            included_tags = []
            if rec.get("career_recommendations"):
                included_tags.append("Career Advice")
            if rec.get("learning_roadmap"):
                included_tags.append("Roadmap")
            if rec.get("interview_questions"):
                included_tags.append("Interview Q&A")
            tags_str = " • ".join(included_tags) if included_tags else "Match & Skill Gaps"

            with st.container(border=True):
                c_info, c_open, c_del = st.columns([3.0, 1.0, 0.9])
                with c_info:
                    st.markdown(
                        f"**{rec['job_title']}** &nbsp; `{aid}` &nbsp; — &nbsp; "
                        f"**{rec['overall_score']:.1f}%** ({rec.get('band_label', '')})"
                    )
                    st.caption(
                        f"Saved: {rec['created_at']} • Required Skill Match: {req_txt} • "
                        f"TF-IDF Similarity: {rec['text_similarity_score']:.1f}% • Includes: {tags_str}"
                    )
                with c_open:
                    if st.button("📂 Open", key=f"open_{aid}", type="primary", width="stretch"):
                        st.session_state["selected_history_id"] = aid
                        st.rerun()
                with c_del:
                    if st.button("🗑️ Delete", key=f"del_{aid}", type="secondary", width="stretch"):
                        del_res = delete_analysis(aid)
                        if del_res["success"]:
                            if st.session_state.get("selected_history_id") == aid:
                                st.session_state["selected_history_id"] = None
                            sync_history_from_db()
                            st.rerun()
                        else:
                            st.error(del_res["error_message"])

        selected_id = st.session_state.get("selected_history_id")
        if selected_id:
            fetch_res = get_analysis_by_id(selected_id)
            if fetch_res["success"] and fetch_res["record"]:
                st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
                _render_saved_record_details(fetch_res["record"])

    render_disclaimer(
        "<strong>Data Privacy:</strong> CareerLens avoids storing complete uploaded resume files, "
        "raw resume text, phone numbers, email addresses, or home addresses in SQLite."
    )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    if st.button("Go to Job Matcher →", type="primary"):
        navigate_to("job_matcher")
