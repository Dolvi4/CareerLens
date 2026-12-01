"""In-memory PDF text extraction and validation using PyMuPDF."""

from typing import Any, Dict, List

try:
    import pymupdf as fitz
except ImportError:  # Fallback for older PyMuPDF releases
    import fitz

from utils.text_processing import clean_extracted_pdf_text

# Minimum readable text thresholds to distinguish real text PDFs from scanned/blank PDFs
MIN_EXTRACTABLE_CHARS = 40
MIN_EXTRACTABLE_WORDS = 8


def extract_text_from_pdf(file_bytes: bytes, filename: str = "") -> Dict[str, Any]:
    """Extract and clean text from an in-memory PDF byte buffer.

    Handles invalid extensions, empty files, corrupted/encrypted PDFs, and
    scanned/image-only PDFs gracefully without writing files to disk.
    """
    result: Dict[str, Any] = {
        "success": False,
        "error_type": None,
        "error_message": None,
        "page_count": 0,
        "raw_text": "",
        "cleaned_text": "",
        "char_count": 0,
        "word_count": 0,
        "pages_text": [],
    }

    if filename and not filename.lower().endswith(".pdf"):
        result["error_type"] = "invalid_type"
        result["error_message"] = "Unsupported file type. Please upload a valid PDF (.pdf) file."
        return result

    if not file_bytes or len(file_bytes) == 0:
        result["error_type"] = "empty_file"
        result["error_message"] = "The uploaded file is empty (0 bytes). Please upload a valid resume PDF."
        return result

    if b"%PDF" not in file_bytes[:1024]:
        result["error_type"] = "corrupted_pdf"
        result["error_message"] = "The uploaded file does not appear to be a valid PDF document."
        return result

    doc = None
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")

        if doc.needs_pass:
            result["error_type"] = "encrypted_pdf"
            result["error_message"] = (
                "This PDF is password-protected. Please upload an unlocked text-based PDF."
            )
            return result

        page_count = doc.page_count
        if page_count == 0:
            result["error_type"] = "empty_file"
            result["error_message"] = "The uploaded PDF contains zero pages."
            return result

        pages_text: List[str] = []
        has_images = False

        for page in doc:
            if page.get_images():
                has_images = True
            # sort=True improves reading order on multi-column resume layouts
            page_text = page.get_text("text", sort=True) or ""
            pages_text.append(page_text.strip())

        raw_text = "\n\n".join(text for text in pages_text if text)
        cleaned_text = clean_extracted_pdf_text(raw_text)

        char_count = len(cleaned_text.strip())
        word_count = len(cleaned_text.split())

        result["page_count"] = page_count
        result["pages_text"] = pages_text
        result["raw_text"] = raw_text
        result["cleaned_text"] = cleaned_text
        result["char_count"] = char_count
        result["word_count"] = word_count

        if char_count < MIN_EXTRACTABLE_CHARS or word_count < MIN_EXTRACTABLE_WORDS:
            result["error_type"] = "scanned_pdf"
            if has_images:
                result["error_message"] = (
                    "This PDF appears to be scanned or image-based with little or no extractable text. "
                    "OCR is not currently supported in CareerLens — please upload a text-based PDF."
                )
            else:
                result["error_message"] = (
                    "Very little or no readable text could be extracted from this PDF. "
                    "If this is a scanned resume, please note that OCR is not currently supported."
                )
            return result

        result["success"] = True
        return result

    except (fitz.FileDataError, RuntimeError, ValueError):
        result["error_type"] = "corrupted_pdf"
        result["error_message"] = (
            "Unable to read this PDF. The file may be corrupted or improperly formatted."
        )
        return result
    except Exception as exc:
        result["error_type"] = "extraction_error"
        result["error_message"] = f"Unexpected error while reading PDF: {exc}"
        return result
    finally:
        if doc is not None:
            doc.close()

