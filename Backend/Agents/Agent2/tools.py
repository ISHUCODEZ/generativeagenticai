import sqlite3
import json
import os
import requests
from datetime import datetime
from pathlib import Path

# ── Paths ──
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # Backend/
DATABASES_DIR = BACKEND_DIR / "Databases"
MASTER_DB = DATABASES_DIR / "Master.dB"
RESUME_DB = DATABASES_DIR / "Resume.dB"
CANDIDATE_DB = DATABASES_DIR / "Candidate.dB"

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
EXA_SEARCH_URL = "https://api.exa.ai/search"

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

    # Candidate.dB
    conn = sqlite3.connect(str(CANDIDATE_DB))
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
    conn.close()


def log_action(action: str, status: str, details: str = ""):
    """Insert a row into agent_logs in Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    conn.execute(
        "INSERT INTO agent_logs (timestamp, agent, action, status, details) VALUES (?, ?, ?, ?, ?)",
        (datetime.now().isoformat(), "Agent2", action, status, details),
    )
    conn.commit()
    conn.close()


def get_recent_logs(limit: int = 50) -> list:
    """Fetch the most recent Agent2 log rows from Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    cur = conn.execute(
        "SELECT timestamp, agent, action, status, details "
        "FROM agent_logs WHERE agent='Agent2' ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {"timestamp": r[0], "agent": r[1], "action": r[2], "status": r[3], "details": r[4]}
        for r in rows
    ]


def pop_resume_queue():
    """Reads the oldest resume from Resume.dB and deletes it to act as a FIFO queue."""
    _init_databases()
    
    # We must also ensure Resume.dB has the table, though Agent 1 normally creates it.
    conn = sqlite3.connect(str(RESUME_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS screened_resumes (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp       TEXT NOT NULL,
            candidate_name  TEXT,
            title           TEXT,
            url             TEXT,
            score           INTEGER,
            reasoning       TEXT,
            key_skills      TEXT,
            summary         TEXT,
            job_description TEXT
        )
    """)
    conn.commit()
    
    cur = conn.cursor()
    cur.execute("SELECT * FROM screened_resumes ORDER BY id ASC LIMIT 1")
    row = cur.fetchone()
    
    if not row:
        conn.close()
        return None
        
    # row is (id, timestamp, candidate_name, title, url, score, reasoning, key_skills, summary, job_description)
    resume_id = row[0]
    resume_data = {
        "candidate_name": row[2],
        "title": row[3],
        "url": row[4],
        "score": row[5],
        "reasoning": row[6],
        "key_skills": row[7],
        "summary": row[8],
        "job_description": row[9]
    }
    
    # Delete from queue
    cur.execute("DELETE FROM screened_resumes WHERE id = ?", (resume_id,))
    conn.commit()
    conn.close()
    
    return resume_data


def save_candidate_contact(data: dict):
    """Save the final extracted contact information into Candidate.dB."""
    _init_databases()
    conn = sqlite3.connect(str(CANDIDATE_DB))
    ts = datetime.now().isoformat()
    conn.execute(
        """INSERT INTO candidate_contact
           (timestamp, candidate_name, title, linkedin_url, email, phone, github, portfolio, score, job_description, key_skills)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ts,
            data.get("candidate_name", "Unknown"),
            data.get("title", ""),
            data.get("url", ""),
            data.get("email", ""),
            data.get("phone", ""),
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
#  TOOL 1 — EXA SEARCH FOR CONTACT INFO
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def exa_search_contact_info(exa_api_key: str, candidate_name: str, candidate_title: str) -> dict:
    """Search Exa specifically for github, portfolio, or contact info of the candidate."""
    if candidate_name == "Unknown":
        return {"success": True, "results": [], "error": None}
        
    log_action("Exa Search", "STARTED", f"Searching contact info for {candidate_name}")
    
    search_query = f"{candidate_name} {candidate_title} email github portfolio contact"
    
    headers = {
        "x-api-key": exa_api_key,
        "Content-Type": "application/json",
    }
    
    payload = {
        "query": search_query,
        "type": "auto",
        "numResults": 3,
        "contents": {
            "text": {"maxCharacters": 2000},
            "highlights": {"numSentences": 3, "highlightsPerUrl": 2}
        }
    }
    
    try:
        resp = requests.post(EXA_SEARCH_URL, headers=headers, json=payload, timeout=60)
        
        if resp.status_code != 200:
            error_msg = f"Exa API returned {resp.status_code}"
            log_action("Exa Search", "FAILED", error_msg)
            return {"success": False, "results": [], "error": error_msg}
            
        data = resp.json()
        raw_results = data.get("results", [])
        
        results = []
        for r in raw_results:
            results.append({
                "url": r.get("url", ""),
                "text": r.get("text", ""),
                "highlights": r.get("highlights", [])
            })
            
        log_action("Exa Search", "COMPLETED", f"Found {len(results)} sources for contact info.")
        return {"success": True, "results": results, "error": None}
        
    except Exception as e:
        log_action("Exa Search", "FAILED", str(e))
        return {"success": False, "results": [], "error": str(e)}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 2 — GROQ AI MATCHER AND EXTRACTOR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def groq_extract_details(
    groq_api_key: str,
    model: str,
    resume_data: dict,
    exa_results: list
) -> dict:
    """Uses Groq to match the candidate strictly to the job description and extract contact details."""
    log_action("Groq Extraction", "STARTED", f"Extracting details for {resume_data.get('candidate_name')}")
    
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }
    
    additional_context = ""
    for r in exa_results:
        additional_context += f"URL: {r['url']}\nText: {r['text'][:500]}\nHighlights: {r['highlights']}\n\n"
        
    system_prompt = (
        "You are an expert HR sourcer. You will receive a candidate's screening summary, a job description, and "
        "additional search results found online. Your task is to:\n"
        "1. Verify if the candidate is a strong match for the job description.\n"
        "2. Extract their contact information from the data provided.\n"
        "Output a JSON object with the following fields strictly:\n"
        '  - "email": extracted email or "Not Found"\n'
        '  - "phone": extracted phone or "Not Found"\n'
        '  - "github": extracted github url or "Not Found"\n'
        '  - "portfolio": extracted portfolio url or "Not Found"\n\n'
        "You MUST first think step-by-step and write your reasoning inside <think>...</think> tags. "
        "After your <think> tags, you must output ONLY a valid JSON object. No markdown formatting."
    )
    
    user_prompt = (
        f"JOB DESCRIPTION:\n{resume_data.get('job_description')}\n\n"
        f"CANDIDATE INFO:\nName: {resume_data.get('candidate_name')}\n"
        f"Title: {resume_data.get('title')}\nURL: {resume_data.get('url')}\n"
        f"Skills: {resume_data.get('key_skills')}\nSummary: {resume_data.get('summary')}\n\n"
        f"ADDITIONAL ONLINE SEARCH RESULTS:\n{additional_context}"
    )
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 2048,
    }
    
    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=120)
        if resp.status_code != 200:
            error_msg = f"Groq API returned {resp.status_code}"
            log_action("Groq Extraction", "FAILED", error_msg)
            return {"success": False, "data": {}, "error": error_msg}
            
        data = resp.json()
        import re
        raw_content = data["choices"][0]["message"]["content"].strip()
        
        # Strip out Qwen reasoning <think> tags if present
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL)
        raw_content = raw_content.strip()

        if raw_content.startswith("```"):
            raw_content = raw_content.split("\n", 1)[1]
        if raw_content.endswith("```"):
            raw_content = raw_content.rsplit("```", 1)[0]
        raw_content = raw_content.strip()

        extracted = json.loads(raw_content)
        
        log_action("Groq Extraction", "COMPLETED", "Extracted contact details successfully.")
        return {"success": True, "data": extracted, "error": None}
        
    except Exception as e:
        error_msg = f"Groq parsing error: {str(e)}\nRaw Response: {raw_content[:200]}"
        log_action("Groq Extraction", "FAILED", error_msg)
        return {"success": False, "data": {}, "error": error_msg}
