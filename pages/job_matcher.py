"""Job Description Analyzer & Matching Engine UI page for CareerLens (Phases 3 & 4)."""

import streamlit as st

from modules.job_parser import analyze_job_description
from modules.matching_engine import calculate_match
from utils.constants import DEFAULT_SKILL_WEIGHT, DEFAULT_TEXT_WEIGHT
from utils.helpers import (
    build_score_breakdown_chart,
    build_skill_distribution_donut,
    clear_ai_session_outputs,
    navigate_to,
    render_clean_html,
    render_disclaimer,
    render_empty_state,
    render_info_card,
    render_metric_card,
    render_page_header,
    render_save_analysis_bar,
    render_skill_badges,
)


def _clear_job_state() -> None:
    """Clear current job title, description, parsed job analysis, and match/AI results."""
    st.session_state["job_title_input"] = ""
    st.session_state["job_description"] = ""
    st.session_state["job_signature"] = None
    st.session_state["job_error"] = None
    st.session_state["job_data"] = None
    st.session_state["match_signature"] = None
    st.session_state["match_result"] = None
    clear_ai_session_outputs()


def _invalidate_stale_match(current_jd_sig: str) -> bool:
    """Invalidate stale match results if resume or job inputs changed since last match.

    Returns True if the JD input text/title has unanalyzed edits compared to job_signature.
    """
    saved_job_sig = st.session_state.get("job_signature")
    has_unanalyzed_jd_edits = bool(
        st.session_state.get("job_data") is not None
        and saved_job_sig is not None
        and saved_job_sig != current_jd_sig
    )

    expected_match_sig = f"{st.session_state.get('resume_file_signature')}||{saved_job_sig}"
    if st.session_state.get("match_result") is not None:
        if has_unanalyzed_jd_edits or st.session_state.get("match_signature") != expected_match_sig:
            st.session_state["match_result"] = None
            st.session_state["match_signature"] = None
            clear_ai_session_outputs()

    return has_unanalyzed_jd_edits


def _render_score_explanation(match_result: dict) -> None:
    """Render the 'How Your Match Score Is Calculated' section with live user values."""
    st.markdown("### 📐 How Your Match Score Is Calculated")
    with st.container(border=True):
        st.markdown(
            """
            1. **Skill Matching:** CareerLens checks how many required technical skills from the job
               description appear in your resume (handling aliases like `sklearn` → `Scikit-learn`
               without counting duplicates).
               `Required Skill Match = (Matched Required Skills ÷ Total Required Skills) × 100`
            2. **TF-IDF Vectorization:** TF-IDF (*Term Frequency–Inverse Document Frequency*) converts
               both your resume and the job description into numeric vectors, giving higher importance
               to meaningful domain keywords than common filler words.
            3. **Cosine Similarity:** Measures the angle between the resume TF-IDF vector and the job
               description TF-IDF vector on a `0–100` scale—higher values indicate stronger phrasing
               and topic overlap.
            4. **Weighted Formula (70 / 30):** Required skills carry the primary weight (`70%`), while
               broader textual similarity contributes `30%`. Preferred skills are tracked separately so
               they never inflate or distort your required skill score.
            """
        )

        st.markdown("**Your Live Calculation:**")
        req_score = match_result.get("required_skill_score")
        text_score = match_result["text_similarity_score"]
        overall = match_result["overall_score"]
        sw_pct = int(round(match_result["skill_weight"] * 100))
        tw_pct = int(round(match_result["text_weight"] * 100))

        if req_score is not None:
            w_skill = match_result["weighted_skill_part"]
            w_text = match_result["weighted_text_part"]
            st.info(
                f"Overall Match Score = ({sw_pct}% × {req_score:.1f}%) + ({tw_pct}% × {text_score:.1f}%) "
                f"= {w_skill:.1f} + {w_text:.1f} = **{overall:.1f}%**"
            )
        else:
            st.info(
                f"No required skills were identified in this job description, so Required Skill Match is **N/A** "
                f"and Overall Match Score falls back to Text Similarity = **{overall:.1f}%**."
            )

        st.caption(
            "Note: This score is CareerLens's own transparent compatibility estimate—not an official "
            "employer ATS score—and does not guarantee interview shortlisting or job selection."
        )


def render() -> None:
    """Render the Job Matcher, JD Analyzer, and Compatibility Matching Engine UI."""
    render_page_header(
        title="🎯 Job Matcher",
        subtitle="Analyze a target job description and compute resume-to-job compatibility using skill overlap and TF-IDF Cosine Similarity.",
        badge_text="JD Parser & 70/30 Match Engine",
    )

    resume_data = st.session_state.get("resume_data")
    job_data = st.session_state.get("job_data")

    if resume_data is not None:
        r_status = "Analyzed"
        r_sub = f"{st.session_state.get('resume_filename', 'Resume')} ({len(resume_data.get('all_skills', []))} skills)"
    elif st.session_state.get("resume_uploaded"):
        r_status = "Selected"
        r_sub = "Click Analyze Resume first"
    else:
        r_status = "Not Uploaded"
        r_sub = "Upload on Resume Analyzer"

    if job_data is not None:
        j_status = "Analyzed"
        j_sub = f"{job_data['job_title']} ({job_data['skills']['total_count']} skills)"
    elif st.session_state.get("job_description", "").strip():
        j_status = "Entered"
        j_sub = "Click Analyze Job Description"
    else:
        j_status = "Empty"
        j_sub = "Paste JD below to begin"

    match_preview = st.session_state.get("match_result")
    m_status = f"{match_preview['overall_score']:.1f}%" if match_preview else "Pending"
    m_sub = match_preview["band_label"] if match_preview else "70% Skills + 30% TF-IDF"

    s1, s2, s3 = st.columns(3, gap="medium")
    with s1:
        render_metric_card("Resume Status", r_status, r_sub)
    with s2:
        render_metric_card("Job Description", j_status, j_sub)
    with s3:
        render_metric_card("Match Score", m_status, m_sub)

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    jd_col, info_col = st.columns([1.45, 1.0], gap="large")

    with jd_col:
        with st.container(border=True):
            st.subheader("Target Job Description")
            job_title_input = st.text_input(
                "Job Title (optional — auto-detected from JD if left blank)",
                value=st.session_state.get("job_title_input", ""),
                placeholder="e.g., Python Developer, Data Analyst, Machine Learning Engineer",
            )
            st.session_state["job_title_input"] = job_title_input

            jd_text = st.text_area(
                "Paste or edit the full job description",
                value=st.session_state.get("job_description", ""),
                height=250,
                placeholder=(
                    "Paste the job overview, responsibilities, required technical skills, "
                    "preferred skills, and qualifications here..."
                ),
            )
            st.session_state["job_description"] = jd_text

            current_jd_sig = f"{job_title_input.strip()}||{jd_text.strip()}"
            has_unanalyzed_edits = _invalidate_stale_match(current_jd_sig)
            if has_unanalyzed_edits:
                st.warning("Job description edited — click **Analyze Job Description** to update requirements and recalculate.")

            c1, c2 = st.columns(2)
            with c1:
                analyze_clicked = st.button(
                    "🔍 Analyze Job Description",
                    type="primary",
                    width="stretch",
                )
            with c2:
                if st.button("🧹 Clear Job Description", type="secondary", width="stretch"):
                    _clear_job_state()
                    st.rerun()

            if analyze_clicked:
                if (
                    st.session_state.get("job_data") is not None
                    and st.session_state.get("job_signature") == current_jd_sig
                ):
                    st.info("Input has not changed — displaying the current job description analysis.")
                else:
                    with st.spinner("Analyzing job description and extracting requirements..."):
                        parsed = analyze_job_description(jd_text, user_job_title=job_title_input)
                        if not parsed["success"]:
                            st.session_state["job_error"] = parsed["error_message"]
                            st.session_state["job_data"] = None
                            st.session_state["job_signature"] = None
                        else:
                            st.session_state["job_error"] = None
                            st.session_state["job_data"] = parsed
                            st.session_state["job_signature"] = current_jd_sig

                        # Always clear previous match and AI outputs when JD changes
                        st.session_state["match_result"] = None
                        st.session_state["match_signature"] = None
                        clear_ai_session_outputs()
                    st.rerun()

    with info_col:
        st.subheader("How CareerLens Analyzes & Matches")
        render_clean_html(
            f"""
            <div class="cl-card">
                <div class="cl-card-header">
                    <div class="cl-card-title">Transparent Hybrid Pipeline</div>
                </div>
                <p class="cl-card-muted">
                    • <strong>Phase 3 (JD Parser):</strong> Extracts Required, Preferred, and Soft skills,
                    responsibilities, qualifications, and keywords.<br>
                    • <strong>Phase 4 (Matching Engine):</strong> Combines
                    <strong>{int(DEFAULT_SKILL_WEIGHT * 100)}%</strong> Required Skill Match +
                    <strong>{int(DEFAULT_TEXT_WEIGHT * 100)}%</strong> Scikit-learn TF-IDF Cosine Similarity.
                </p>
                <hr style="border:none; border-top:1px solid #E2E8F0; margin:0.8rem 0;">
                <p class="cl-card-muted">
                    Preferred skills are evaluated separately and never inflate your required skill score.
                </p>
            </div>
            """
        )

    job_error = st.session_state.get("job_error")
    if job_error:
        st.error(job_error)

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    st.subheader("Job Description Analysis Results")

    job_data = st.session_state.get("job_data")
    if job_data is None:
        render_empty_state(
            icon="📋",
            title="No Job Description Analyzed Yet",
            description=(
                "Paste a job description above and click Analyze Job Description to view extracted "
                "required vs. preferred skills, soft skills, responsibilities, qualifications, "
                "experience requirements, and important keywords."
            ),
            badge_text="Step 1: Analyze a Job Description",
        )
    else:
        skills_info = job_data["skills"]
        pref_count = len(job_data["preferred_skills"])
        pref_value = (
            str(pref_count)
            if skills_info["classification_status"] == "explicit"
            else "Unspecified"
        )

        st.success(
            f"Job description analyzed for **{job_data['job_title']}** • "
            f"{job_data['word_count']} words • {skills_info['total_count']} unique skill(s) detected."
        )

        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            render_metric_card("Job Title", job_data["job_title"], "Detected / specified role")
        with k2:
            render_metric_card("Total Skills", str(skills_info["total_count"]), "Technical + Soft skills")
        with k3:
            render_metric_card(
                "Required Skills",
                str(len(job_data["required_skills"])),
                "Explicit" if skills_info["classification_status"] == "explicit" else "Inferred from JD",
            )
        with k4:
            render_metric_card(
                "Preferred Skills",
                pref_value,
                "Nice-to-have skills" if skills_info["classification_status"] == "explicit" else "Not separated in JD",
            )

        if skills_info["classification_status"] != "explicit":
            st.info(skills_info["classification_note"])

        tab_overview, tab_skills, tab_details, tab_sections = st.tabs(
            [
                "Overview & Keywords",
                "Skills Breakdown",
                "Responsibilities & Qualifications",
                "Detected JD Sections",
            ]
        )

        with tab_overview:
            st.markdown("#### JD Summary")
            with st.container(border=True):
                st.markdown(job_data["summary"])

            st.markdown("#### Important Keywords")
            if job_data["keywords"]:
                render_skill_badges("Top Keywords", job_data["keywords"], badge_variant="indigo")
            else:
                st.caption("No prominent keywords extracted.")

            overview_text = job_data["sections"]["overview"]
            about_text = job_data["sections"]["about_company"]
            if overview_text != "Not detected" or about_text != "Not detected":
                o_col1, o_col2 = st.columns(2, gap="medium")
                with o_col1:
                    st.markdown("#### Job Overview")
                    with st.container(border=True):
                        if overview_text == "Not detected":
                            st.caption("Not detected")
                        else:
                            st.text(overview_text)
                with o_col2:
                    st.markdown("#### About the Company")
                    with st.container(border=True):
                        if about_text == "Not detected":
                            st.caption("Not detected")
                        else:
                            st.text(about_text)

        with tab_skills:
            if skills_info["total_count"] == 0:
                render_empty_state(
                    icon="🔍",
                    title="No Recognized Skills Detected",
                    description="No skills from the CareerLens skill dictionary matched this job description.",
                )
            else:
                req_title = (
                    "Required / Must-Have Skills"
                    if skills_info["classification_status"] == "explicit"
                    else "Technical Skills (Inferred Requirements)"
                )
                c_req, c_pref = st.columns(2, gap="medium")
                with c_req:
                    render_skill_badges(
                        req_title,
                        job_data["required_skills"],
                        badge_variant="indigo",
                        empty_message="No required technical skills detected.",
                    )
                with c_pref:
                    render_skill_badges(
                        "Preferred / Nice-to-Have Skills",
                        job_data["preferred_skills"],
                        badge_variant="info",
                        empty_message=(
                            "Unspecified — no separate preferred skills were listed in this job description."
                            if skills_info["classification_status"] != "explicit"
                            else "None specified in the preferred section."
                        ),
                    )

                if job_data["soft_skills"]:
                    render_skill_badges(
                        "Soft Skills",
                        job_data["soft_skills"],
                        soft_style=True,
                        badge_variant="success",
                    )

                with st.expander("View Detected Skills by Category"):
                    cats = list(skills_info["categorized_skills"].items())
                    for idx in range(0, len(cats), 2):
                        col_a, col_b = st.columns(2, gap="medium")
                        for col, (cat_name, cat_skills) in zip((col_a, col_b), cats[idx : idx + 2]):
                            with col:
                                render_skill_badges(
                                    cat_name,
                                    cat_skills,
                                    soft_style=(cat_name == "Soft Skills"),
                                )

        with tab_details:
            st.markdown("#### Responsibilities")
            with st.container(border=True):
                if job_data["responsibilities"]:
                    for item in job_data["responsibilities"]:
                        st.markdown(f"- {item}")
                else:
                    st.caption("No explicit Responsibilities section detected in this job description.")

            q_col, e_col = st.columns(2, gap="medium")
            with q_col:
                st.markdown("#### Qualifications")
                with st.container(border=True):
                    if job_data["qualifications"]:
                        for item in job_data["qualifications"]:
                            st.markdown(f"- {item}")
                    else:
                        st.caption("No explicit educational qualifications detected.")
            with e_col:
                st.markdown("#### Experience Requirements")
                with st.container(border=True):
                    if job_data["experience_requirements"]:
                        for item in job_data["experience_requirements"]:
                            st.markdown(f"- {item}")
                    else:
                        st.caption("No explicit years-of-experience requirement detected.")

        with tab_sections:
            section_labels = [
                ("Job Overview", "overview"),
                ("Responsibilities", "responsibilities"),
                ("Requirements", "requirements"),
                ("Required Skills", "required_skills"),
                ("Preferred Skills", "preferred_skills"),
                ("Qualifications", "qualifications"),
                ("Experience", "experience"),
                ("About the Company", "about_company"),
            ]
            for label, key in section_labels:
                val = job_data["sections"].get(key, "Not detected")
                with st.expander(f"{label} ({'Detected' if val != 'Not detected' else 'Not detected'})"):
                    if val == "Not detected":
                        st.caption("Not detected")
                    else:
                        st.text(val)

    # =========================================================================
    # Phase 4: Resume-to-Job Compatibility Matching Engine
    # =========================================================================
    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    st.subheader("Compatibility Matching Engine")

    m_btn_col, m_info_col = st.columns([1.2, 1.8])
    with m_btn_col:
        run_match_clicked = st.button(
            "⚡ Compute Match Score",
            type="primary",
            width="stretch",
        )
    with m_info_col:
        if resume_data is None:
            st.caption("Requires an analyzed resume on the **Resume Analyzer** page first.")
        elif job_data is None or has_unanalyzed_edits:
            st.caption("Requires an up-to-date analyzed job description above.")
        else:
            st.caption("Ready to compare your analyzed resume with the current job description.")

    if run_match_clicked:
        if has_unanalyzed_edits:
            st.error("Please click **Analyze Job Description** first so the matching engine uses your latest edits.")
        else:
            with st.spinner("Computing TF-IDF Cosine Similarity and skill compatibility..."):
                result = calculate_match(
                    resume_data=resume_data,
                    resume_text=st.session_state.get("resume_cleaned_text", ""),
                    job_data=job_data,
                )
                if not result["success"]:
                    st.session_state["match_result"] = None
                    st.session_state["match_signature"] = None
                    st.error(result["error_message"])
                else:
                    st.session_state["match_result"] = result
                    st.session_state["match_signature"] = (
                        f"{st.session_state.get('resume_file_signature')}||{st.session_state.get('job_signature')}"
                    )
                    clear_ai_session_outputs()
                    st.rerun()

    match_result = st.session_state.get("match_result")
    if match_result is None:
        render_empty_state(
            icon="📈",
            title="Ready to Calculate Compatibility",
            description=(
                "Once both your Resume (Phase 2) and Job Description (Phase 3) are analyzed, "
                "click Compute Match Score to see your Overall Match Score, Skill Overlap %, "
                "TF-IDF Text Similarity %, matched vs. missing skills, and interactive charts."
            ),
            badge_text="Click Compute Match Score Above",
        )
    else:
        req_val = (
            f"{match_result['required_skill_score']:.1f}%"
            if match_result["required_skill_score"] is not None
            else "N/A"
        )
        pref_val = (
            f"{match_result['preferred_skill_score']:.1f}%"
            if match_result["preferred_skill_score"] is not None
            else "N/A"
        )

        # 4 Score Cards + Progress Bars
        sc1, sc2, sc3, sc4 = st.columns(4, gap="medium")
        with sc1:
            render_metric_card(
                "Overall Match Score",
                f"{match_result['overall_score']:.1f}%",
                match_result["band_label"],
            )
            st.progress(match_result["overall_score"] / 100.0)
        with sc2:
            render_metric_card(
                "Required Skill Match",
                req_val,
                (
                    f"{len(match_result['matched_required_skills'])} of {match_result['total_required_skills']} matched"
                    if match_result["total_required_skills"] > 0
                    else "No required skills in JD"
                ),
            )
            st.progress((match_result["required_skill_score"] or 0.0) / 100.0)
        with sc3:
            render_metric_card(
                "Text Similarity (TF-IDF)",
                f"{match_result['text_similarity_score']:.1f}%",
                "Cosine similarity (0–100)",
            )
            st.progress(match_result["text_similarity_score"] / 100.0)
        with sc4:
            render_metric_card(
                "Preferred Skill Match",
                pref_val,
                (
                    f"{len(match_result['matched_preferred_skills'])} of {match_result['total_preferred_skills']} matched"
                    if match_result["total_preferred_skills"] > 0
                    else "Unspecified in JD"
                ),
            )
            st.progress((match_result["preferred_skill_score"] or 0.0) / 100.0)

        st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)

        # Match Summary Card
        with st.container(border=True):
            sum_left, sum_right = st.columns([4, 1])
            with sum_left:
                st.markdown("#### Compatibility Summary")
            with sum_right:
                render_clean_html(
                    f'<div style="text-align:right;"><span class="cl-badge cl-badge-{match_result["band_variant"]}">{match_result["band_label"]}</span></div>'
                )
            st.markdown(match_result["summary"])
            if match_result["scoring_mode"] == "text_similarity_only":
                st.info(match_result["scoring_note"])
            else:
                st.caption(match_result["scoring_note"])

        # Interactive Plotly Visualizations
        ch1, ch2 = st.columns(2, gap="medium")
        with ch1:
            with st.container(border=True):
                st.plotly_chart(build_score_breakdown_chart(match_result), width="stretch")
        with ch2:
            with st.container(border=True):
                st.plotly_chart(build_skill_distribution_donut(match_result), width="stretch")

        # Skill Comparison Buckets
        st.markdown("#### Skill Comparison Details")
        r_col1, r_col2 = st.columns(2, gap="medium")
        with r_col1:
            render_skill_badges(
                "✅ Matched Required Skills",
                match_result["matched_required_skills"],
                soft_style=True,
                badge_variant="success",
                empty_message="No required job skills matched your resume.",
            )
        with r_col2:
            render_skill_badges(
                "⚠️ Missing Required Skills",
                match_result["missing_required_skills"],
                badge_variant="warning",
                empty_message="No missing required skills — 100% of detected required skills matched!"
                if match_result["total_required_skills"] > 0
                else "No required skills were identified in the JD.",
            )

        p_col1, p_col2 = st.columns(2, gap="medium")
        with p_col1:
            render_skill_badges(
                "🌟 Matched Preferred Skills",
                match_result["matched_preferred_skills"],
                soft_style=True,
                badge_variant="info",
                empty_message="No preferred skills matched."
                if match_result["total_preferred_skills"] > 0
                else "No separate preferred skills were listed in the JD.",
            )
        with p_col2:
            render_skill_badges(
                "📌 Missing Preferred Skills",
                match_result["missing_preferred_skills"],
                badge_variant="neutral",
                empty_message="No missing preferred skills."
                if match_result["total_preferred_skills"] > 0
                else "No separate preferred skills were listed in the JD.",
            )

        render_skill_badges(
            "➕ Additional Resume Skills (Not Required by JD)",
            match_result["additional_resume_skills"],
            badge_variant="indigo",
            empty_message="All detected resume skills overlapped with the job description.",
        )

        # Required Section 6: How Your Match Score Is Calculated
        _render_score_explanation(match_result)

        st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
        render_save_analysis_bar(key_prefix="jm")

    render_disclaimer(
        "<strong>Important:</strong> The CareerLens compatibility score is an educational estimate based on "
        "keyword skill overlap and TF-IDF text similarity. It is <strong>not</strong> an official ATS score "
        "and does not predict hiring outcomes."
    )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    if st.button("Explore Skill Gap Analysis →", type="secondary"):
        navigate_to("skill_gap")
