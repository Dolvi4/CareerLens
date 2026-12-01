"""Skill Gap Analysis page UI for CareerLens (Phases 4 & 5)."""

import streamlit as st

from modules.ai_service import generate_skill_gap_recommendations, is_gemini_configured
from utils.helpers import (
    build_skill_distribution_donut,
    navigate_to,
    render_empty_state,
    render_info_card,
    render_metric_card,
    render_page_header,
    render_skill_badges,
)


def render() -> None:
    """Render the Skill Gap Analysis page UI."""
    match_result = st.session_state.get("match_result")
    resume_data = st.session_state.get("resume_data")
    job_data = st.session_state.get("job_data")
    is_active = match_result is not None

    render_page_header(
        title="🧩 Skill Gap Analysis",
        subtitle="Compare your detected resume skills against target job requirements and get AI-prioritized upskilling guidance.",
        badge_text="Live Skill Gaps & Learning Priorities" if is_active else "Skill Gap Comparison",
    )

    if not is_active:
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            render_metric_card("Strong Match Skills", "—", "Required skills found in resume")
        with c2:
            render_metric_card("Missing Skills", "—", "Required skills to prioritize")
        with c3:
            render_metric_card("Additional Skills", "—", "Extra skills beyond job requirements")

        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)

        b1, b2, b3 = st.columns(3, gap="medium")
        with b1:
            render_info_card(
                title="✅ Strong Match",
                body="Skills required by the job description that are already present in your resume.",
                badge="0 Skills",
                badge_variant="success",
            )
        with b2:
            render_info_card(
                title="⚠️ Missing Skills",
                body="High-priority job skills missing from your resume, ranked with suggested learning topics.",
                badge="0 Gaps",
                badge_variant="warning",
            )
        with b3:
            render_info_card(
                title="➕ Additional Skills",
                body="Valuable technical and soft skills on your resume not explicitly listed in the job post.",
                badge="0 Extra",
                badge_variant="indigo",
            )

        render_empty_state(
            icon="🧩",
            title="Skill Gap Charts & Learning Priorities Will Appear Here",
            description=(
                "Analyze your PDF resume on Resume Analyzer, then analyze a job description and click "
                "Compute Match Score on Job Matcher to view your real skill gaps, Plotly distribution chart, "
                "and AI-prioritized skill recommendations."
            ),
            badge_text="Requires Resume + Job Match Data",
        )
    else:
        matched_req = match_result["matched_required_skills"]
        missing_req = match_result["missing_required_skills"]
        additional = match_result["additional_resume_skills"]
        missing_pref = match_result["missing_preferred_skills"]

        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            render_metric_card("Strong Match Skills", str(len(matched_req)), f"Target: {match_result['job_title']}")
        with c2:
            render_metric_card("Missing Required Skills", str(len(missing_req)), "Priority gaps to address")
        with c3:
            render_metric_card("Additional Skills", str(len(additional)), "Extra resume strengths")

        with st.container(border=True):
            st.plotly_chart(build_skill_distribution_donut(match_result), width="stretch")

        col1, col2 = st.columns(2, gap="medium")
        with col1:
            render_skill_badges(
                "✅ Strong Match (Required)",
                matched_req,
                soft_style=True,
                badge_variant="success",
                empty_message="No required skills matched yet.",
            )
        with col2:
            render_skill_badges(
                "⚠️ Missing Required Skills (High Priority)",
                missing_req,
                badge_variant="warning",
                empty_message="Zero missing required skills!",
            )

        col3, col4 = st.columns(2, gap="medium")
        with col3:
            render_skill_badges(
                "📌 Missing Preferred Skills (Secondary Priority)",
                missing_pref,
                badge_variant="neutral",
                empty_message="No missing preferred skills.",
            )
        with col4:
            render_skill_badges(
                "➕ Additional Resume Skills",
                additional,
                badge_variant="indigo",
                empty_message="No additional skills outside the job description.",
            )

        # Phase 5: Personalized Skill Gap Recommendations via Gemini
        st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
        st.subheader("✨ AI-Prioritized Skill Gap Guidance")

        sg_col1, sg_col2 = st.columns([1.3, 1.7])
        with sg_col1:
            sg_label = (
                "🔄 Regenerate Skill Gap Plan"
                if st.session_state.get("ai_skill_gap_advice")
                else "✨ Generate Skill Gap Plan"
            )
            gen_sg = st.button(sg_label, type="primary", width="stretch")
        with sg_col2:
            st.caption(
                "Gemini prioritizes your missing skills in learning order with practice tasks & mini-projects."
                if is_gemini_configured()
                else "Add `GEMINI_API_KEY` to `.env` to generate AI learning priorities."
            )

        if gen_sg:
            with st.spinner("Prioritizing your skill gaps with Gemini..."):
                res = generate_skill_gap_recommendations(resume_data, job_data, match_result)
                if not res["success"]:
                    if res.get("error_type") == "no_skill_gaps":
                        st.success(res["error_message"])
                    else:
                        st.error(res["error_message"])
                else:
                    st.session_state["ai_skill_gap_advice"] = res["data"]

        sg_advice = st.session_state.get("ai_skill_gap_advice")
        if sg_advice and sg_advice.get("recommendations"):
            st.info("AI-generated guidance prioritized strictly for your missing skills on this role.")
            for rec in sg_advice["recommendations"]:
                order = rec.get("learning_order", "")
                skill_name = rec.get("skill_name", "Skill")
                priority = rec.get("priority", "High")
                with st.container(border=True):
                    st.markdown(f"**#{order} • {skill_name}** (`{priority} Priority`)")
                    if rec.get("why_it_matters"):
                        st.write(f"**Why it matters:** {rec['why_it_matters']}")
                    topics = rec.get("topics_to_cover", [])
                    if topics:
                        st.markdown("**Topics to cover:** " + ", ".join(f"`{t}`" for t in topics))
                    if rec.get("how_to_practice"):
                        st.markdown(f"**How to practice:** {rec['how_to_practice']}")
                    if rec.get("mini_project"):
                        st.markdown(f"**Mini-project idea:** {rec['mini_project']}")

    nav1, nav2 = st.columns(2, gap="medium")
    with nav1:
        if st.button("← Back to Job Matcher", type="secondary", width="stretch"):
            navigate_to("job_matcher")
    with nav2:
        if st.button("Next: AI Career Recommendations →", type="primary", width="stretch"):
            navigate_to("recommendations")
