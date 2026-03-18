# Tools for Agent1 - Resume Screener
# Uses raw REST requests instead of the exa-py SDK to avoid SDK compatibility issues.

import requests
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

# ── Paths ──
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # Backend/
DATABASES_DIR = BACKEND_DIR / "Databases"
MASTER_DB = DATABASES_DIR / "Master.dB"
RESUME_DB = DATABASES_DIR / "Resume.dB"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  DATABASE HELPERS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _init_databases():
    """Create tables if they don't already exist."""
    DATABASES_DIR.mkdir(parents=True, exist_ok=True)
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
    conn.close()


def log_action(action: str, status: str, details: str = ""):
    """Insert a row into agent_logs in Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    conn.execute(
        "INSERT INTO agent_logs (timestamp, agent, action, status, details) VALUES (?, ?, ?, ?, ?)",
        (datetime.now().isoformat(), "Agent1", action, status, details),
    )
    conn.commit()
    conn.close()


def save_screened_resumes(resumes: list, job_description: str):
    """Persist scored resumes to Resume.dB."""
    _init_databases()
    conn = sqlite3.connect(str(RESUME_DB))
    ts = datetime.now().isoformat()
    for r in resumes:
        conn.execute(
            """INSERT INTO screened_resumes
               (timestamp, candidate_name, title, url, score, reasoning, key_skills, summary, job_description)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ts,
                r.get("candidate_name", "Unknown"),
                r.get("title", ""),
                r.get("url", ""),
                r.get("score", 0),
                r.get("reasoning", ""),
                json.dumps(r.get("key_skills", [])),
                r.get("summary", ""),
                job_description,
            ),
        )
    conn.commit()
    conn.close()


def get_recent_logs(limit: int = 50) -> list:
    """Fetch the most recent Agent1 log rows from Master.dB."""
    _init_databases()
    conn = sqlite3.connect(str(MASTER_DB))
    cur = conn.execute(
        "SELECT timestamp, agent, action, status, details "
        "FROM agent_logs WHERE agent='Agent1' ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {"timestamp": r[0], "agent": r[1], "action": r[2], "status": r[3], "details": r[4]}
        for r in rows
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 1 — EXA SEARCH (using RAW REST API)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EXA_SEARCH_URL = "https://api.exa.ai/search"


def exa_search_resumes(
    exa_api_key: str,
    job_description: str,
    num_results: int = 10,
) -> dict:
    """
    Use Exa's REST API to search for public resumes / candidate profiles
    matching the given job description.

    Returns a dict with keys:
        - success  (bool)
        - results  (list of dicts with title, url, author, text, highlights, summary)
        - error    (str | None)
    """
    log_action(
        "Exa Search",
        "STARTED",
        f"Searching for {num_results} resumes matching: {job_description[:120]}...",
    )

    search_query = (
        f"Resume or LinkedIn profile of a candidate matching: "
        f"{job_description[:500]}"
    )

    headers = {
        "x-api-key": exa_api_key,
        "Content-Type": "application/json",
    }

    payload = {
        "query": search_query,
        "type": "auto",
        "numResults": min(num_results, 100),
        "contents": {
            "text": {"maxCharacters": 3000},
            "highlights": {"numSentences": 5, "highlightsPerUrl": 3},
            "summary": True,
        },
    }

    try:
        resp = requests.post(EXA_SEARCH_URL, headers=headers, json=payload, timeout=60)

        if resp.status_code != 200:
            error_msg = f"Exa API returned {resp.status_code}: {resp.text[:300]}"
            log_action("Exa Search", "FAILED", error_msg)
            return {"success": False, "results": [], "error": error_msg}

        data = resp.json()
        raw_results = data.get("results", [])

        results = []
        for r in raw_results:
            results.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "author": r.get("author", ""),
                "published_date": r.get("publishedDate", ""),
                "text": r.get("text", ""),
                "highlights": r.get("highlights", []),
                "summary": r.get("summary", ""),
            })

        log_action(
            "Exa Search",
            "COMPLETED",
            f"Found {len(results)} results from Exa search.",
        )
        return {"success": True, "results": results, "error": None}

    except requests.exceptions.Timeout:
        error_msg = "Exa API request timed out after 60 seconds."
        log_action("Exa Search", "FAILED", error_msg)
        return {"success": False, "results": [], "error": error_msg}

    except requests.exceptions.ConnectionError:
        error_msg = "Could not connect to Exa API. Check your internet connection."
        log_action("Exa Search", "FAILED", error_msg)
        return {"success": False, "results": [], "error": error_msg}

    except Exception as e:
        error_msg = f"Unexpected error during Exa search: {str(e)}"
        log_action("Exa Search", "FAILED", error_msg)
        return {"success": False, "results": [], "error": error_msg}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL 2 — GROQ AI FILTER (score and rank resumes)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


def groq_score_resumes(
    groq_api_key: str,
    model: str,
    job_description: str,
    exa_results: list,
) -> dict:
    if not exa_results:
        return {"success": True, "scored_resumes": [], "error": None}

    log_action(
        "Groq Scoring",
        "STARTED",
        f"Scoring {len(exa_results)} resumes with {model}",
    )

    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }

    resumes_text = ""
    for i, r in enumerate(exa_results):
        content_snippet = (
            r.get("text")
            or " ".join(r.get("highlights", []))
            or r.get("summary")
            or "No content available."
        )[:1500]

        resumes_text += (
            f"\n--- RESUME {i+1} ---\n"
            f"Title: {r.get('title', 'N/A')}\n"
            f"URL: {r.get('url', 'N/A')}\n"
            f"Author: {r.get('author', 'N/A')}\n"
            f"Content:\n{content_snippet}\n"
        )

    system_prompt = (
        "You are an expert HR resume screener. You will be given a job description and "
        "a list of candidate resumes/profiles found online. For EACH resume, output a JSON "
        "object with these fields:\n"
        '  - "candidate_name": the candidate\'s name (extract from content, or "Unknown")\n'
        '  - "title": the resume/profile title\n'
        '  - "url": the URL of the resume\n'
        '  - "score": an integer 0-100 indicating how well this candidate matches the job\n'
        '  - "reasoning": 1-2 sentence explanation of the score\n'
        '  - "key_skills": a list of matched skills\n'
        '  - "summary": a brief summary of the candidate\n\n'
        "You MUST first think step-by-step and write your reasoning inside <think>...</think> tags. "
        "After your <think> tags, you must output ONLY a valid JSON array of these objects, "
        "sorted by score descending. No markdown or extra text outside the tags or JSON."
    )

    user_prompt = (
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"RESUMES TO EVALUATE:\n{resumes_text}"
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 4096,
    }

    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=120)

        if resp.status_code != 200:
            error_msg = f"Groq API returned {resp.status_code}: {resp.text[:300]}"
            log_action("Groq Scoring", "FAILED", error_msg)
            return {"success": False, "scored_resumes": [], "error": error_msg}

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

        scored = json.loads(raw_content)

        if isinstance(scored, dict):
            scored = [scored]

        log_action(
            "Groq Scoring",
            "COMPLETED",
            f"Successfully scored {len(scored)} resumes. "
            f"Top score: {scored[0]['score'] if scored else 'N/A'}",
        )
        return {"success": True, "scored_resumes": scored, "error": None}

    except json.JSONDecodeError as e:
        error_msg = f"Failed to parse Groq response as JSON. Ex:{str(e)}\nRes:{raw_content[:200]}"
        log_action("Groq Scoring", "FAILED", error_msg)
        return {"success": False, "scored_resumes": [], "error": error_msg}

    except Exception as e:
        error_msg = f"Unexpected error during Groq scoring: {str(e)}"
        log_action("Groq Scoring", "FAILED", error_msg)
        return {"success": False, "scored_resumes": [], "error": error_msg}
