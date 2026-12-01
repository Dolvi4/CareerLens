"""Non-destructive text preprocessing utilities for CareerLens."""

import re
import unicodedata
from typing import List


# Common PDF bullet symbols and ligatures mapped to clean ASCII equivalents
_LIGATURE_MAP = {
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb00": "ff",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u00a0": " ",
}

_BULLET_PATTERN = re.compile(r"^[\s•●▪◦▸▹➢➤❖\-–—\*\uf0b7]+")


def normalize_whitespace(text: str) -> str:
    """Normalize line endings and collapse redundant spaces while preserving line structure."""
    if not text:
        return ""

    # Standardize line endings
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")

    cleaned_lines: List[str] = []
    for line in normalized.split("\n"):
        # Collapse runs of spaces/tabs inside each line
        compact_line = re.sub(r"[ \t]+", " ", line).strip()
        cleaned_lines.append(compact_line)

    # Collapse 3+ consecutive blank lines down to at most 2
    joined = "\n".join(cleaned_lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def clean_extracted_pdf_text(text: str) -> str:
    """Clean raw PDF text non-destructively.

    Preserves emails, URLs, phone numbers, dates, and technical punctuation
    (such as C++, C#, Node.js, CI/CD) while removing PDF artifacts and excess spacing.
    """
    if not text:
        return ""

    cleaned = unicodedata.normalize("NFKC", text)

    for src, target in _LIGATURE_MAP.items():
        cleaned = cleaned.replace(src, target)

    # Remove non-printable control characters except newlines and tabs
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", cleaned)

    # Normalize decorative bullet characters at the start of lines to a standard "- "
    output_lines: List[str] = []
    for raw_line in cleaned.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = raw_line.strip()
        if not stripped:
            output_lines.append("")
            continue
        if stripped[0] in "•●▪◦▸▹➢➤❖\uf0b7":
            body = _BULLET_PATTERN.sub("", stripped).strip()
            output_lines.append(f"- {body}" if body else "")
        else:
            output_lines.append(stripped)

    return normalize_whitespace("\n".join(output_lines))


def normalize_for_matching(text: str) -> str:
    """Normalize text for phrase/skill matching while keeping technical symbols."""
    if not text:
        return ""
    lowered = text.lower()
    # Replace newlines and tabs with single spaces for multi-word phrase scanning
    lowered = re.sub(r"[\r\n\t]+", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip()


def extract_lines(text: str) -> List[str]:
    """Split text into non-empty stripped lines."""
    if not text:
        return []
    return [line.strip() for line in text.splitlines() if line.strip()]

