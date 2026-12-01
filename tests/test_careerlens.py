"""Comprehensive pytest suite covering all CareerLens modules and edge cases."""

import json
import os
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pymupdf as fitz
from streamlit.testing.v1 import AppTest

from modules import ai_service, database
from modules.job_parser import analyze_job_description
from modules.matching_engine import calculate_match, calculate_text_similarity
from modules.pdf_parser import extract_text_from_pdf
from modules.resume_parser import analyze_resume
from modules.skill_extractor import extract_skills
from utils.text_processing import clean_extracted_pdf_text


def _make_pdf_bytes(pages: list[str]) -> bytes:
    """Helper to generate an in-memory PDF document for testing."""
    doc = fitz.open()
    for page_text in pages:
        page = doc.new_page()
        y = 50
        for line in page_text.splitlines():
            page.insert_text((50, y), line, fontsize=11)
            y += 16
    raw = doc.tobytes()
    doc.close()
    return raw


# =============================================================================
# 1. PDF Extraction & Text Preprocessing Tests
# =============================================================================


def test_pdf_valid_multipage_extraction():
    p1 = "Ananya Verma\nananya@example.com | +91 9876543210\nEDUCATION\nB.Tech CSE, 2026"
    p2 = "TECHNICAL SKILLS\nPython, SQL, Scikit-learn, Docker\nPROJECTS\nCareerLens NLP App"
    res = extract_text_from_pdf(_make_pdf_bytes([p1, p2]), "resume.pdf")
    assert res["success"]
    assert res["page_count"] == 2
    assert "Ananya Verma" in res["cleaned_text"]
    assert "CareerLens NLP App" in res["cleaned_text"]


def test_pdf_edge_cases():
    assert extract_text_from_pdf(b"", "empty.pdf")["error_type"] == "empty_file"
    assert extract_text_from_pdf(b"not a pdf", "bad.pdf")["error_type"] == "corrupted_pdf"
    assert extract_text_from_pdf(b"%PDF-broken", "corrupt.pdf")["error_type"] == "corrupted_pdf"
    assert extract_text_from_pdf(b"text", "resume.txt")["error_type"] == "invalid_type"

    scanned_like = extract_text_from_pdf(_make_pdf_bytes(["Resume"]), "scan.pdf")
    assert not scanned_like["success"]
    assert scanned_like["error_type"] == "scanned_pdf"
    assert "OCR is not currently supported" in scanned_like["error_message"]


def test_text_cleaning_preserves_technical_tokens():
    raw = "• Built C++ & Node.js APIs\ufb01le  \r\n  Email: test@example.com  "
    cleaned = clean_extracted_pdf_text(raw)
    assert "- Built C++ & Node.js APIsfile" in cleaned
    assert "test@example.com" in cleaned


# =============================================================================
# 2. Skill Extraction & Resume Parsing Tests
# =============================================================================


def test_skill_aliases_deduplication_and_partial_match_safety():
    text = (
        "Skills: Python, py, python3, sklearn, scikit-learn, reactjs, React.js, "
        "postgres, dsa, genai, k8s, JavaScript, HTML5, CSS3, GitHub, CI/CD"
    )
    res = extract_skills(text)
    skills = set(res["all_skills"])
    assert {
        "Python",
        "Scikit-learn",
        "React",
        "PostgreSQL",
        "Data Structures and Algorithms",
        "Generative AI",
        "Kubernetes",
        "JavaScript",
        "HTML",
        "CSS",
        "GitHub",
        "CI/CD",
    }.issubset(skills)
    assert len(res["all_skills"]) == len(skills)
    # Guard against partial-match false positives
    assert "Java" not in skills
    assert "Git" not in skills
    assert "C" not in skills
    assert "R" not in skills
    assert "Go" not in skills


def test_resume_parser_extracts_sections_and_handles_missing():
    text = """Rohan Mehta
rohan.mehta@example.org | (415) 555-0192
https://linkedin.com/in/rohan-mehta

ACADEMIC BACKGROUND
B.Tech in Data Science, NIT, 2026

Core Competencies: Python, Pandas, SQL

Key Projects
Customer Churn Analysis with Scikit-learn
"""
    parsed = analyze_resume(text)
    assert parsed["personal_info"]["name"] == "Rohan Mehta"
    assert parsed["personal_info"]["email"] == "rohan.mehta@example.org"
    assert parsed["sections"]["education"] != "Not detected"
    assert parsed["sections"]["projects"] != "Not detected"
    assert parsed["sections"]["certifications"] == "Not detected"
    assert parsed["completeness"]["completeness_pct"] > 0


# =============================================================================
# 3. Job Description Parser Tests
# =============================================================================


def test_job_parser_explicit_vs_unspecified_and_validation():
    assert not analyze_job_description("   ")["success"]
    assert not analyze_job_description("Too short")["success"]

    explicit_jd = """Job Title: ML Engineer
Required Skills: Python, PyTorch, SQL
Preferred Skills: AWS, Docker
Responsibilities
- Train and evaluate NLP models
Qualifications
- B.Tech in Computer Science with 1-3 years of experience
"""
    res_exp = analyze_job_description(explicit_jd)
    assert res_exp["success"]
    assert res_exp["job_title"] == "ML Engineer"
    assert res_exp["skills"]["classification_status"] == "explicit"
    assert {"Python", "PyTorch", "SQL", "NLP", "Machine Learning"}.issubset(set(res_exp["required_skills"]))
    assert set(res_exp["preferred_skills"]) == {"AWS", "Docker"}
    assert any("1-3 years" in item for item in res_exp["experience_requirements"])

    plain_jd = "Looking for a software engineer experienced with Python, React, and PostgreSQL."
    res_plain = analyze_job_description(plain_jd, user_job_title="Software Engineer")
    assert res_plain["success"]
    assert res_plain["skills"]["classification_status"] == "unspecified"
    assert res_plain["preferred_skills"] == []


# =============================================================================
# 4. Matching Engine Tests
# =============================================================================


def test_matching_engine_math_and_edge_cases():
    jd = analyze_job_description(
        "Data Scientist\nRequired Skills: Python, Scikit-learn, SQL, Docker\nPreferred Skills: AWS"
    )
    high_text = "Skills: Python, sklearn, SQL, Docker, AWS, Streamlit\nBuilt ML models in Python."
    low_text = "Skills: Python, HTML\nBuilt static webpages."
    none_text = "Skills: Excel, Communication\nOffice coordination."

    m_high = calculate_match(analyze_resume(high_text), high_text, jd)
    m_low = calculate_match(analyze_resume(low_text), low_text, jd)
    m_none = calculate_match(analyze_resume(none_text), none_text, jd)

    assert m_high["required_skill_score"] == 100.0
    assert m_high["preferred_skill_score"] == 100.0
    assert m_high["overall_score"] == round(0.70 * 100.0 + 0.30 * m_high["text_similarity_score"], 1)
    assert m_low["required_skill_score"] == 25.0
    assert m_none["required_skill_score"] == 0.0
    assert m_high["overall_score"] > m_low["overall_score"] > m_none["overall_score"]

    # JD with only preferred skills must not divide by zero or inflate required score
    pref_only = analyze_job_description(
        "Software Trainee\nOverview: Entry-level engineering trainee program for graduates.\nPreferred Skills: Python, AWS"
    )
    assert pref_only["success"]
    m_pref = calculate_match(analyze_resume(high_text), high_text, pref_only)
    assert m_pref["success"]
    assert m_pref["required_skill_score"] is None
    assert m_pref["preferred_skill_score"] == 100.0
    assert m_pref["overall_score"] == m_pref["text_similarity_score"]

    # Empty / stopword guards
    assert calculate_text_similarity("the and of", "to in for") == 0.0
    assert not calculate_match(None, "", jd)["success"]


# =============================================================================
# 5. AI Service & Privacy Tests (Mocked Gemini)
# =============================================================================


def test_ai_service_privacy_error_handling_and_mocked_calls():
    raw = "Contact: secret@example.com | +91 9876543210 | https://linkedin.com/in/user-one"
    scrubbed = ai_service.redact_personal_identifiers(raw)
    assert "secret@example.com" not in scrubbed
    assert "9876543210" not in scrubbed
    assert "linkedin.com/in/user-one" not in scrubbed

    with patch.object(ai_service, "get_gemini_api_key", return_value=""):
        err = ai_service.improve_resume_bullet("Built a REST API in Python")
        assert not err["success"] and err["error_type"] == "missing_api_key"

    assert ai_service._classify_api_error(Exception("429 RESOURCE_EXHAUSTED"))["error_type"] == "quota_exceeded"
    assert ai_service._classify_api_error(Exception("403 API_KEY_INVALID"))["error_type"] == "invalid_api_key"
    assert ai_service._classify_api_error(Exception("503 UNAVAILABLE"))["error_type"] == "service_unavailable"

    fake_resp = SimpleNamespace(
        text=json.dumps(
            {
                "original_bullet": "Built a REST API in Python.",
                "improved_bullet": "Developed a REST API using Python.",
                "improvements_explanation": ["Stronger verb"],
            }
        )
    )

    class FakeClient:
        def __init__(self, api_key):
            self.models = SimpleNamespace(generate_content=lambda **kwargs: fake_resp)

    with patch.object(ai_service, "get_gemini_api_key", return_value="fake-key"), patch.object(
        ai_service.genai, "Client", FakeClient
    ):
        res = ai_service.improve_resume_bullet("Built a REST API in Python.")
        assert res["success"]
        assert res["data"]["improved_bullet"] == "Developed a REST API using Python."


# =============================================================================
# 6. SQLite Database Tests
# =============================================================================


def test_database_crud_and_zero_pii():
    resume_txt = "Jane Doe\njane@example.com | +91 9988776655\nSkills: Python, SQL"
    jd_txt = "Python Developer\nRequired Skills: Python, SQL, Docker"
    match_res = calculate_match(analyze_resume(resume_txt), resume_txt, analyze_job_description(jd_txt))

    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "history.db"
        assert database.init_db(db_path)["success"]

        saved = database.save_analysis(match_res, db_path=db_path)
        assert saved["success"]
        aid = saved["analysis_id"]

        conn = sqlite3.connect(str(db_path))
        dump = str(conn.execute("SELECT * FROM analyses").fetchall())
        conn.close()
        assert "jane@example.com" not in dump
        assert "9988776655" not in dump

        all_rows = database.get_all_analyses(db_path)
        assert all_rows["success"] and len(all_rows["records"]) == 1
        assert database.get_analysis_by_id(aid, db_path)["success"]
        assert database.delete_analysis(aid, db_path)["deleted"]
        assert len(database.get_all_analyses(db_path)["records"]) == 0


# =============================================================================
# 7. Streamlit App Navigation Smoke Test
# =============================================================================


def test_all_eight_pages_render_without_exceptions():
    with tempfile.TemporaryDirectory() as td:
        ui_db = Path(td) / "app_smoke.db"
        with patch("modules.database.DEFAULT_DB_PATH", ui_db), \
             patch("modules.database.init_db.__defaults__", (ui_db,)), \
             patch("modules.database.get_all_analyses.__defaults__", (ui_db,)):
            at = AppTest.from_file("app.py").run(timeout=15)
            assert not at.exception
            for page_key in (
                "dashboard",
                "resume_analyzer",
                "job_matcher",
                "skill_gap",
                "recommendations",
                "interview_prep",
                "history",
                "about",
            ):
                btn = [b for b in at.sidebar.button if b.key == f"nav_{page_key}"][0]
                btn.click().run(timeout=15)
                assert not at.exception, f"Page {page_key} raised {at.exception}"
