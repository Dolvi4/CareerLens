"""Resume parsing module: contact details, education, sections, completeness, and summary."""

import re
from typing import Any, Dict, List, Optional, Tuple

from modules.skill_extractor import extract_skills
from utils.text_processing import extract_lines

# Email, phone, LinkedIn, GitHub, and generic URL patterns
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}(?!\d)"
)
LINKEDIN_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+/?",
    flags=re.IGNORECASE,
)
GITHUB_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?",
    flags=re.IGNORECASE,
)
URL_PATTERN = re.compile(r"https?://[^\s<>()\"']+", flags=re.IGNORECASE)

# Degree and institution indicators for Education extraction
DEGREE_PATTERN = re.compile(
    r"\b(?:"
    r"b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|m\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|"
    r"b\.?\s?c\.?\s?a|m\.?\s?c\.?\s?a|b\.?\s?b\.?\s?a|m\.?\s?b\.?\s?a|ph\.?\s?d|"
    r"bachelor(?:'s)?(?:\s+of\s+[a-z\s]+)?|master(?:'s)?(?:\s+of\s+[a-z\s]+)?|"
    r"associate\s+degree|diploma|high\s+school|secondary\s+school"
    r")\b",
    flags=re.IGNORECASE,
)
INSTITUTION_KEYWORDS = (
    "university",
    "institute",
    "college",
    "school",
    "academy",
    "polytechnic",
    "iit",
    "nit",
    "iiit",
    "bits",
    "vit",
)
YEAR_PATTERN = re.compile(r"\b(?:19|20)\d{2}\b")

# Words that should never be mistaken for a candidate's name
_NON_NAME_WORDS = {
    "resume",
    "curriculum",
    "vitae",
    "cv",
    "profile",
    "summary",
    "objective",
    "education",
    "experience",
    "skills",
    "projects",
    "contact",
    "email",
    "phone",
    "mobile",
    "address",
    "linkedin",
    "github",
    "portfolio",
}

# Flexible mapping from normalized heading variants to canonical section keys
SECTION_HEADING_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "career summary",
        "profile",
        "personal profile",
        "objective",
        "career objective",
        "about me",
        "about",
        "executive summary",
    ),
    "education": (
        "education",
        "educational background",
        "academic background",
        "academic qualification",
        "academic qualifications",
        "qualifications",
        "educational details",
        "academics",
        "education & qualifications",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "key skills",
        "skills & competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
        "skills and tools",
        "relevant skills",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "internship",
        "internships",
        "experience & internships",
        "internships & experience",
        "industrial training",
    ),
    "projects": (
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "notable projects",
        "project experience",
        "technical projects",
        "selected projects",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses & certifications",
        "courses & certifications",
        "certifications & courses",
        "training & certifications",
        "professional certifications",
    ),
    "achievements": (
        "achievements",
        "honors & awards",
        "awards & achievements",
        "accomplishments",
        "awards",
        "honors",
        "scholarships",
    ),
    "extracurricular": (
        "extracurricular activities",
        "extracurricular",
        "co-curricular activities",
        "co-curricular",
        "activities",
        "leadership & activities",
        "volunteering",
        "volunteer experience",
        "positions of responsibility",
    ),
}

# Build reverse lookup for fast heading matching
_HEADING_LOOKUP: Dict[str, str] = {
    alias: section_key
    for section_key, aliases in SECTION_HEADING_SYNONYMS.items()
    for alias in aliases
}


def _detect_candidate_name(text: str) -> str:
    """Heuristically detect candidate name from the top lines of the resume."""
    lines = extract_lines(text)[:6]
    for line in lines:
        lower = line.lower()
        # Skip lines that look like contact details, URLs, headings, or long sentences
        if (
            "@" in line
            or "http" in lower
            or "linkedin" in lower
            or "github" in lower
            or any(char.isdigit() for char in line)
        ):
            continue

        # Remove common decorative separators and check word count
        cleaned = re.sub(r"[^A-Za-z.\s'-]", " ", line).strip()
        words = [w for w in cleaned.split() if w]
        if not (2 <= len(words) <= 4):
            continue

        if any(w.lower().strip(".") in _NON_NAME_WORDS for w in words):
            continue

        # Ensure words look like name tokens (mostly alphabetic, reasonably short)
        if all(1 <= len(w) <= 20 for w in words):
            return " ".join(words)

    return "Not detected"


def extract_personal_info(text: str) -> Dict[str, str]:
    """Extract personal contact details and links using regex and top-line heuristics."""
    email_match = EMAIL_PATTERN.search(text)
    email = email_match.group(0) if email_match else "Not detected"

    phone = "Not detected"
    for match in PHONE_PATTERN.finditer(text):
        digits_only = re.sub(r"\D", "", match.group(0))
        # Valid phone numbers generally have 10 to 13 digits; avoids matching year ranges
        if 10 <= len(digits_only) <= 13:
            phone = match.group(0).strip()
            break

    linkedin_match = LINKEDIN_PATTERN.search(text)
    linkedin = linkedin_match.group(0).rstrip("/") if linkedin_match else "Not detected"

    github_match = GITHUB_PATTERN.search(text)
    github = github_match.group(0).rstrip("/") if github_match else "Not detected"

    portfolio = "Not detected"
    for url_match in URL_PATTERN.finditer(text):
        url = url_match.group(0).rstrip(".,;)")
        lower_url = url.lower()
        if "linkedin.com" in lower_url or "github.com" in lower_url:
            continue
        portfolio = url
        break

    name = _detect_candidate_name(text)

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
    }


def _match_section_heading(line: str) -> Tuple[Optional[str], str]:
    """Check if a line starts with or equals a known section heading.

    Returns (section_key, inline_remainder) or (None, "").
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 90:
        return None, ""

    # Strip leading numbering or bullet characters like "1.", "-", "*"
    normalized_line = re.sub(r"^[\d.)\-*\s]+", "", stripped)

    # Case 1: Inline colon format, e.g. "Technical Skills: Python, SQL, Docker"
    if ":" in normalized_line:
        candidate_head, remainder = normalized_line.split(":", 1)
        clean_head = re.sub(r"[^a-zA-Z&\s-]", "", candidate_head).strip().lower()
        clean_head = re.sub(r"\s+", " ", clean_head)
        if clean_head in _HEADING_LOOKUP:
            return _HEADING_LOOKUP[clean_head], remainder.strip()

    # Case 2: Standalone heading line (optionally surrounded by dashes/underscores)
    clean_standalone = re.sub(r"[^a-zA-Z&\s-]", "", normalized_line).strip().lower()
    clean_standalone = re.sub(r"\s+", " ", clean_standalone)
    if clean_standalone in _HEADING_LOOKUP and len(clean_standalone.split()) <= 5:
        return _HEADING_LOOKUP[clean_standalone], ""

    return None, ""


def extract_sections(text: str) -> Dict[str, str]:
    """Segment resume text into common logical sections using flexible heading matching."""
    sections_buffer: Dict[str, List[str]] = {key: [] for key in SECTION_HEADING_SYNONYMS}
    current_section: Optional[str] = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if current_section and sections_buffer[current_section]:
                sections_buffer[current_section].append("")
            continue

        matched_key, remainder = _match_section_heading(line)
        if matched_key:
            current_section = matched_key
            if remainder:
                sections_buffer[current_section].append(remainder)
            continue

        if current_section:
            sections_buffer[current_section].append(line)

    result: Dict[str, str] = {}
    for key, lines in sections_buffer.items():
        content = "\n".join(lines).strip()
        result[key] = content if content else "Not detected"

    return result


def extract_education_details(education_text: str, full_text: str) -> Dict[str, Any]:
    """Extract structured education fields (degrees, institutions, years) from detected text."""
    source_text = education_text if education_text != "Not detected" else full_text
    lines = extract_lines(source_text)

    degrees: List[str] = []
    institutions: List[str] = []
    years: List[str] = []

    for line in lines:
        if DEGREE_PATTERN.search(line) and line not in degrees:
            degrees.append(line)

        lower_line = line.lower()
        if any(keyword in lower_line for keyword in INSTITUTION_KEYWORDS) and line not in institutions:
            institutions.append(line)

        if education_text != "Not detected" or DEGREE_PATTERN.search(line) or any(
            kw in lower_line for kw in INSTITUTION_KEYWORDS
        ):
            for year in YEAR_PATTERN.findall(line):
                if year not in years:
                    years.append(year)

    return {
        "detected": education_text != "Not detected" or bool(degrees or institutions),
        "degrees": degrees[:4],
        "institutions": institutions[:4],
        "years": sorted(years),
        "raw_section": education_text,
    }


def evaluate_completeness(
    personal_info: Dict[str, str],
    sections: Dict[str, str],
    skills_result: Dict[str, Any],
) -> Dict[str, Any]:
    """Check presence of essential resume sections and provide honest improvement hints."""
    checks = [
        {
            "label": "Contact Information (Email / Phone)",
            "present": personal_info["email"] != "Not detected" or personal_info["phone"] != "Not detected",
            "tip": "Add a professional email address and reachable phone number at the top.",
        },
        {
            "label": "Professional Links (LinkedIn / GitHub)",
            "present": personal_info["linkedin"] != "Not detected" or personal_info["github"] != "Not detected",
            "tip": "Include your LinkedIn or GitHub profile link so recruiters can verify your projects.",
        },
        {
            "label": "Summary / Profile",
            "present": sections["summary"] != "Not detected",
            "tip": "Consider adding a concise 2–3 line summary highlighting your focus area and core stack.",
        },
        {
            "label": "Education",
            "present": sections["education"] != "Not detected",
            "tip": "Include your degree, institution name, and expected or completed graduation year.",
        },
        {
            "label": "Technical Skills",
            "present": len(skills_result["technical_skills"]) > 0,
            "tip": "List core technical skills clearly using standard names (e.g., Python, SQL, Scikit-learn).",
        },
        {
            "label": "Projects",
            "present": sections["projects"] != "Not detected",
            "tip": "Add 2–3 relevant projects with tools used and measurable outcomes.",
        },
        {
            "label": "Experience / Internships",
            "present": sections["experience"] != "Not detected",
            "tip": "If you have internship, freelance, or lab experience, highlight it under an Experience section.",
        },
        {
            "label": "Certifications",
            "present": sections["certifications"] != "Not detected",
            "tip": "Add verified technical certifications or relevant coursework if available.",
        },
    ]

    completed_count = sum(1 for item in checks if item["present"])
    score_pct = round((completed_count / len(checks)) * 100)
    suggestions = [item["tip"] for item in checks if not item["present"]]

    return {
        "checks": checks,
        "completed_count": completed_count,
        "total_checks": len(checks),
        "completeness_pct": score_pct,
        "suggestions": suggestions,
    }


def generate_resume_summary(
    personal_info: Dict[str, str],
    education_details: Dict[str, Any],
    sections: Dict[str, str],
    skills_result: Dict[str, Any],
) -> str:
    """Build a factual Python-only summary strictly from extracted resume content."""
    parts: List[str] = []

    name = personal_info.get("name", "Not detected")
    subject = f"Candidate **{name}**" if name != "Not detected" else "The uploaded resume"

    if education_details["degrees"]:
        degree_str = education_details["degrees"][0]
        parts.append(f"{subject} reflects an educational background including **{degree_str}**.")
    elif education_details["institutions"]:
        parts.append(f"{subject} mentions education at **{education_details['institutions'][0]}**.")
    else:
        parts.append(f"{subject} was parsed successfully.")

    tech_skills = skills_result.get("technical_skills", [])
    categorized = skills_result.get("categorized_skills", {})
    top_categories = [cat for cat in categorized.keys() if cat != "Soft Skills"][:3]

    if tech_skills:
        preview_skills = ", ".join(tech_skills[:8])
        more_count = len(tech_skills) - 8
        suffix = f" (+{more_count} more)" if more_count > 0 else ""
        parts.append(
            f"Detected **{len(tech_skills)} technical skill(s)** including {preview_skills}{suffix}."
        )
        if top_categories:
            parts.append(f"Primary technical focus areas include **{', '.join(top_categories)}**.")
    else:
        parts.append("No recognized skills from the CareerLens skill dictionary were detected in the text.")

    detected_highlights: List[str] = []
    if sections.get("projects") != "Not detected":
        detected_highlights.append("projects")
    if sections.get("experience") != "Not detected":
        detected_highlights.append("work/internship experience")
    if sections.get("certifications") != "Not detected":
        detected_highlights.append("certifications")

    if detected_highlights:
        parts.append(f"The resume includes dedicated sections for {', '.join(detected_highlights)}.")

    return " ".join(parts)


def analyze_resume(cleaned_text: str) -> Dict[str, Any]:
    """Run the full Phase 2 resume analysis pipeline on cleaned resume text."""
    personal_info = extract_personal_info(cleaned_text)
    sections = extract_sections(cleaned_text)
    skills_result = extract_skills(cleaned_text)
    education_details = extract_education_details(sections["education"], cleaned_text)
    completeness = evaluate_completeness(personal_info, sections, skills_result)
    summary = generate_resume_summary(personal_info, education_details, sections, skills_result)

    return {
        "personal_info": personal_info,
        "sections": sections,
        "education_details": education_details,
        "skills": skills_result,
        "all_skills": skills_result["all_skills"],
        "completeness": completeness,
        "summary": summary,
    }

