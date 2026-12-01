"""SQLite persistence module for CareerLens analysis history.

Privacy-by-design: stores only job titles, scores, skill lists, and optional
AI-generated guidance. Raw resume text, uploaded PDFs, emails, phone numbers,
addresses, and personal profile URLs are never persisted.
"""

from datetime import datetime
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional
import uuid

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "careerlens_history.db"

_CREATE_ANALYSES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    job_title TEXT NOT NULL,
    overall_score REAL NOT NULL,
    required_skill_score REAL,
    preferred_skill_score REAL,
    text_similarity_score REAL NOT NULL,
    band_label TEXT NOT NULL,
    scoring_mode TEXT NOT NULL,
    matched_skills_json TEXT NOT NULL,
    missing_required_json TEXT NOT NULL,
    matched_preferred_json TEXT NOT NULL,
    missing_preferred_json TEXT NOT NULL,
    additional_skills_json TEXT NOT NULL,
    skill_gap_json TEXT,
    career_recommendations_json TEXT,
    learning_roadmap_json TEXT,
    interview_questions_json TEXT
);
"""


def _get_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Ensure parent directory exists and open a SQLite connection."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def _safe_json_loads(raw_value: Optional[str], default: Any) -> Any:
    """Safely deserialize JSON strings stored in SQLite."""
    if not raw_value:
        return default
    try:
        return json.loads(raw_value)
    except (json.JSONDecodeError, TypeError):
        return default


def _generate_analysis_id() -> str:
    """Generate a compact unique analysis identifier."""
    stamp = datetime.now().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"CL-{stamp}-{suffix}"


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert a SQLite row into a structured Python dictionary."""
    return {
        "id": row["id"],
        "analysis_id": row["analysis_id"],
        "created_at": row["created_at"],
        "job_title": row["job_title"],
        "overall_score": row["overall_score"],
        "required_skill_score": row["required_skill_score"],
        "preferred_skill_score": row["preferred_skill_score"],
        "text_similarity_score": row["text_similarity_score"],
        "band_label": row["band_label"],
        "scoring_mode": row["scoring_mode"],
        "matched_required_skills": _safe_json_loads(row["matched_skills_json"], []),
        "missing_required_skills": _safe_json_loads(row["missing_required_json"], []),
        "matched_preferred_skills": _safe_json_loads(row["matched_preferred_json"], []),
        "missing_preferred_skills": _safe_json_loads(row["missing_preferred_json"], []),
        "additional_resume_skills": _safe_json_loads(row["additional_skills_json"], []),
        "skill_gap_analysis": _safe_json_loads(row["skill_gap_json"], None),
        "career_recommendations": _safe_json_loads(row["career_recommendations_json"], None),
        "learning_roadmap": _safe_json_loads(row["learning_roadmap_json"], None),
        "interview_questions": _safe_json_loads(row["interview_questions_json"], None),
    }


def init_db(db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Create the SQLite database file and tables if they do not exist."""
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        conn.execute(_CREATE_ANALYSES_TABLE_SQL)
        conn.commit()
        return {"success": True, "error_message": None, "db_path": str(db_path)}
    except (sqlite3.Error, OSError) as exc:
        return {
            "success": False,
            "error_message": f"Database initialization error: {exc}",
            "db_path": str(db_path),
        }
    finally:
        if conn is not None:
            conn.close()


def save_analysis(
    match_result: Optional[Dict[str, Any]],
    skill_gap_advice: Optional[Dict[str, Any]] = None,
    career_recommendations: Optional[Dict[str, Any]] = None,
    learning_roadmap: Optional[Dict[str, Any]] = None,
    interview_questions: Optional[Dict[str, Any]] = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    """Persist a completed compatibility analysis without storing PII or raw resume files."""
    if not match_result or not match_result.get("success"):
        return {
            "success": False,
            "error_message": "Cannot save analysis: please compute a compatibility match first.",
            "analysis_id": None,
        }

    init_res = init_db(db_path)
    if not init_res["success"]:
        return {
            "success": False,
            "error_message": init_res["error_message"],
            "analysis_id": None,
        }

    analysis_id = _generate_analysis_id()
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Build a clean skill-gap summary bundle (deterministic buckets + optional AI guidance)
    skill_gap_bundle = {
        "matched_required_skills": match_result.get("matched_required_skills", []),
        "missing_required_skills": match_result.get("missing_required_skills", []),
        "matched_preferred_skills": match_result.get("matched_preferred_skills", []),
        "missing_preferred_skills": match_result.get("missing_preferred_skills", []),
        "additional_resume_skills": match_result.get("additional_resume_skills", []),
        "ai_skill_gap_advice": skill_gap_advice,
    }

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        conn.execute(
            """
            INSERT INTO analyses (
                analysis_id,
                created_at,
                job_title,
                overall_score,
                required_skill_score,
                preferred_skill_score,
                text_similarity_score,
                band_label,
                scoring_mode,
                matched_skills_json,
                missing_required_json,
                matched_preferred_json,
                missing_preferred_json,
                additional_skills_json,
                skill_gap_json,
                career_recommendations_json,
                learning_roadmap_json,
                interview_questions_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                analysis_id,
                created_at,
                str(match_result.get("job_title", "Not specified")),
                float(match_result.get("overall_score", 0.0)),
                match_result.get("required_skill_score"),
                match_result.get("preferred_skill_score"),
                float(match_result.get("text_similarity_score", 0.0)),
                str(match_result.get("band_label", "Alignment")),
                str(match_result.get("scoring_mode", "hybrid_weighted")),
                json.dumps(match_result.get("matched_required_skills", [])),
                json.dumps(match_result.get("missing_required_skills", [])),
                json.dumps(match_result.get("matched_preferred_skills", [])),
                json.dumps(match_result.get("missing_preferred_skills", [])),
                json.dumps(match_result.get("additional_resume_skills", [])),
                json.dumps(skill_gap_bundle),
                json.dumps(career_recommendations) if career_recommendations else None,
                json.dumps(learning_roadmap) if learning_roadmap else None,
                json.dumps(interview_questions) if interview_questions else None,
            ),
        )
        conn.commit()
        return {
            "success": True,
            "analysis_id": analysis_id,
            "created_at": created_at,
            "error_message": None,
        }
    except (sqlite3.Error, TypeError, ValueError) as exc:
        return {
            "success": False,
            "analysis_id": None,
            "error_message": f"Failed to save analysis record: {exc}",
        }
    finally:
        if conn is not None:
            conn.close()


def get_all_analyses(db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Retrieve all saved analyses ordered from newest to oldest."""
    init_res = init_db(db_path)
    if not init_res["success"]:
        return {"success": False, "records": [], "error_message": init_res["error_message"]}

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        rows = conn.execute("SELECT * FROM analyses ORDER BY id DESC").fetchall()
        records = [_row_to_dict(row) for row in rows]
        return {"success": True, "records": records, "error_message": None}
    except sqlite3.Error as exc:
        return {
            "success": False,
            "records": [],
            "error_message": f"Failed to load analysis history: {exc}",
        }
    finally:
        if conn is not None:
            conn.close()


def get_analysis_by_id(analysis_id: str, db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Fetch a single saved analysis record by its unique analysis_id."""
    init_res = init_db(db_path)
    if not init_res["success"]:
        return {"success": False, "record": None, "error_message": init_res["error_message"]}

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        row = conn.execute(
            "SELECT * FROM analyses WHERE analysis_id = ?",
            (analysis_id,),
        ).fetchone()
        if row is None:
            return {
                "success": False,
                "record": None,
                "error_message": f"Analysis record '{analysis_id}' was not found.",
            }
        return {"success": True, "record": _row_to_dict(row), "error_message": None}
    except sqlite3.Error as exc:
        return {
            "success": False,
            "record": None,
            "error_message": f"Failed to fetch analysis record: {exc}",
        }
    finally:
        if conn is not None:
            conn.close()


def delete_analysis(analysis_id: str, db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Delete a single analysis record by analysis_id."""
    init_res = init_db(db_path)
    if not init_res["success"]:
        return {"success": False, "deleted": False, "error_message": init_res["error_message"]}

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        cursor = conn.execute("DELETE FROM analyses WHERE analysis_id = ?", (analysis_id,))
        conn.commit()
        return {
            "success": cursor.rowcount > 0,
            "deleted": cursor.rowcount > 0,
            "error_message": None if cursor.rowcount > 0 else "Record not found.",
        }
    except sqlite3.Error as exc:
        return {
            "success": False,
            "deleted": False,
            "error_message": f"Failed to delete analysis record: {exc}",
        }
    finally:
        if conn is not None:
            conn.close()


def clear_all_analyses(db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Delete all saved records from the analyses table."""
    init_res = init_db(db_path)
    if not init_res["success"]:
        return {"success": False, "error_message": init_res["error_message"]}

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _get_connection(db_path)
        conn.execute("DELETE FROM analyses")
        conn.commit()
        return {"success": True, "error_message": None}
    except sqlite3.Error as exc:
        return {"success": False, "error_message": f"Failed to clear analysis history: {exc}"}
    finally:
        if conn is not None:
            conn.close()

