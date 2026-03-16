# Tools for Agent0 — HR Dashboard Chatbot
# Provides read-only tools across ALL databases so Agent 0 can answer
# real-time questions about every stage of the recruitment pipeline.

import sqlite3
import json
from datetime import datetime
from pathlib import Path

# ── Paths ──
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # Backend/
DATABASES_DIR = BACKEND_DIR / "Databases"
MASTER_DB = DATABASES_DIR / "Master.dB"
RESUME_DB = DATABASES_DIR / "Resume.dB"
CANDIDATE_DB = DATABASES_DIR / "Candidate.dB"
RESPONDER_DB = DATABASES_DIR / "Responder.dB"
SELECTED_DB = DATABASES_DIR / "selected-candidate.dB"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  INIT — ensure all tables exist before querying
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _safe_connect(db_path):
    """Return a connection with row_factory, or None if the file doesn't exist."""
    if not db_path.exists():
        return None
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn, table_name: str) -> bool:
    """Check if a table exists in the given connection."""
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    return cur.fetchone() is not None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 1 — FULL PIPELINE STATUS OVERVIEW
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_pipeline_status() -> dict:
    """
    Returns a full real-time overview of every stage in the recruitment pipeline.
    Counts rows in each database table to show how many candidates are at each stage.
    """
    status = {
        "resume_db": {"screened_resumes": 0, "exists": False},
        "candidate_db": {"candidates_in_queue": 0, "exists": False},
        "responder_db": {"total_responders": 0, "pending": 0, "completed": 0, "exists": False},
        "selected_db": {"selected_candidates": 0, "exists": False},
        "master_db": {"total_logs": 0, "exists": False},
    }

    # Resume.dB
    conn = _safe_connect(RESUME_DB)
    if conn:
        status["resume_db"]["exists"] = True
        if _table_exists(conn, "screened_resumes"):
            cur = conn.execute("SELECT COUNT(*) FROM screened_resumes")
            status["resume_db"]["screened_resumes"] = cur.fetchone()[0]
        conn.close()

    # Candidate.dB
    conn = _safe_connect(CANDIDATE_DB)
    if conn:
        status["candidate_db"]["exists"] = True
        if _table_exists(conn, "candidate_contact"):
            cur = conn.execute("SELECT COUNT(*) FROM candidate_contact")
            status["candidate_db"]["candidates_in_queue"] = cur.fetchone()[0]
        conn.close()

    # Responder.dB
    conn = _safe_connect(RESPONDER_DB)
    if conn:
        status["responder_db"]["exists"] = True
        if _table_exists(conn, "responders"):
            cur = conn.execute("SELECT COUNT(*) FROM responders")
            status["responder_db"]["total_responders"] = cur.fetchone()[0]
            # Count pending vs completed
            try:
                cur = conn.execute("SELECT COUNT(*) FROM responders WHERE status='started' OR status IS NULL")
                status["responder_db"]["pending"] = cur.fetchone()[0]
                cur = conn.execute("SELECT COUNT(*) FROM responders WHERE status='completed'")
                status["responder_db"]["completed"] = cur.fetchone()[0]
            except Exception:
                pass
        conn.close()

    # Selected-Candidate.dB
    conn = _safe_connect(SELECTED_DB)
    if conn:
        status["selected_db"]["exists"] = True
        if _table_exists(conn, "selected_candidates"):
            cur = conn.execute("SELECT COUNT(*) FROM selected_candidates")
            status["selected_db"]["selected_candidates"] = cur.fetchone()[0]
        conn.close()

    # Master.dB
    conn = _safe_connect(MASTER_DB)
    if conn:
        status["master_db"]["exists"] = True
        if _table_exists(conn, "agent_logs"):
            cur = conn.execute("SELECT COUNT(*) FROM agent_logs")
            status["master_db"]["total_logs"] = cur.fetchone()[0]
        conn.close()

    return status


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 2 — AGENT LOGS (from Master.dB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from typing import Optional

def get_agent_logs(agent_name: Optional[str] = None, limit: int = 20) -> list:
    """
    Fetch recent log entries from Master.dB.
    If agent_name is provided (e.g. 'Agent1', 'Agent2'), filter by that agent.
    Otherwise returns logs from ALL agents.
    """
    conn = _safe_connect(MASTER_DB)
    if not conn:
        return []
    if not _table_exists(conn, "agent_logs"):
        conn.close()
        return []

    if agent_name:
        cur = conn.execute(
            "SELECT timestamp, agent, action, status, details "
            "FROM agent_logs WHERE agent=? ORDER BY id DESC LIMIT ?",
            (agent_name, limit),
        )
    else:
        cur = conn.execute(
            "SELECT timestamp, agent, action, status, details "
            "FROM agent_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        )

    rows = cur.fetchall()
    conn.close()
    return [
        {"timestamp": r[0], "agent": r[1], "action": r[2], "status": r[3], "details": r[4]}
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 3 — SCREENED RESUMES (from Resume.dB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_screened_resumes(limit: int = 20) -> list:
    """
    Fetch the most recent screened resumes with scores from Resume.dB.
    Returns list of dicts with candidate_name, score, key_skills, reasoning, etc.
    """
    conn = _safe_connect(RESUME_DB)
    if not conn:
        return []
    if not _table_exists(conn, "screened_resumes"):
        conn.close()
        return []

    cur = conn.execute(
        "SELECT timestamp, candidate_name, title, url, score, reasoning, key_skills, summary, job_description "
        "FROM screened_resumes ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "timestamp": r[0], "candidate_name": r[1], "title": r[2], "url": r[3],
            "score": r[4], "reasoning": r[5], "key_skills": r[6], "summary": r[7],
            "job_description": r[8],
        }
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 4 — CANDIDATES IN QUEUE (from Candidate.dB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_candidates_in_queue(limit: int = 20) -> list:
    """
    Fetch candidates currently waiting in the Candidate.dB queue.
    These are candidates whose contact info has been extracted but haven't been emailed yet.
    """
    conn = _safe_connect(CANDIDATE_DB)
    if not conn:
        return []
    if not _table_exists(conn, "candidate_contact"):
        conn.close()
        return []

    cur = conn.execute(
        "SELECT timestamp, candidate_name, title, email, phone, linkedin_url, github, portfolio, score, job_description, key_skills "
        "FROM candidate_contact ORDER BY id ASC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "timestamp": r[0], "candidate_name": r[1], "title": r[2],
            "email": r[3], "phone": r[4], "linkedin_url": r[5],
            "github": r[6], "portfolio": r[7], "score": r[8],
            "job_description": r[9], "key_skills": r[10],
        }
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 5 — RESPONDERS (from Responder.dB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_responders(limit: int = 20) -> list:
    """
    Fetch candidates who clicked the responder link from Responder.dB.
    """
    conn = _safe_connect(RESPONDER_DB)
    if not conn:
        return []
    if not _table_exists(conn, "responders"):
        conn.close()
        return []

    cur = conn.execute(
        "SELECT timestamp, candidate_name, email, phone, linkedin_url, github, portfolio, score, job_description, key_skills "
        "FROM responders ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "timestamp": r[0], "candidate_name": r[1], "email": r[2],
            "phone": r[3], "linkedin_url": r[4], "github": r[5],
            "portfolio": r[6], "score": r[7], "job_description": r[8],
            "key_skills": r[9],
        }
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 6 — SELECTED CANDIDATES (from selected-candidate.dB)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_selected_candidates(limit: int = 20) -> list:
    """
    Fetch candidates who passed the AI interview from selected-candidate.dB.
    """
    conn = _safe_connect(SELECTED_DB)
    if not conn:
        return []
    if not _table_exists(conn, "selected_candidates"):
        conn.close()
        return []

    cur = conn.execute(
        "SELECT timestamp, candidate_name, email, phone, linkedin_url, github, portfolio, score, job_description, key_skills, interview_notes "
        "FROM selected_candidates ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "timestamp": r[0], "candidate_name": r[1], "email": r[2],
            "phone": r[3], "linkedin_url": r[4], "github": r[5],
            "portfolio": r[6], "score": r[7], "job_description": r[8],
            "key_skills": r[9], "interview_notes": r[10],
        }
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 7 — PER-AGENT STATISTICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_agent_statistics() -> dict:
    """
    Returns per-agent action counts and success/failure rates from Master.dB logs.
    """
    conn = _safe_connect(MASTER_DB)
    if not conn:
        return {}
    if not _table_exists(conn, "agent_logs"):
        conn.close()
        return {}

    cur = conn.execute(
        "SELECT agent, status, COUNT(*) as cnt "
        "FROM agent_logs GROUP BY agent, status ORDER BY agent"
    )
    rows = cur.fetchall()
    conn.close()

    stats = {}
    for r in rows:
        agent = r[0]
        status = r[1]
        count = r[2]
        if agent not in stats:
            stats[agent] = {"total": 0, "by_status": {}}
        stats[agent]["total"] += count
        stats[agent]["by_status"][status] = count

    return stats


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 8 — AGGREGATE DATA SNAPSHOT (all-in-one context)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_full_context_snapshot() -> dict:
    """
    Returns a comprehensive data snapshot that Agent 0 can feed into its
    system prompt to have complete awareness of the pipeline state.
    Combines pipeline status, statistics, and recent logs.
    """
    return {
        "pipeline_status": get_pipeline_status(),
        "agent_statistics": get_agent_statistics(),
        "recent_logs": get_agent_logs(agent_name=None, limit=15),
        "recent_screened_resumes": get_screened_resumes(limit=5),
        "candidates_in_queue": get_candidates_in_queue(limit=5),
        "recent_responders": get_responders(limit=5),
        "selected_candidates": get_selected_candidates(limit=5),
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  LOGGING — Agent 0's own log writer
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def log_action(action: str, status: str, details: str = ""):
    """Insert a row into agent_logs in Master.dB for Agent0."""
    conn = _safe_connect(MASTER_DB)
    if not conn:
        return
    conn.execute("SELECT 1")  # wake up
    try:
        conn.execute(
            "INSERT INTO agent_logs (timestamp, agent, action, status, details) VALUES (?, ?, ?, ?, ?)",
            (datetime.now().isoformat(), "Agent0", action, status, details),
        )
        conn.commit()
    except Exception:
        pass
    conn.close()
