import sqlite3
import json
import requests
from datetime import datetime
from pathlib import Path

# ── Paths ──
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATABASES_DIR = BACKEND_DIR / "Databases"
MASTER_DB = DATABASES_DIR / "Master.dB"
CANDIDATE_DB = DATABASES_DIR / "Candidate.dB"
RESPONDER_DB = DATABASES_DIR / "Responder.dB"

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  DATABASE HELPERS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _init_databases():
    """Create tables if they don't already exist."""
    DATABASES_DIR.mkdir(parents=True, exist_ok=True)
    # Master.dB
    conn = sqlite3.connect(str(MASTER_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            agent       TEXT NOT NULL,
            action      TEXT NOT NULL,
            status      TEXT NOT NULL,
            details     TEXT
        )
    """)
    conn.commit()
    conn.close()

    # Responder.dB
    conn = sqlite3.connect(str(RESPONDER_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS responders (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp       TEXT NOT NULL,
            candidate_name  TEXT,
            email           TEXT,
            phone           TEXT,
            linkedin_url    TEXT,
            github          TEXT,
            portfolio       TEXT,
            score           INTEGER,
            job_description TEXT,
            key_skills      TEXT
        )
    """)
    conn.commit()
    conn.close()

def log_action(action: str, status: str, details: str = ""):
    """Insert a row into agent_logs in Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    conn.execute(
        "INSERT INTO agent_logs (timestamp, agent, action, status, details) VALUES (?, ?, ?, ?, ?)",
        (datetime.now().isoformat(), "Agent3", action, status, details),
    )
    conn.commit()
    conn.close()

def get_recent_logs(limit: int = 50) -> list:
    """Fetch the most recent Agent3 log rows from Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    cur = conn.execute(
        "SELECT timestamp, agent, action, status, details "
        "FROM agent_logs WHERE agent='Agent3' ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"timestamp": r[0], "agent": r[1], "action": r[2], "status": r[3], "details": r[4]} for r in rows]

def pop_candidate_queue():
    """Reads the oldest candidate from Candidate.dB and deletes it to act as a FIFO queue."""
    _init_databases()
    conn = sqlite3.connect(str(CANDIDATE_DB))
    
    # Ensure Candidate.dB has the table in case Agent 3 runs before Agent 2 ever created it
    conn.execute("""
        CREATE TABLE IF NOT EXISTS candidate_contact (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp       TEXT NOT NULL,
            candidate_name  TEXT,
            title           TEXT,
            linkedin_url    TEXT,
            email           TEXT,
            phone           TEXT,
            github          TEXT,
            portfolio       TEXT,
            score           INTEGER,
            job_description TEXT,
            key_skills      TEXT
        )
    """)
    conn.commit()
    
    cur = conn.cursor()
    cur.execute("SELECT * FROM candidate_contact ORDER BY id ASC LIMIT 1")
    row = cur.fetchone()
    
    if not row:
        conn.close()
        return None
        
    candidate_id = row[0]
    candidate_data = {
        "candidate_name": row[2],
        "title": row[3],
        "linkedin_url": row[4],
        "email": row[5],
        "phone": row[6],
        "github": row[7],
        "portfolio": row[8],
        "score": row[9],
        "job_description": row[10],
        "key_skills": row[11] if len(row) > 11 else ""
    }
    
    # Delete from queue
    cur.execute("DELETE FROM candidate_contact WHERE id = ?", (candidate_id,))
    conn.commit()
    conn.close()
    
    return candidate_data

def save_responder(data: dict):
    """Save the candidate details into Responder.dB if they click the link."""
    _init_databases()
    conn = sqlite3.connect(str(RESPONDER_DB))
    ts = datetime.now().isoformat()
    conn.execute(
        """INSERT INTO responders
           (timestamp, candidate_name, email, phone, linkedin_url, github, portfolio, score, job_description, key_skills)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ts,
            data.get("candidate_name", "Unknown"),
            data.get("email", ""),
            data.get("phone", ""),
            data.get("linkedin_url", ""),
            data.get("github", ""),
            data.get("portfolio", ""),
            data.get("score", 0),
            data.get("job_description", ""),
            data.get("key_skills", "")
        ),
    )
    conn.commit()
    conn.close()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL — GROQ AI EMAIL GENERATOR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def groq_generate_email(groq_api_key: str, model: str, candidate_data: dict, responder_link: str) -> dict:
    """Uses Groq to draft a customized email for the candidate."""
    name = candidate_data.get("candidate_name", "Candidate")
    
    log_action("Groq Email Drafting", "STARTED", f"Drafting email for {name}")
    
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }
    
    system_prompt = (
        "You are an expert technical recruiter writing an outreach email. "
        "You will be given a candidate's name, their matching skills, the job description, and a responder link.\n"
        "Draft a highly personalized, professional, and engaging outreach email on behalf of our company. "
        "Highlight why their specific skills stood out to us for this role.\n"
        "Crucially, you MUST include the provided responder link and ask them to click it if they are interested.\n"
        "Do NOT use markdown. Start directly with the subject line as 'Subject: ...'\n"
        "You MUST first think step-by-step and write your reasoning inside <think>...</think> tags. "
        "After your <think> tags, output only the final email text (including subject)."
    )
    
    user_prompt = (
        f"CANDIDATE NAME: {name}\n"
        f"KEY SKILLS FOUND: {candidate_data.get('key_skills')}\n"
        f"JOB DESCRIPTION:\n{candidate_data.get('job_description')}\n\n"
        f"RESPONDER LINK: {responder_link}\n\n"
        "Write the email now."
    )
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 1024,
    }
    
    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            error_msg = f"Groq API returned {resp.status_code}"
            log_action("Groq Email Drafting", "FAILED", error_msg)
            return {"success": False, "email_text": "", "error": error_msg}
            
        data = resp.json()
        import re
        raw_content = data["choices"][0]["message"]["content"].strip()
        
        # Strip out Qwen reasoning <think> tags if present
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL)
        email_text = raw_content.strip()
        
        log_action("Groq Email Drafting", "COMPLETED", "Drafted email successfully.")
        return {"success": True, "email_text": email_text, "error": None}
        
    except Exception as e:
        error_msg = f"Groq parsing error: {str(e)}"
        log_action("Groq Email Drafting", "FAILED", error_msg)
        return {"success": False, "email_text": "", "error": error_msg}
