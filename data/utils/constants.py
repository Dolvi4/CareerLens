"""Application-wide constants, navigation definitions, and defaults for CareerLens."""

APP_TITLE = "CareerLens"
APP_SUBTITLE = "AI Resume & Job Matching Assistant"
APP_VERSION = "1.0.0"

# Navigation configuration: (Page Key, Display Label, Icon, Short Description)
NAV_PAGES = [
    ("dashboard", "Dashboard", "🏠", "Overview, workflow status, and quick actions"),
    ("resume_analyzer", "Resume Analyzer", "📄", "Upload PDF resume and view extracted profile"),
    ("job_matcher", "Job Matcher", "🎯", "Analyze job description and compute compatibility"),
    ("skill_gap", "Skill Gap Analysis", "🧩", "Compare matched vs. missing skills"),
    ("recommendations", "AI Career Recommendations", "✨", "Tailored resume tips and 4-week roadmap"),
    ("interview_prep", "Interview Preparation", "💬", "Personalized technical, project, and HR Q&A"),
    ("history", "Analysis History", "🗂️", "Saved past compatibility analyses"),
    ("about", "About CareerLens", "ℹ️", "Architecture, scoring formula, and disclaimers"),
]

# Modular scoring weights used in Phase 4 (defined centrally for transparency)
DEFAULT_SKILL_WEIGHT = 0.70
DEFAULT_TEXT_WEIGHT = 0.30

# Practical, non-fabricated career tips shown on the Dashboard
CAREER_TIPS = [
    {
        "title": "Lead Bullets With Measurable Impact",
        "body": "Start project and experience bullets with strong action verbs and include concrete outcomes (e.g., latency reduced, dataset size, accuracy gained).",
    },
    {
        "title": "Mirror Job Terminology Naturally",
        "body": "If a job description asks for 'Scikit-learn' or 'REST APIs', use those exact standard terms in your skills and project bullets where accurate.",
    },
    {
        "title": "Keep Resume Formatting ATS-Friendly",
        "body": "Use clean single-column text, standard headings (Education, Skills, Projects, Experience), and avoid embedding important text inside images.",
    },
    {
        "title": "Prioritize Core Required Skills First",
        "body": "When closing skill gaps, master high-frequency required skills before niche 'nice-to-have' tools, and reinforce them with one small hands-on project.",
    },
]

# Default session state keys initialized on app startup
DEFAULT_SESSION_STATE = {
    "current_page": "dashboard",
    "resume_uploaded": False,
    "resume_filename": None,
    "resume_file_signature": None,
    "resume_raw_text": "",
    "resume_cleaned_text": "",
    "resume_pdf_meta": None,
    "resume_error": None,
    "resume_data": None,
    "job_description": "",
    "job_title_input": "",
    "job_signature": None,
    "job_error": None,
    "job_data": None,
    "match_signature": None,
    "match_result": None,
    "ai_resume_feedback": None,
    "ai_bullet_result": None,
    "ai_skill_gap_advice": None,
    "ai_career_recommendations": None,
    "ai_roadmap": None,
    "interview_questions": None,
    "interview_variation": 1,
    "history_records": [],
    "selected_history_id": None,
    "last_saved_analysis_id": None,
    "db_initialized": False,
    "db_error": None,
}

