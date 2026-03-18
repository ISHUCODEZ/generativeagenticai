import sqlite3
import json
import requests
from datetime import datetime
from pathlib import Path

# ── Paths ──
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATABASES_DIR = BACKEND_DIR / "Databases"
MASTER_DB = DATABASES_DIR / "Master.dB"
RESPONDER_DB = DATABASES_DIR / "Responder.dB"
SELECTED_DB = DATABASES_DIR / "selected-candidate.dB"

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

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

    # Responder.dB (make sure it exists with a status constraint)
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
            key_skills      TEXT,
            status          TEXT DEFAULT 'started'
        )
    """)
    # Try adding status column if it was created previously without it
    try:
        conn.execute("ALTER TABLE responders ADD COLUMN status TEXT DEFAULT 'started'")
        conn.commit()
    except sqlite3.OperationalError:
        pass
    conn.close()

    # Selected-Candidate.dB
    conn = sqlite3.connect(str(SELECTED_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS selected_candidates (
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
            key_skills      TEXT,
            interview_notes TEXT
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
        (datetime.now().isoformat(), "Agent4", action, status, details),
    )
    conn.commit()
    conn.close()

def get_recent_logs(limit: int = 50) -> list:
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    cur = conn.execute(
        "SELECT timestamp, agent, action, status, details "
        "FROM agent_logs WHERE agent='Agent4' ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"timestamp": r[0], "agent": r[1], "action": r[2], "status": r[3], "details": r[4]} for r in rows]

def get_responder_status(email: str) -> str:
    """Check if the responder link has already been used and completed."""
    _init_databases()
    conn = sqlite3.connect(str(RESPONDER_DB))
    cur = conn.cursor()
    cur.execute("SELECT status FROM responders WHERE email = ? ORDER BY id DESC LIMIT 1", (email,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

def mark_responder_completed(email: str):
    """Marks the responder's interview as fully completed so the link expires."""
    _init_databases()
    conn = sqlite3.connect(str(RESPONDER_DB))
    conn.execute("UPDATE responders SET status = 'completed' WHERE email = ?", (email,))
    conn.commit()
    conn.close()

def save_selected_candidate(data: dict, notes: str):
    """Saves the candidate to selected-candidate.dB if they pass the Agent 4 interview."""
    _init_databases()
    conn = sqlite3.connect(str(SELECTED_DB))
    ts = datetime.now().isoformat()
    conn.execute(
        """INSERT INTO selected_candidates
           (timestamp, candidate_name, email, phone, linkedin_url, github, portfolio, score, job_description, key_skills, interview_notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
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
            data.get("key_skills", ""),
            notes
        ),
    )
    conn.commit()
    conn.close()

def process_chat_turn(groq_api_key: str, model: str, candidate_data: dict, chat_history: list, hr_system_prompt: str, tab_switched: bool) -> dict:
    """Uses Groq to process the next step of the interview."""
    name = candidate_data.get("candidate_name", "Candidate")
    
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }
    
    # Construct base prompt
    system_instruction = (
        f"You are Agent 4, an elite, highly strict AI Technical Interviewer representing the company.\n"
        f"COMPANY GUIDELINES/HR PROMPT: {hr_system_prompt}\n\n"
        f"CANDIDATE DETAILS:\n- Name: {name}\n- Expected Skills: {candidate_data.get('key_skills')}\n"
        f"- Resume Details/Score: {candidate_data.get('score')} points for JD: {candidate_data.get('job_description')}\n\n"
        "RULES:\n"
        "1. You must act as the interviewer. Chat nicely but strictly. DO NOT show any emotion.\n"
        "2. If the user lies about their resume or skills, question them heavily.\n"
        "3. YOU MUST output all responses as valid raw JSON with precisely TWO fields:\n"
        "   - \"response_text\": The actual conversational text you want to reply to the user.\n"
        "   - \"interview_status\": One of \"ongoing\", \"rejected\", or \"selected\".\n"
        "4. Output only the JSON. No Markdown block, no `<think>` tags.\n"
    )

    if tab_switched:
        system_instruction += "\nCRITICAL ALERT: THE CANDIDATE HAS SWITCHED THEIR BROWSER TAB (cheating detected). You MUST immediately fail them. Inform them their cheating was detected, end the interview, and set interview_status to 'rejected'."

    messages = [{"role": "system", "content": system_instruction}]
    
    # Append past history so it retains context
    for msg in chat_history:
        role = "user" if msg.get("sender") == "user" else "assistant"
        # Only inject the raw text of the assistant into history, not the status JSON wrapper
        messages.append({"role": role, "content": msg.get("text")})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 1024,
    }
    
    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            error_msg = f"Groq API returned {resp.status_code}"
            log_action("Groq Interviewing", "FAILED", error_msg)
            return {"success": False, "response_text": error_msg, "interview_status": "error"}
            
        data = resp.json()
        raw_content = data["choices"][0]["message"]["content"].strip()

        # Parse the JSON string from the LLM
        import re
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL)
        
        if raw_content.startswith("```"):
            raw_content = raw_content.split("\n", 1)[1]
        if raw_content.endswith("```"):
            raw_content = raw_content.rsplit("```", 1)[0]
        raw_content = raw_content.strip()

        extracted = json.loads(raw_content)
        
        resp_text = extracted.get("response_text", raw_content)
        status = extracted.get("interview_status", "ongoing").lower()

        return {"success": True, "response_text": resp_text, "interview_status": status}
        
    except Exception as e:
        error_msg = f"Groq parsing error: {str(e)}"
        log_action("Groq Interviewing", "FAILED", error_msg)
        return {"success": False, "response_text": f"Error thinking: {error_msg}", "interview_status": "error"}
