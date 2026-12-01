"""Job description parsing and requirement extraction module for CareerLens."""

from collections import Counter
import re
from typing import Any, Dict, List, Optional, Tuple

from modules.skill_extractor import extract_skills
from utils.text_processing import clean_extracted_pdf_text, extract_lines

MIN_JD_CHARS = 30
MIN_JD_WORDS = 6

# Flexible mapping from JD heading variants to canonical section keys
JD_SECTION_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "overview": (
        "job overview",
        "overview",
        "about the role",
        "about this role",
        "role summary",
        "job summary",
        "position summary",
        "job description",
        "role overview",
        "summary",
        "the role",
    ),
    "responsibilities": (
        "responsibilities",
        "key responsibilities",
        "core responsibilities",
        "roles and responsibilities",
        "roles & responsibilities",
        "what you will do",
        "what you'll do",
        "duties",
        "your responsibilities",
        "day to day",
        "day-to-day",
    ),
    "requirements": (
        "requirements",
        "key requirements",
        "basic qualifications",
        "minimum qualifications",
        "must have",
        "what we are looking for",
        "what we're looking for",
        "who you are",
        "eligibility",
        "candidate profile",
    ),
    "required_skills": (
        "required skills",
        "mandatory skills",
        "must-have skills",
        "must have skills",
        "technical skills",
        "core skills",
        "skills required",
        "key skills",
        "required technical skills",
    ),
    "preferred_skills": (
        "preferred skills",
        "preferred qualifications",
        "nice to have",
        "nice-to-have",
        "nice to have skills",
        "good to have",
        "bonus skills",
        "desired skills",
        "additional skills",
        "preferred",
        "plus points",
    ),
    "qualifications": (
        "qualifications",
        "educational qualifications",
        "education",
        "education & qualifications",
        "academic requirements",
        "academic qualifications",
    ),
    "experience": (
        "experience",
        "experience requirements",
        "work experience",
        "years of experience",
        "required experience",
    ),
    "about_company": (
        "about the company",
        "about us",
        "company overview",
        "our company",
        "who we are",
    ),
}

_JD_HEADING_LOOKUP: Dict[str, str] = {
    alias: section_key
    for section_key, aliases in JD_SECTION_SYNONYMS.items()
    for alias in aliases
}

_TITLE_PREFIX_PATTERN = re.compile(
    r"^(?:job\s*title|role|position|designation|title)\s*[:\-–]\s*(.+)$",
    flags=re.IGNORECASE,
)

_EXPERIENCE_PATTERN = re.compile(
    r"\b(?:\d+\s*(?:\+|to|-|–)?\s*\d*\s*\+?\s*years?(?:\s+of)?(?:\s+experience)?|"
    r"fresher|entry[\s-]level|new\s+grad|0[\s-]to[\s-]\d+\s+years)\b",
    flags=re.IGNORECASE,
)

_QUALIFICATION_PATTERN = re.compile(
    r"\b(?:b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|m\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|"
    r"b\.?\s?c\.?\s?a|m\.?\s?c\.?\s?a|ph\.?\s?d|bachelor(?:'s)?|master(?:'s)?|"
    r"degree|computer\s+science|data\s+science|information\s+technology|"
    r"mathematics|statistics|engineering)\b",
    flags=re.IGNORECASE,
)

_PREFERRED_LINE_CUES = (
    "preferred",
    "nice to have",
    "nice-to-have",
    "good to have",
    "bonus",
    "plus",
    "advantage",
    "desirable",
    "optional",
    "familiarity with",
)

_REQUIRED_LINE_CUES = (
    "required",
    "must have",
    "must-have",
    "mandatory",
    "essential",
    "proficient in",
    "strong knowledge of",
    "hands-on experience",
    "solid understanding",
)

_KEYWORD_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "of", "on", "or", "that", "the", "to", "we", "will", "with",
    "you", "your", "our", "this", "their", "they", "who", "what", "which", "into",
    "using", "used", "work", "working", "team", "teams", "role", "job", "position",
    "candidate", "looking", "seeking", "ability", "strong", "good", "excellent",
    "experience", "years", "year", "skills", "skill", "knowledge", "understanding",
    "required", "preferred", "plus", "must", "should", "can", "etc", "based",
    "build", "building", "develop", "developing", "including", "across", "within",
    "apply", "company", "responsibilities", "requirements", "qualifications",
}


def _match_jd_heading(line: str) -> Tuple[Optional[str], str]:
    """Match a line against known JD heading synonyms."""
    stripped = line.strip()
    if not stripped or len(stripped) > 90:
        return None, ""

    normalized_line = re.sub(r"^[\d.)\-*\s]+", "", stripped)

    if ":" in normalized_line:
        candidate_head, remainder = normalized_line.split(":", 1)
        clean_head = re.sub(r"[^a-zA-Z&\s'-]", "", candidate_head).strip().lower()
        clean_head = re.sub(r"\s+", " ", clean_head)
        if clean_head in _JD_HEADING_LOOKUP:
            return _JD_HEADING_LOOKUP[clean_head], remainder.strip()

    clean_standalone = re.sub(r"[^a-zA-Z&\s'-]", "", normalized_line).strip().lower()
    clean_standalone = re.sub(r"\s+", " ", clean_standalone)
    if clean_standalone in _JD_HEADING_LOOKUP and len(clean_standalone.split()) <= 5:
        return _JD_HEADING_LOOKUP[clean_standalone], ""

    return None, ""


def extract_jd_sections(cleaned_text: str) -> Dict[str, str]:
    """Segment the job description into structured sections."""
    buffers: Dict[str, List[str]] = {key: [] for key in JD_SECTION_SYNONYMS}
    current_section: Optional[str] = None

    for raw_line in cleaned_text.splitlines():
        line = raw_line.strip()
        if not line:
            if current_section and buffers[current_section]:
                buffers[current_section].append("")
            continue

        matched_key, remainder = _match_jd_heading(line)
        if matched_key:
            current_section = matched_key
            if remainder:
                buffers[current_section].append(remainder)
            continue

        if current_section:
            buffers[current_section].append(line)

    return {
        key: ("\n".join(lines).strip() if "\n".join(lines).strip() else "Not detected")
        for key, lines in buffers.items()
    }


def extract_job_title(cleaned_text: str, user_job_title: str = "") -> str:
    """Use the user-supplied job title or detect it from the top lines of the JD."""
    if user_job_title and user_job_title.strip():
        return user_job_title.strip()

    for line in extract_lines(cleaned_text)[:6]:
        prefix_match = _TITLE_PREFIX_PATTERN.match(line)
        if prefix_match:
            return prefix_match.group(1).strip()

    for line in extract_lines(cleaned_text)[:3]:
        matched_heading, _ = _match_jd_heading(line)
        if matched_heading is not None:
            continue
        words = line.split()
        if 1 <= len(words) <= 7 and not line.endswith(".") and "@" not in line and "http" not in line.lower():
            return line.strip(" :-–|")

    return "Not specified"


_BULLET_PREFIX_PATTERN = re.compile(r"^(?:[-*\u2022]+\s+|\d+[.)]\s+)")


def _strip_bullet_prefix(line: str) -> str:
    """Remove leading list bullets or numbered markers (e.g. '1. ') without stripping '1-3 years'."""
    cleaned = line.strip()
    # Strip bullet marker first, then optional numbered marker
    cleaned = re.sub(r"^[-*\u2022]+\s+", "", cleaned)
    cleaned = re.sub(r"^\d+[.)]\s+", "", cleaned)
    return cleaned.strip()


def _clean_bullet_items(section_text: str) -> List[str]:
    """Convert section text into clean bullet/sentence items."""
    if section_text == "Not detected":
        return []
    items: List[str] = []
    for line in extract_lines(section_text):
        cleaned = _strip_bullet_prefix(line)
        if cleaned and cleaned not in items:
            items.append(cleaned)
    return items


def extract_experience_requirements(cleaned_text: str, sections: Dict[str, str]) -> List[str]:
    """Extract experience statements and year ranges from JD text."""
    findings: List[str] = []

    if sections["experience"] != "Not detected":
        findings.extend(_clean_bullet_items(sections["experience"]))

    for line in extract_lines(cleaned_text):
        if _EXPERIENCE_PATTERN.search(line):
            clean_line = _strip_bullet_prefix(line)
            if clean_line and clean_line not in findings:
                findings.append(clean_line)

    return findings[:6]


def extract_qualifications(cleaned_text: str, sections: Dict[str, str]) -> List[str]:
    """Extract degree and academic qualification requirements."""
    findings: List[str] = []

    if sections["qualifications"] != "Not detected":
        findings.extend(_clean_bullet_items(sections["qualifications"]))

    for line in extract_lines(cleaned_text):
        if _QUALIFICATION_PATTERN.search(line):
            clean_line = _strip_bullet_prefix(line)
            if clean_line and clean_line not in findings:
                findings.append(clean_line)

    return findings[:6]


def classify_jd_skills(cleaned_text: str, sections: Dict[str, str]) -> Dict[str, Any]:
    """Extract skills via Phase 2 engine and classify Required vs. Preferred honestly."""
    full_skills = extract_skills(cleaned_text)
    all_tech = full_skills["technical_skills"]
    soft_skills = full_skills["soft_skills"]

    required_set: List[str] = []
    preferred_set: List[str] = []

    has_explicit_split = False

    # 1. Check explicit Preferred Skills section
    if sections["preferred_skills"] != "Not detected":
        has_explicit_split = True
        pref_extracted = extract_skills(sections["preferred_skills"])["technical_skills"]
        for sk in pref_extracted:
            if sk not in preferred_set:
                preferred_set.append(sk)

    # 2. Check explicit Required Skills / Requirements sections
    req_chunks = [
        sections[k]
        for k in ("required_skills", "requirements", "qualifications")
        if sections[k] != "Not detected"
    ]
    if req_chunks:
        has_explicit_split = True
        req_extracted = extract_skills("\n".join(req_chunks))["technical_skills"]
        for sk in req_extracted:
            if sk not in required_set:
                required_set.append(sk)

    # 3. Line-level cue scan across the full JD for inline preferred/required cues
    for line in extract_lines(cleaned_text):
        lower = line.lower()
        line_tech = extract_skills(line)["technical_skills"]
        if not line_tech:
            continue

        if any(cue in lower for cue in _PREFERRED_LINE_CUES):
            has_explicit_split = True
            for sk in line_tech:
                if sk not in preferred_set and sk not in required_set:
                    preferred_set.append(sk)
        elif any(cue in lower for cue in _REQUIRED_LINE_CUES):
            has_explicit_split = True
            for sk in line_tech:
                if sk not in required_set:
                    required_set.append(sk)
                    if sk in preferred_set:
                        preferred_set.remove(sk)

    # Ensure required skills always stay disjoint from preferred-only skills
    preferred_only = [sk for sk in preferred_set if sk not in required_set]

    if has_explicit_split:
        # Any remaining technical skills mentioned in overview/responsibilities default to required
        # if not exclusively preferred
        for sk in all_tech:
            if sk not in required_set and sk not in preferred_only:
                required_set.append(sk)

        classification_status = "explicit"
        classification_note = (
            "Classified from explicit Required/Preferred sections or wording cues in the job description."
        )
    else:
        # JD had no clear separation between required and preferred skills — be honest!
        required_set = list(all_tech)
        preferred_only = []
        classification_status = "unspecified"
        classification_note = (
            "This job description does not explicitly separate Required vs. Preferred skills. "
            "All detected technical skills are listed as inferred requirements, and Preferred skills are marked unspecified."
        )

    return {
        "all_skills": full_skills["all_skills"],
        "technical_skills": all_tech,
        "soft_skills": soft_skills,
        "categorized_skills": full_skills["categorized_skills"],
        "total_count": full_skills["total_count"],
        "required_skills": required_set,
        "preferred_skills": preferred_only,
        "classification_status": classification_status,
        "classification_note": classification_note,
    }


def extract_important_keywords(cleaned_text: str, detected_skills: List[str], top_n: int = 15) -> List[str]:
    """Extract high-signal keywords from the job description using frequency filtering."""
    keywords: List[str] = []
    seen_lower = set()

    # Include detected skills first as guaranteed domain keywords
    for skill in detected_skills:
        lower = skill.lower()
        if lower not in seen_lower:
            seen_lower.add(lower)
            keywords.append(skill)

    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9+#./-]{2,}\b", cleaned_text.lower())
    counts = Counter(
        tok.strip(".,;:/-")
        for tok in tokens
        if tok.strip(".,;:/-") not in _KEYWORD_STOPWORDS and not tok.isdigit()
    )

    for word, _ in counts.most_common(40):
        if len(keywords) >= top_n:
            break
        if word and word not in seen_lower and len(word) >= 3:
            seen_lower.add(word)
            keywords.append(word)

    return keywords[:top_n]


def generate_jd_summary(
    job_title: str,
    skills_info: Dict[str, Any],
    experience_reqs: List[str],
    qualifications: List[str],
) -> str:
    """Create a factual Python-only summary of the parsed job description."""
    parts: List[str] = []
    title_label = f"**{job_title}**" if job_title != "Not specified" else "the target role"
    parts.append(f"Analyzed job description for {title_label}.")

    tech_count = len(skills_info["technical_skills"])
    soft_count = len(skills_info["soft_skills"])
    if skills_info["total_count"] > 0:
        preview = ", ".join(skills_info["technical_skills"][:7])
        extra = f" (+{tech_count - 7} more)" if tech_count > 7 else ""
        if tech_count > 0:
            parts.append(
                f"Detected **{tech_count} technical skill(s)** ({preview}{extra}) and **{soft_count} soft skill(s)**."
            )
        else:
            parts.append(f"Detected **{soft_count} soft skill(s)** and no listed technical skills.")
    else:
        parts.append("No recognized skills from the CareerLens skill dictionary were detected.")

    if experience_reqs:
        parts.append(f"Experience cue detected: *{experience_reqs[0]}*.")
    if qualifications:
        parts.append(f"Qualification cue detected: *{qualifications[0]}*.")

    return " ".join(parts)


def analyze_job_description(jd_text: str, user_job_title: str = "") -> Dict[str, Any]:
    """Validate and parse a job description into structured Phase 3 outputs."""
    if not jd_text or not jd_text.strip():
        return {
            "success": False,
            "error_message": "Please paste a job description before clicking Analyze Job Description.",
        }

    cleaned_text = clean_extracted_pdf_text(jd_text)
    word_count = len(cleaned_text.split())
    if len(cleaned_text) < MIN_JD_CHARS or word_count < MIN_JD_WORDS:
        return {
            "success": False,
            "error_message": (
                "The job description is too short to analyze meaningfully. "
                "Please paste a complete job description (at least a few lines of skills or responsibilities)."
            ),
        }

    sections = extract_jd_sections(cleaned_text)
    job_title = extract_job_title(cleaned_text, user_job_title=user_job_title)
    skills_info = classify_jd_skills(cleaned_text, sections)
    responsibilities = _clean_bullet_items(sections["responsibilities"])
    qualifications = extract_qualifications(cleaned_text, sections)
    experience_reqs = extract_experience_requirements(cleaned_text, sections)
    keywords = extract_important_keywords(cleaned_text, skills_info["all_skills"])
    summary = generate_jd_summary(job_title, skills_info, experience_reqs, qualifications)

    return {
        "success": True,
        "error_message": None,
        "job_title": job_title,
        "cleaned_text": cleaned_text,
        "word_count": word_count,
        "summary": summary,
        "skills": skills_info,
        "required_skills": skills_info["required_skills"],
        "preferred_skills": skills_info["preferred_skills"],
        "soft_skills": skills_info["soft_skills"],
        "responsibilities": responsibilities,
        "qualifications": qualifications,
        "experience_requirements": experience_reqs,
        "keywords": keywords,
        "sections": sections,
    }
