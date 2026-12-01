"""Resume-to-Job matching engine using skill overlap and Scikit-learn TF-IDF Cosine Similarity."""

from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.constants import DEFAULT_SKILL_WEIGHT, DEFAULT_TEXT_WEIGHT
from utils.text_processing import normalize_for_matching


def _partition_skills(
    resume_skills: List[str],
    target_skills: List[str],
) -> Tuple[List[str], List[str]]:
    """Compare deduplicated resume skills against target skills case-insensitively.

    Returns (matched_skills, missing_skills) preserving canonical display names.
    """
    resume_lookup = {skill.strip().lower(): skill for skill in resume_skills if skill.strip()}
    matched: List[str] = []
    missing: List[str] = []
    seen_target = set()

    for skill in target_skills:
        clean = skill.strip()
        lower = clean.lower()
        if not clean or lower in seen_target:
            continue
        seen_target.add(lower)

        if lower in resume_lookup:
            matched.append(clean)
        else:
            missing.append(clean)

    return matched, missing


def calculate_skill_overlap(
    resume_skills: List[str],
    required_skills: List[str],
    preferred_skills: List[str],
) -> Dict[str, Any]:
    """Compute matched, missing, and additional skills without inflating required scores."""
    matched_required, missing_required = _partition_skills(resume_skills, required_skills)
    matched_preferred, missing_preferred = _partition_skills(resume_skills, preferred_skills)

    job_skill_keys = {
        s.strip().lower() for s in (required_skills + preferred_skills) if s.strip()
    }
    additional_skills: List[str] = []
    seen_extra = set()
    for skill in resume_skills:
        lower = skill.strip().lower()
        if lower and lower not in job_skill_keys and lower not in seen_extra:
            seen_extra.add(lower)
            additional_skills.append(skill)

    # Guard against division by zero when a JD has no identifiable required/preferred skills
    required_score: Optional[float] = (
        round((len(matched_required) / len(required_skills)) * 100.0, 1)
        if required_skills
        else None
    )
    preferred_score: Optional[float] = (
        round((len(matched_preferred) / len(preferred_skills)) * 100.0, 1)
        if preferred_skills
        else None
    )

    return {
        "matched_required": matched_required,
        "missing_required": missing_required,
        "matched_preferred": matched_preferred,
        "missing_preferred": missing_preferred,
        "additional_skills": additional_skills,
        "required_skill_score": required_score,
        "preferred_skill_score": preferred_score,
        "total_required": len(matched_required) + len(missing_required),
        "total_preferred": len(matched_preferred) + len(missing_preferred),
    }


def calculate_text_similarity(resume_text: str, job_text: str) -> float:
    """Calculate TF-IDF Cosine Similarity between resume and job text on a 0–100 scale.

    Returns 0.0 safely if either input is empty or contains no valid tokens.
    """
    norm_resume = normalize_for_matching(resume_text)
    norm_job = normalize_for_matching(job_text)

    if not norm_resume or not norm_job:
        return 0.0

    # Custom token pattern retains short/symbolic technical tokens like c++, c#, node.js, sql
    vectorizer = TfidfVectorizer(
        stop_words="english",
        lowercase=True,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[A-Za-z0-9][A-Za-z0-9+#._-]*\b",
    )

    try:
        tfidf_matrix = vectorizer.fit_transform([norm_resume, norm_job])
        similarity = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
    except ValueError:
        # Occurs when documents contain only English stop words or empty vocabulary
        return 0.0

    score_pct = max(0.0, min(100.0, similarity * 100.0))
    return round(score_pct, 1)


def _determine_match_band(overall_score: float) -> Tuple[str, str]:
    """Map an overall compatibility score to a descriptive readiness label."""
    if overall_score >= 75.0:
        return "Strong Alignment", "success"
    if overall_score >= 50.0:
        return "Moderate Alignment", "indigo"
    if overall_score >= 30.0:
        return "Developing Alignment", "warning"
    return "Early / Low Alignment", "neutral"


def calculate_match(
    resume_data: Optional[Dict[str, Any]],
    resume_text: str,
    job_data: Optional[Dict[str, Any]],
    skill_weight: float = DEFAULT_SKILL_WEIGHT,
    text_weight: float = DEFAULT_TEXT_WEIGHT,
) -> Dict[str, Any]:
    """Compute the full Phase 4 resume-to-job compatibility analysis.

    Formula (when required skills exist):
        Overall Match Score = (skill_weight * Required Skill Match Score)
                            + (text_weight * Text Similarity Score)
    """
    if not resume_data or not resume_text or not resume_text.strip():
        return {
            "success": False,
            "error_message": "Please upload and analyze a PDF resume first on the Resume Analyzer page.",
        }

    if not job_data or not job_data.get("cleaned_text", "").strip():
        return {
            "success": False,
            "error_message": "Please enter and analyze a job description before running the matching engine.",
        }

    # Normalize weights defensively in case custom weights are supplied
    total_w = skill_weight + text_weight
    if total_w <= 0:
        skill_weight, text_weight = DEFAULT_SKILL_WEIGHT, DEFAULT_TEXT_WEIGHT
    else:
        skill_weight = skill_weight / total_w
        text_weight = text_weight / total_w

    resume_skills = resume_data.get("all_skills", [])
    required_skills = job_data.get("required_skills", [])
    preferred_skills = job_data.get("preferred_skills", [])
    job_text = job_data.get("cleaned_text", "")

    skill_overlap = calculate_skill_overlap(resume_skills, required_skills, preferred_skills)
    text_similarity_score = calculate_text_similarity(resume_text, job_text)

    req_score = skill_overlap["required_skill_score"]
    if req_score is not None:
        weighted_skill_part = round(skill_weight * req_score, 1)
        weighted_text_part = round(text_weight * text_similarity_score, 1)
        overall_score = round(min(100.0, (skill_weight * req_score) + (text_weight * text_similarity_score)), 1)
        scoring_mode = "hybrid_weighted"
        scoring_note = (
            f"Calculated using {int(round(skill_weight * 100))}% Required Skill Match "
            f"+ {int(round(text_weight * 100))}% TF-IDF Text Similarity."
        )
    else:
        # No identifiable required skills in the JD: avoid division by zero or inflating with preferred skills
        weighted_skill_part = 0.0
        weighted_text_part = round(text_similarity_score, 1)
        overall_score = round(text_similarity_score, 1)
        scoring_mode = "text_similarity_only"
        scoring_note = (
            "No identifiable required technical skills were found in this job description. "
            "Required Skill Match is marked N/A, and Overall Score reflects TF-IDF Text Similarity only "
            "(preferred skills are shown separately and do not inflate this score)."
        )

    band_label, band_variant = _determine_match_band(overall_score)

    # Factual, non-fabricated summary
    summary_parts = [
        f"Estimated CareerLens compatibility for **{job_data.get('job_title', 'Target Role')}** is **{overall_score:.1f}%** ({band_label})."
    ]
    if req_score is not None:
        summary_parts.append(
            f"Your resume matched **{len(skill_overlap['matched_required'])} of {skill_overlap['total_required']}** "
            f"required skill(s) (**{req_score:.1f}%**) and achieved **{text_similarity_score:.1f}%** TF-IDF text similarity."
        )
    else:
        summary_parts.append(
            f"Because no explicit required skills were detected in the JD, the estimate uses TF-IDF text similarity (**{text_similarity_score:.1f}%**)."
        )
    if skill_overlap["missing_required"]:
        preview_missing = ", ".join(skill_overlap["missing_required"][:5])
        more = len(skill_overlap["missing_required"]) - 5
        suffix = f" (+{more} more)" if more > 0 else ""
        summary_parts.append(f"Key missing required skills to review: {preview_missing}{suffix}.")

    return {
        "success": True,
        "error_message": None,
        "job_title": job_data.get("job_title", "Not specified"),
        "overall_score": overall_score,
        "required_skill_score": req_score,
        "preferred_skill_score": skill_overlap["preferred_skill_score"],
        "text_similarity_score": text_similarity_score,
        "skill_weight": skill_weight,
        "text_weight": text_weight,
        "weighted_skill_part": weighted_skill_part,
        "weighted_text_part": weighted_text_part,
        "scoring_mode": scoring_mode,
        "scoring_note": scoring_note,
        "band_label": band_label,
        "band_variant": band_variant,
        "matched_required_skills": skill_overlap["matched_required"],
        "missing_required_skills": skill_overlap["missing_required"],
        "matched_preferred_skills": skill_overlap["matched_preferred"],
        "missing_preferred_skills": skill_overlap["missing_preferred"],
        "additional_resume_skills": skill_overlap["additional_skills"],
        "total_required_skills": skill_overlap["total_required"],
        "total_preferred_skills": skill_overlap["total_preferred"],
        "summary": " ".join(summary_parts),
    }

