"""Dictionary-based, alias-aware skill extraction engine for CareerLens."""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Pattern, Tuple

from utils.text_processing import normalize_for_matching

DEFAULT_SKILLS_PATH = Path(__file__).resolve().parent.parent / "data" / "skills_dictionary.json"

# Single-character or ambiguous short tokens that require strict case matching
_STRICT_CASE_TOKENS = {"r", "go", "c"}


@lru_cache(maxsize=4)
def load_skills_dictionary(dict_path: str = str(DEFAULT_SKILLS_PATH)) -> Dict[str, List[Dict[str, Any]]]:
    """Load and cache the categorized skills dictionary from JSON."""
    path = Path(dict_path)
    if not path.exists():
        raise FileNotFoundError(f"Skills dictionary not found at {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _compile_term_pattern(term: str) -> Tuple[Pattern[str], bool]:
    """Compile a boundary-aware regex for a skill name or alias.

    Returns (compiled_pattern, requires_original_case).
    """
    cleaned_term = term.strip()
    escaped = re.escape(cleaned_term)

    if cleaned_term.lower() in _STRICT_CASE_TOKENS:
        # Match exact capitalized token (e.g. 'R', 'Go', 'C') with strict boundaries
        # so common prose words ('or', 'go', 'c' inside CSS/C++) do not match.
        canonical_token = "Go" if cleaned_term.lower() == "go" else cleaned_term.upper()
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_+#./-]){re.escape(canonical_token)}(?![A-Za-z0-9_+#./-])"
        )
        return pattern, True

    # General boundary-aware pattern: works for symbols like C++, C#, Node.js, CI/CD
    # while preventing partial matches (e.g., 'git' inside 'github', 'java' inside 'javascript').
    pattern = re.compile(
        rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_+#])",
        flags=re.IGNORECASE,
    )
    return pattern, False


@lru_cache(maxsize=4)
def _build_compiled_index(
    dict_path: str = str(DEFAULT_SKILLS_PATH),
) -> List[Tuple[str, str, List[Tuple[str, Pattern[str], bool]]]]:
    """Precompile regex matchers for every skill and its aliases."""
    skills_dict = load_skills_dictionary(dict_path)
    compiled_entries: List[Tuple[str, str, List[Tuple[str, Pattern[str], bool]]]] = []

    for category, items in skills_dict.items():
        for entry in items:
            canonical_name = entry["name"]
            raw_terms = [canonical_name] + entry.get("aliases", [])
            # Deduplicate aliases case-insensitively and check longer phrases first
            unique_terms = list(dict.fromkeys(t.strip() for t in raw_terms if t.strip()))
            unique_terms.sort(key=len, reverse=True)

            term_matchers = [
                (term, *(_compile_term_pattern(term)))
                for term in unique_terms
            ]
            compiled_entries.append((category, canonical_name, term_matchers))

    return compiled_entries


def extract_skills(text: str, dict_path: str = str(DEFAULT_SKILLS_PATH)) -> Dict[str, Any]:
    """Extract categorized, deduplicated skills from resume or job text."""
    if not text or not text.strip():
        return {
            "all_skills": [],
            "technical_skills": [],
            "soft_skills": [],
            "categorized_skills": {},
            "total_count": 0,
            "matched_aliases": {},
        }

    normalized_text = normalize_for_matching(text)
    # Also keep single-line whitespace-collapsed original-case text for strict tokens (R, Go, C)
    case_preserved_text = re.sub(r"\s+", " ", text).strip()

    compiled_index = _build_compiled_index(dict_path)

    categorized: Dict[str, List[str]] = {}
    all_skills: List[str] = []
    technical_skills: List[str] = []
    soft_skills: List[str] = []
    seen_canonical = set()
    matched_aliases: Dict[str, List[str]] = {}

    for category, canonical_name, term_matchers in compiled_index:
        found_terms: List[str] = []
        for term, pattern, strict_case in term_matchers:
            target_text = case_preserved_text if strict_case else normalized_text
            if pattern.search(target_text):
                found_terms.append(term)

        if found_terms and canonical_name not in seen_canonical:
            seen_canonical.add(canonical_name)
            categorized.setdefault(category, []).append(canonical_name)
            all_skills.append(canonical_name)
            matched_aliases[canonical_name] = found_terms

            if category == "Soft Skills":
                soft_skills.append(canonical_name)
            else:
                technical_skills.append(canonical_name)

    return {
        "all_skills": all_skills,
        "technical_skills": technical_skills,
        "soft_skills": soft_skills,
        "categorized_skills": categorized,
        "total_count": len(all_skills),
        "matched_aliases": matched_aliases,
    }

