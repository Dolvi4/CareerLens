"""Resume Analyzer page UI and Phase 2 processing integration for CareerLens."""

from html import escape
import streamlit as st

from modules.ai_service import generate_resume_feedback, is_gemini_configured
from modules.pdf_parser import extract_text_from_pdf
from modules.resume_parser import analyze_resume
from utils.helpers import (
    clear_ai_session_outputs,
    navigate_to,
    render_bullet_improver_widget,
    render_clean_html,
    render_empty_state,
    render_info_card,
    render_metric_card,
    render_page_header,
    render_skill_badges,
)


def _clear_resume_state() -> None:
    """Reset temporary in-memory resume data and invalidate stale match/AI results."""
    st.session_state["resume_uploaded"] = False
    st.session_state["resume_filename"] = None
    st.session_state["resume_file_signature"] = None
    st.session_state["resume_raw_text"] = ""
    st.session_state["resume_cleaned_text"] = ""
    st.session_state["resume_pdf_meta"] = None
    st.session_state["resume_error"] = None
    st.session_state["resume_data"] = None
    st.session_state["match_signature"] = None
    st.session_state["match_result"] = None
    st.session_state["ai_bullet_result"] = None
    clear_ai_session_outputs()


def render() -> None:
    """Render the Resume Analyzer UI."""
    render_page_header(
        title="📄 Resume Analyzer",
        subtitle="Upload your PDF resume to extract text, contact details, categorized skills, sections, and completeness checks.",
        badge_text="In-Memory PDF & Skill Extraction",
    )

    upload_col, guide_col = st.columns([1.45, 1.0], gap="large")

    with upload_col:
        with st.container(border=True):
            st.subheader("Upload PDF Resume")
            uploaded_file = st.file_uploader(
                "Choose a PDF resume file",
                type=["pdf"],
                help="Resumes are processed in memory and are not permanently stored on disk.",
            )

            if uploaded_file is not None:
                file_size_kb = round(uploaded_file.size / 1024, 1)
                signature = f"{uploaded_file.name}:{uploaded_file.size}"
                st.session_state["resume_uploaded"] = True
                st.session_state["resume_filename"] = uploaded_file.name

                # Clear stale error or previous analysis only if a brand new file was chosen
                if st.session_state.get("resume_file_signature") != signature:
                    st.session_state["resume_file_signature"] = signature
                    st.session_state["resume_error"] = None

                st.success(f"Selected file: **{uploaded_file.name}** ({file_size_kb} KB)")
            else:
                if st.session_state.get("resume_data") is not None:
                    meta = st.session_state.get("resume_pdf_meta") or {}
                    st.info(
                        f"Showing active session analysis for **{meta.get('filename', 'uploaded resume')}** "
                        f"({meta.get('file_size_kb', 0)} KB). Upload a new PDF to replace it."
                    )
                else:
                    st.caption(
                        "Supported format: Text-based PDF (.pdf). Scanned image-only PDFs are detected and flagged."
                    )

            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                analyze_clicked = st.button(
                    "🔍 Analyze Resume",
                    type="primary",
                    width="stretch",
                    disabled=(uploaded_file is None),
                )
            with btn_col2:
                if st.button("🗑️ Clear Current Resume", type="secondary", width="stretch"):
                    _clear_resume_state()
                    st.rerun()

            if analyze_clicked and uploaded_file is not None:
                file_bytes = uploaded_file.getvalue()
                file_size_kb = round(len(file_bytes) / 1024, 1)

                with st.spinner("Extracting PDF text and analyzing resume sections..."):
                    pdf_result = extract_text_from_pdf(file_bytes, uploaded_file.name)

                    if not pdf_result["success"]:
                        st.session_state["resume_error"] = pdf_result["error_message"]
                        st.session_state["resume_data"] = None
                        st.session_state["resume_raw_text"] = ""
                        st.session_state["resume_cleaned_text"] = ""
                        st.session_state["resume_pdf_meta"] = None
                    else:
                        cleaned_text = pdf_result["cleaned_text"]
                        parsed_resume = analyze_resume(cleaned_text)

                        st.session_state["resume_error"] = None
                        st.session_state["resume_raw_text"] = pdf_result["raw_text"]
                        st.session_state["resume_cleaned_text"] = cleaned_text
                        st.session_state["resume_pdf_meta"] = {
                            "filename": uploaded_file.name,
                            "file_size_kb": file_size_kb,
                            "page_count": pdf_result["page_count"],
                            "char_count": pdf_result["char_count"],
                            "word_count": pdf_result["word_count"],
                        }
                        st.session_state["resume_data"] = parsed_resume
                        # Invalidate any match or AI results computed for a previous resume
                        st.session_state["match_signature"] = None
                        st.session_state["match_result"] = None
                        clear_ai_session_outputs()

                st.rerun()

    with guide_col:
        render_info_card(
            title="🔒 Privacy-First Processing",
            body=(
                "Uploaded PDFs are read directly from memory without saving copies to disk. "
                "Extracted text stays only in temporary session state and can be cleared anytime."
            ),
            badge="In-Memory",
            badge_variant="success",
        )
        render_info_card(
            title="📋 Extracted Information",
            body=(
                "Personal info (Name, Email, Phone, LinkedIn, GitHub, Portfolio), Education, "
                "Categorized Skills, Projects, Experience, Certifications, and Completeness checks."
            ),
            badge="Active",
            badge_variant="indigo",
        )

    # Display PDF extraction errors clearly if present
    resume_error = st.session_state.get("resume_error")
    if resume_error:
        st.error(resume_error)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    st.subheader("Extracted Resume Profile")

    resume_data = st.session_state.get("resume_data")
    pdf_meta = st.session_state.get("resume_pdf_meta") or {}

    if resume_data is None:
        render_empty_state(
            icon="📑",
            title="No Parsed Resume Data Available Yet",
            description=(
                "Upload a text-based PDF resume above and click Analyze Resume to inspect your "
                "summary, contact details, categorized skills, detected sections, and completeness report."
            ),
            badge_text="Upload & Analyze a PDF to Begin",
        )
        tab1, tab2, tab3, tab4 = st.tabs(
            ["Overview & Contact", "Detected Skills", "Education & Experience", "Completeness & Tips"]
        )
        with tab1:
            st.caption("Resume summary and detected contact links will display here.")
        with tab2:
            st.caption("Categorized technical and soft skill badges will display here.")
        with tab3:
            st.caption("Education, Experience, Projects, Certifications, and Achievements will display here.")
        with tab4:
            st.caption("Section completeness checklist and missing-section suggestions will display here.")
    else:
        st.success(
            f"Resume analyzed successfully: **{pdf_meta.get('filename', 'PDF')}** • "
            f"{pdf_meta.get('page_count', 1)} page(s) • {pdf_meta.get('word_count', 0)} words extracted."
        )

        skills_info = resume_data["skills"]
        completeness = resume_data["completeness"]
        personal = resume_data["personal_info"]
        sections = resume_data["sections"]
        edu_details = resume_data["education_details"]

        if skills_info["total_count"] == 0:
            st.warning(
                "Text was extracted from your PDF, but no skills from the CareerLens skill dictionary "
                "were detected. Check the extracted text below or verify standard skill names are present."
            )

        # Top KPI strip
        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            render_metric_card("Total Skills", str(skills_info["total_count"]), "Deduplicated skills detected")
        with k2:
            render_metric_card(
                "Technical Skills",
                str(len(skills_info["technical_skills"])),
                "Tools, languages & frameworks",
            )
        with k3:
            render_metric_card("Soft Skills", str(len(skills_info["soft_skills"])), "Interpersonal & agile traits")
        with k4:
            render_metric_card(
                "Completeness",
                f"{completeness['completeness_pct']}%",
                f"{completeness['completed_count']} of {completeness['total_checks']} key checks",
            )

        tab1, tab2, tab3, tab4 = st.tabs(
            ["Overview & Contact", "Detected Skills", "Resume Sections", "Completeness & Tips"]
        )

        with tab1:
            st.markdown("#### Resume Summary")
            with st.container(border=True):
                st.markdown(resume_data["summary"])

            st.markdown("#### Personal & Contact Details")
            c_left, c_right = st.columns(2, gap="medium")
            with c_left:
                with st.container(border=True):
                    st.markdown(f"**Name:** {personal['name']}")
                    st.markdown(f"**Email:** {personal['email']}")
                    st.markdown(f"**Phone:** {personal['phone']}")
            with c_right:
                with st.container(border=True):
                    st.markdown(f"**LinkedIn:** {personal['linkedin']}")
                    st.markdown(f"**GitHub:** {personal['github']}")
                    st.markdown(f"**Portfolio:** {personal['portfolio']}")

            if sections["summary"] != "Not detected":
                st.markdown("#### Profile / Objective Section (From Resume)")
                with st.container(border=True):
                    st.text(sections["summary"])

        with tab2:
            categorized = skills_info["categorized_skills"]
            if not categorized:
                render_empty_state(
                    icon="🔍",
                    title="No Skills Detected",
                    description=(
                        "No matching skills from the CareerLens skill dictionary were found in the extracted text."
                    ),
                )
            else:
                st.markdown(
                    f"Detected **{skills_info['total_count']} unique skill(s)** across "
                    f"**{len(categorized)} category/categories**."
                )
                categories_list = list(categorized.items())
                for idx in range(0, len(categories_list), 2):
                    col_a, col_b = st.columns(2, gap="medium")
                    for col, (cat_name, cat_skills) in zip((col_a, col_b), categories_list[idx : idx + 2]):
                        with col:
                            render_skill_badges(
                                cat_name,
                                cat_skills,
                                soft_style=(cat_name == "Soft Skills"),
                            )

        with tab3:
            st.markdown("#### Education")
            with st.container(border=True):
                if edu_details["detected"]:
                    if edu_details["degrees"]:
                        st.markdown(f"**Detected Degree(s):** {', '.join(edu_details['degrees'])}")
                    if edu_details["institutions"]:
                        st.markdown(f"**Institution(s):** {', '.join(edu_details['institutions'])}")
                    if edu_details["years"]:
                        st.markdown(f"**Year(s) Mentioned:** {', '.join(edu_details['years'])}")
                    if edu_details["raw_section"] != "Not detected":
                        st.markdown("**Education Section Text:**")
                        st.text(edu_details["raw_section"])
                else:
                    st.write("Not detected")

            section_cards = [
                ("Experience / Internships", sections["experience"]),
                ("Projects", sections["projects"]),
                ("Certifications", sections["certifications"]),
                ("Achievements", sections["achievements"]),
                ("Extracurricular Activities", sections["extracurricular"]),
            ]
            for sec_title, sec_body in section_cards:
                st.markdown(f"#### {sec_title}")
                with st.container(border=True):
                    if sec_body == "Not detected":
                        st.caption("Not detected")
                    else:
                        st.text(sec_body)

        with tab4:
            st.markdown("#### Resume Completeness Score")
            st.progress(completeness["completeness_pct"] / 100.0)
            st.caption(
                f"{completeness['completed_count']} of {completeness['total_checks']} recommended resume elements detected."
            )

            chk_left, chk_right = st.columns(2, gap="medium")
            with chk_left:
                st.markdown("#### Section Checklist")
                with st.container(border=True):
                    for item in completeness["checks"]:
                        icon = "✅" if item["present"] else "⚠️"
                        st.markdown(f"{icon} **{item['label']}**")

            with chk_right:
                st.markdown("#### Improvement Suggestions")
                with st.container(border=True):
                    if completeness["suggestions"]:
                        for tip in completeness["suggestions"]:
                            st.markdown(f"- {tip}")
                    else:
                        st.success("All core resume sections and contact links were detected!")

            st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)
            st.markdown("#### ✨ AI Resume Assistant (Gemini)")
            ai_fb_col1, ai_fb_col2 = st.columns([1.2, 1.8])
            with ai_fb_col1:
                gen_ra_fb = st.button(
                    "✨ Get AI Resume Feedback",
                    key="ra_gen_feedback_btn",
                    type="primary",
                    width="stretch",
                )
            with ai_fb_col2:
                st.caption(
                    "AI-generated feedback (anonymized context) — API Ready."
                    if is_gemini_configured()
                    else "Requires `GEMINI_API_KEY` in `.env`."
                )

            if gen_ra_fb:
                with st.spinner("Generating AI resume feedback..."):
                    fb_res = generate_resume_feedback(
                        resume_data,
                        job_data=st.session_state.get("job_data"),
                        match_result=st.session_state.get("match_result"),
                    )
                    if not fb_res["success"]:
                        st.error(fb_res["error_message"])
                    else:
                        st.session_state["ai_resume_feedback"] = fb_res["data"]

            ra_fb = st.session_state.get("ai_resume_feedback")
            if ra_fb:
                f1, f2 = st.columns(2, gap="medium")
                with f1:
                    with st.container(border=True):
                        st.markdown("**Strengths**")
                        for item in ra_fb.get("strengths", []):
                            st.markdown(f"- {item}")
                with f2:
                    with st.container(border=True):
                        st.markdown("**Key Improvements**")
                        for item in ra_fb.get("weaknesses", []):
                            st.markdown(f"- {item}")

            render_bullet_improver_widget(st.session_state.get("job_data"), key_prefix="ra")

        with st.expander("View Extracted Resume Text"):
            st.text_area(
                "Cleaned extracted text (in-memory only)",
                value=st.session_state.get("resume_cleaned_text", ""),
                height=260,
                disabled=True,
            )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    if st.button("Next Step: Open Job Matcher →", type="secondary"):
        navigate_to("job_matcher")
