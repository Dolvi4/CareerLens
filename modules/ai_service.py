"""Google Gemini API service and privacy-safe prompt engineering for CareerLens."""

import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from dotenv import dotenv_values, load_dotenv

try:
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types
except ImportError:  # Graceful fallback if SDK is unavailable
    genai = None
    genai_errors = None
    types = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
FALLBACK_GEMINI_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
)

_PLACEHOLDER_KEYS = {
    "",
    "your_google_gemini_api_key_here",
    "your_gemini_api_key_here",
    "your_api_key_here",
    "replace_me",
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}(?!\d)"
)
_PROFILE_URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in|github\.com)/[A-Za-z0-9_.-]+/?",
    flags=re.IGNORECASE,
)

_GROUNDED_SYSTEM_INSTRUCTION = (
    "You are CareerLens, an honest, practical AI career assistant for students and job seekers. "
    "Follow these strict rules:\n"
    "1. Base every insight strictly on the provided resume context, job description, and match results.\n"
    "2. NEVER invent or fabricate candidate experience, projects, certifications, degrees, numbers, "
    "metrics, percentages, or achievements that were not provided.\n"
    "3. If information is missing or insufficient, state that honestly and focus on actionable guidance.\n"
    "4. Return valid JSON matching the exact schema requested, with concise, student-friendly prose."
)


def _is_valid_key_value(value: Optional[str]) -> bool:
    """Return True if a candidate key string is non-empty and not a placeholder."""
    if not value:
        return False
    cleaned = str(value).strip()
    return bool(cleaned) and cleaned.lower() not in _PLACEHOLDER_KEYS


def load_project_env() -> None:
    """Load environment variables from the project root .env file safely.

    Reads the explicit project-root .env path so it works regardless of the
    current working directory or which module calls the AI service.
    """
    if ENV_FILE.exists():
        # Populate unset environment variables from .env
        load_dotenv(dotenv_path=ENV_FILE, override=False)
        # If .env was updated with a real GEMINI_API_KEY while the app is running,
        # sync that valid key into os.environ immediately.
        file_vars = dotenv_values(ENV_FILE)
        file_key = (file_vars.get("GEMINI_API_KEY") or "").strip()
        if _is_valid_key_value(file_key):
            os.environ["GEMINI_API_KEY"] = file_key


def get_gemini_api_key() -> str:
    """Retrieve GEMINI_API_KEY from project-root .env, environment, or Streamlit secrets."""
    load_project_env()

    env_val = (os.getenv("GEMINI_API_KEY") or "").strip()
    if _is_valid_key_value(env_val):
        return env_val

    # Optional Streamlit Community Cloud / .streamlit/secrets.toml fallback
    try:
        import streamlit as st

        if "GEMINI_API_KEY" in st.secrets:
            sec_val = str(st.secrets["GEMINI_API_KEY"]).strip()
            if _is_valid_key_value(sec_val):
                return sec_val
    except Exception:
        pass

    return ""


def is_gemini_configured() -> bool:
    """Return True if a valid non-placeholder GEMINI_API_KEY and SDK are available."""
    return bool(get_gemini_api_key()) and genai is not None


def redact_personal_identifiers(text: str) -> str:
    """Remove emails, phone numbers, and personal profile URLs before sending text to Gemini."""
    if not text:
        return ""
    scrubbed = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    scrubbed = _PROFILE_URL_RE.sub("[PROFILE_REDACTED]", scrubbed)

    def _mask_phone(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "[PHONE_REDACTED]" if 10 <= len(digits) <= 13 else match.group(0)

    return _PHONE_RE.sub(_mask_phone, scrubbed)


def _build_safe_resume_context(resume_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build an anonymized resume summary dictionary excluding PII."""
    sections = resume_data.get("sections", {})
    edu = resume_data.get("education_details", {})
    skills = resume_data.get("skills", {})

    return {
        "education_degrees": edu.get("degrees", []),
        "education_years": edu.get("years", []),
        "technical_skills": skills.get("technical_skills", []),
        "soft_skills": skills.get("soft_skills", []),
        "profile_summary": redact_personal_identifiers(sections.get("summary", "Not detected"))[:800],
        "projects": redact_personal_identifiers(sections.get("projects", "Not detected"))[:1800],
        "experience": redact_personal_identifiers(sections.get("experience", "Not detected"))[:1500],
        "certifications": redact_personal_identifiers(sections.get("certifications", "Not detected"))[:800],
        "achievements": redact_personal_identifiers(sections.get("achievements", "Not detected"))[:600],
    }


def _build_safe_job_context(job_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Extract only relevant job requirements without extra noise."""
    if not job_data:
        return {}
    return {
        "job_title": job_data.get("job_title", "Not specified"),
        "required_skills": job_data.get("required_skills", []),
        "preferred_skills": job_data.get("preferred_skills", []),
        "soft_skills": job_data.get("soft_skills", []),
        "responsibilities": job_data.get("responsibilities", [])[:8],
        "qualifications": job_data.get("qualifications", [])[:5],
        "experience_requirements": job_data.get("experience_requirements", [])[:4],
    }


def _build_safe_match_context(match_result: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Extract compatibility scores and skill gaps for Gemini prompts."""
    if not match_result:
        return {}
    return {
        "overall_score": match_result.get("overall_score"),
        "required_skill_score": match_result.get("required_skill_score"),
        "preferred_skill_score": match_result.get("preferred_skill_score"),
        "text_similarity_score": match_result.get("text_similarity_score"),
        "matched_required_skills": match_result.get("matched_required_skills", []),
        "missing_required_skills": match_result.get("missing_required_skills", []),
        "matched_preferred_skills": match_result.get("matched_preferred_skills", []),
        "missing_preferred_skills": match_result.get("missing_preferred_skills", []),
        "additional_resume_skills": match_result.get("additional_resume_skills", []),
    }


def _parse_json_response(raw_text: str) -> Dict[str, Any]:
    """Parse JSON from Gemini output, stripping markdown code fences if present."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _classify_api_error(exc: Exception) -> Dict[str, Any]:
    """Map Gemini SDK / network exceptions to clear, user-friendly error messages."""
    msg = str(exc)
    lower = msg.lower()

    if "429" in lower or "quota" in lower or "rate limit" in lower or "resource_exhausted" in lower:
        return {
            "success": False,
            "error_type": "quota_exceeded",
            "error_message": (
                "Gemini API quota or rate limit was reached. Please wait a minute and try again, "
                "or check your Google AI Studio usage limits."
            ),
        }

    if any(
        tok in lower
        for tok in ("401", "403", "api key", "api_key_invalid", "permission", "unauthenticated")
    ):
        return {
            "success": False,
            "error_type": "invalid_api_key",
            "error_message": (
                "Authentication with Gemini failed. Please verify that your `GEMINI_API_KEY` in `.env` "
                "(or Streamlit secrets) is valid and active."
            ),
        }

    if any(tok in lower for tok in ("503", "unavailable", "high demand", "overloaded")):
        return {
            "success": False,
            "error_type": "service_unavailable",
            "error_message": (
                "Google Gemini is temporarily experiencing high demand. Please wait a few seconds and retry."
            ),
        }

    if any(tok in lower for tok in ("timeout", "connection", "network", "dns", "unreachable", "ssl")):
        return {
            "success": False,
            "error_type": "network_error",
            "error_message": (
                "Unable to reach the Google Gemini API due to a network or timeout issue. "
                "Please check your internet connection and retry."
            ),
        }

    return {
        "success": False,
        "error_type": "api_error",
        "error_message": "Gemini could not complete this request right now. Please try again shortly.",
    }


def _call_gemini_json(prompt: str, temperature: float = 0.35) -> Dict[str, Any]:
    """Execute a structured JSON request against Google Gemini with safe error handling."""
    if genai is None or types is None:
        return {
            "success": False,
            "error_type": "sdk_missing",
            "error_message": (
                "The `google-genai` package is not installed. Run `pip install google-genai` in your project environment."
            ),
        }

    api_key = get_gemini_api_key()
    if not api_key:
        return {
            "success": False,
            "error_type": "missing_api_key",
            "error_message": (
                "No Gemini API key was found. Add `GEMINI_API_KEY=your_key` to your `.env` file "
                "(or Streamlit secrets) and restart or retry."
            ),
        }

    try:
        client = genai.Client(api_key=api_key)
        response = None
        last_exc: Optional[Exception] = None

        for model_name in FALLBACK_GEMINI_MODELS:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=_GROUNDED_SYSTEM_INSTRUCTION,
                        response_mime_type="application/json",
                        temperature=temperature,
                    ),
                )
                break
            except Exception as model_exc:
                last_exc = model_exc
                err_lower = str(model_exc).lower()
                # Retry with next available Flash model only on temporary 503 overload or 404 model retirement
                if any(tok in err_lower for tok in ("503", "unavailable", "high demand", "404", "not_found")):
                    continue
                raise

        if response is None and last_exc is not None:
            raise last_exc

        raw_text = getattr(response, "text", None) or ""
        if not raw_text.strip():
            return {
                "success": False,
                "error_type": "empty_response",
                "error_message": "Gemini returned an empty response. Please try generating again.",
            }

        parsed = _parse_json_response(raw_text)
        if not isinstance(parsed, dict):
            return {
                "success": False,
                "error_type": "invalid_format",
                "error_message": "Gemini returned an unexpected format. Please try again.",
            }

        return {"success": True, "data": parsed, "error_type": None, "error_message": None}

    except json.JSONDecodeError:
        return {
            "success": False,
            "error_type": "parse_error",
            "error_message": "Received an unreadable response format from Gemini. Please try generating again.",
        }
    except Exception as exc:
        return _classify_api_error(exc)


# =============================================================================
# Public AI Feature Functions
# =============================================================================


def generate_resume_feedback(
    resume_data: Optional[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]] = None,
    match_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate structured, non-fabricated resume improvement feedback."""
    if not resume_data:
        return {
            "success": False,
            "error_type": "missing_context",
            "error_message": "Please upload and analyze a PDF resume on the Resume Analyzer page first.",
        }

    context = {
        "resume": _build_safe_resume_context(resume_data),
        "target_job": _build_safe_job_context(job_data),
        "match_summary": _build_safe_match_context(match_result),
    }

    prompt = (
        "Analyze the candidate's anonymized resume context and (if provided) target job context.\n"
        "Return a JSON object with these exact keys (each an array of 2–4 concise, specific strings):\n"
        "- strengths: concrete strengths observed in the resume\n"
        "- weaknesses: clear gaps or weak areas observed\n"
        "- summary_suggestions: how to strengthen the resume summary/profile\n"
        "- project_suggestions: how to clarify project/experience descriptions without inventing facts\n"
        "- skills_presentation_tips: how to group or highlight existing technical skills\n"
        "- keyword_optimization: missing or under-emphasized relevant job keywords\n"
        "- job_specific_advice: tailored advice connecting the resume to the target role (or general clarity advice if no JD)\n\n"
        f"CONTEXT:\n{json.dumps(context, indent=2)}"
    )
    return _call_gemini_json(prompt, temperature=0.3)


def improve_resume_bullet(
    original_bullet: str,
    job_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Rewrite a single resume bullet for clarity and action verbs without inventing metrics."""
    clean_bullet = (original_bullet or "").strip()
    if len(clean_bullet) < 8:
        return {
            "success": False,
            "error_type": "invalid_input",
            "error_message": "Please enter a complete resume bullet point (at least a short sentence) to improve.",
        }

    safe_bullet = redact_personal_identifiers(clean_bullet)
    job_ctx = _build_safe_job_context(job_data)

    prompt = (
        "Improve the following resume bullet point for clarity, strong action verbs, structure, and professional tone.\n"
        "If target job context is provided, align phrasing naturally where truthful.\n"
        "CRITICAL: Preserve the exact original facts. NEVER invent numbers, percentages, dataset sizes, users, or achievements.\n"
        "Return a JSON object with these exact keys:\n"
        "- original_bullet: string\n"
        "- improved_bullet: string\n"
        "- improvements_explanation: array of 2–4 short strings explaining what changed and why\n\n"
        f"ORIGINAL BULLET:\n{safe_bullet}\n\n"
        f"TARGET JOB CONTEXT (optional):\n{json.dumps(job_ctx, indent=2)}"
    )
    res = _call_gemini_json(prompt, temperature=0.3)
    if res["success"]:
        res["data"].setdefault("original_bullet", clean_bullet)
    return res


def generate_skill_gap_recommendations(
    resume_data: Optional[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]],
    match_result: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate prioritized learning advice tailored to actual missing skills."""
    if not resume_data or not job_data or not match_result:
        return {
            "success": False,
            "error_type": "missing_context",
            "error_message": "Please analyze your resume, analyze a job description, and compute a match score first.",
        }

    missing_req = match_result.get("missing_required_skills", [])
    missing_pref = match_result.get("missing_preferred_skills", [])
    if not missing_req and not missing_pref:
        return {
            "success": False,
            "error_type": "no_skill_gaps",
            "error_message": "No missing required or preferred skills were detected for this job match!",
        }

    context = {
        "job_title": job_data.get("job_title", "Target Role"),
        "existing_skills": resume_data.get("all_skills", []),
        "missing_required_skills": missing_req,
        "missing_preferred_skills": missing_pref,
        "responsibilities": job_data.get("responsibilities", [])[:6],
    }

    prompt = (
        "Prioritize the candidate's actual missing skills for the target job role.\n"
        "Cover missing required skills first (High priority), followed by missing preferred skills (Medium priority).\n"
        "Return a JSON object with key `recommendations`, an array of objects (up to 6 skills), each with:\n"
        "- skill_name: string (must come directly from missing_required_skills or missing_preferred_skills)\n"
        "- priority: 'High' or 'Medium'\n"
        "- learning_order: integer starting at 1\n"
        "- why_it_matters: 1–2 sentences specific to the target job\n"
        "- topics_to_cover: array of 3–4 concrete learning topics\n"
        "- how_to_practice: 1–2 sentences of practical exercises\n"
        "- mini_project: short idea for a small portfolio project demonstrating this skill\n\n"
        f"CONTEXT:\n{json.dumps(context, indent=2)}"
    )
    return _call_gemini_json(prompt, temperature=0.35)


def generate_career_recommendations(
    resume_data: Optional[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]],
    match_result: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate personalized career preparation advice connected to the user's match results."""
    if not resume_data or not job_data or not match_result:
        return {
            "success": False,
            "error_type": "missing_context",
            "error_message": "Please complete Resume Analysis, JD Analysis, and Compute Match Score first.",
        }

    context = {
        "resume": _build_safe_resume_context(resume_data),
        "target_job": _build_safe_job_context(job_data),
        "match_results": _build_safe_match_context(match_result),
    }

    prompt = (
        "Provide personalized, practical career recommendations for this student/job seeker targeting this specific role.\n"
        "Connect every point directly to their matched skills, missing skills, projects, and compatibility score.\n"
        "Return a JSON object with these exact keys:\n"
        "- relevant_strengths: array of 2–4 strings highlighting strengths relevant to this role\n"
        "- skills_to_prioritize: array of 2–5 strings explaining which missing skills to tackle first and why\n"
        "- project_ideas: array of 2–3 objects, each with {title, description, skills_covered (array)}\n"
        "- portfolio_suggestions: array of 2–3 strings on GitHub/project presentation improvements\n"
        "- career_preparation_advice: array of 3–4 actionable preparation tips\n\n"
        f"CONTEXT:\n{json.dumps(context, indent=2)}"
    )
    return _call_gemini_json(prompt, temperature=0.4)


def generate_learning_roadmap(
    resume_data: Optional[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]],
    match_result: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate a personalized 4-week learning roadmap targeting actual skill gaps."""
    if not resume_data or not job_data or not match_result:
        return {
            "success": False,
            "error_type": "missing_context",
            "error_message": "Please complete Resume Analysis, JD Analysis, and Compute Match Score first.",
        }

    context = {
        "job_title": job_data.get("job_title", "Target Role"),
        "existing_skills": resume_data.get("all_skills", []),
        "missing_required_skills": match_result.get("missing_required_skills", []),
        "missing_preferred_skills": match_result.get("missing_preferred_skills", []),
        "matched_required_skills": match_result.get("matched_required_skills", []),
    }

    prompt = (
        "Create a realistic, student-friendly 4-week learning roadmap tailored strictly to the candidate's actual "
        "missing skills for the target job (or deepening core job skills if few gaps remain).\n"
        "Return a JSON object with key `weeks`, an array of exactly 4 objects in order:\n"
        "1. Week 1 – Fundamentals\n"
        "2. Week 2 – Core Skills\n"
        "3. Week 3 – Implementation\n"
        "4. Week 4 – Project and Revision\n"
        "Each week object must contain:\n"
        "- week_label: exact label above (e.g. 'Week 1 – Fundamentals')\n"
        "- focus_skills: array of specific skills covered that week\n"
        "- learning_topics: array of 3–4 concrete topics\n"
        "- tasks: array of 2–3 study tasks\n"
        "- practical_exercises: array of 2–3 hands-on exercises (Week 4 should include building/polishing a mini-project & interview revision)\n"
        "- expected_outcome: concise 1–2 sentence outcome\n\n"
        f"CONTEXT:\n{json.dumps(context, indent=2)}"
    )
    return _call_gemini_json(prompt, temperature=0.35)


def generate_interview_questions(
    resume_data: Optional[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]],
    match_result: Optional[Dict[str, Any]] = None,
    focus_level: str = "Balanced (Entry / Intern / Fresher)",
    variation_seed: int = 1,
) -> Dict[str, Any]:
    """Generate categorized interview questions and answer guidance grounded in resume & JD."""
    if not resume_data or not job_data:
        return {
            "success": False,
            "error_type": "missing_context",
            "error_message": "Please analyze both your PDF resume and a target job description first.",
        }

    context = {
        "focus_level": focus_level,
        "variation_seed": variation_seed,
        "resume": _build_safe_resume_context(resume_data),
        "target_job": _build_safe_job_context(job_data),
        "match_gaps": _build_safe_match_context(match_result),
    }

    prompt = (
        "Generate a personalized interview preparation question set grounded in the candidate's actual resume "
        "projects/skills and the target job description.\n"
        "Use variation_seed to produce fresh, distinct questions whenever a new set is requested.\n"
        "Return a JSON object with these 4 keys (each an array of 3–4 question objects):\n"
        "- technical_questions: questions on technologies/skills required by the job\n"
        "- project_questions: questions referencing actual projects or experience in the resume (if none detected, note this and ask about core coursework/practical builds)\n"
        "- hr_questions: behavioral and communication questions relevant to the role\n"
        "- skill_gap_questions: questions addressing missing required/preferred skills honestly\n\n"
        "Each question object must have:\n"
        "- question: string\n"
        "- difficulty: 'Easy', 'Medium', or 'Hard'\n"
        "- interviewer_expects: 1–2 sentences\n"
        "- answer_structure: concise guidance (e.g., STAR or step-by-step technical structure)\n"
        "- key_concepts: array of 2–4 concepts/keywords to include\n\n"
        f"CONTEXT:\n{json.dumps(context, indent=2)}"
    )
    return _call_gemini_json(prompt, temperature=0.55)

