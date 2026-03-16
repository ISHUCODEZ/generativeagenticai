# Agent 2 — Contact Detail Extractor & Matching
# Checks Resume.dB (in a FIFO queue manner) for screened resumes.
# Using Exa and Groq, extracts full contact details (email, phone, github) and saves them in Candidate.dB.

import os
import sys
from datetime import datetime
from pathlib import Path

# Ensure the Backend directory is on sys.path so we can import tools
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from Agents.Agent2.tools import (
    pop_resume_queue,
    exa_search_contact_info,
    groq_extract_details,
    save_candidate_contact,
    log_action,
    get_recent_logs,
    _init_databases,
)


def process_queue(config: dict) -> dict:
    """
    Main entry point for Agent 2. It pulls the oldest candidate from Resume.dB
    and attempts to find their contact information, saving it to Candidate.dB.
    This executes only ONE candidate at a time to represent a single queue processing step.
    
    Parameters
    ----------
    config : dict
        Must contain:
            - groq_api_key   : str
            - groq_model     : str  (e.g. "qwen3-32b")
            - exa_api_key    : str

    Returns
    -------
    dict with keys:
        - success           : bool
        - message           : str
        - candidate_data    : dict | None
        - queue_empty       : bool
        - logs              : list
        - error             : str | None
    """
    _init_databases()
    
    groq_api_key = config.get("groq_api_key", "")
    groq_model   = config.get("groq_model", "qwen/qwen3-32b")
    exa_api_key  = config.get("exa_api_key", "")

    if not groq_api_key:
        return _error_response("GROQ_API_KEY is missing. Set it in Backend/.env")
    if not exa_api_key:
        return _error_response("EXA_API_KEY is missing. Set it in Backend/.env")

    # ── Step 1: Pop candidate from Resume.dB queue ──
    candidate_info = pop_resume_queue()
    if not candidate_info:
        msg = "Queue is empty. Waiting for new candidates from Agent 1."
        return {
            "success": True,
            "message": msg,
            "candidate_data": None,
            "queue_empty": True,
            "logs": get_recent_logs(10),
            "error": None,
        }

    c_name = candidate_info.get("candidate_name", "Unknown")
    c_title = candidate_info.get("title", "")
    
    log_action(
        "Agent 2 Lifecycle",
        "STARTED",
        f"Processing candidate off the queue: {c_name} ({candidate_info.get('score')} pts)"
    )

    # ── Step 2: Use Exa to find their Contact Details / Socials ──
    exa_res = exa_search_contact_info(exa_api_key, c_name, c_title)
    if not exa_res["success"]:
        log_action("Agent 2 Lifecycle", "FAILED", exa_res["error"])
        return _error_response(f"Exa search failed: {exa_res['error']}")
        
    exa_data = exa_res["results"]

    # ── Step 3: Use Groq to extract structured Data ──
    groq_res = groq_extract_details(groq_api_key, groq_model, candidate_info, exa_data)
    if not groq_res["success"]:
        log_action("Agent 2 Lifecycle", "FAILED", groq_res["error"])
        return _error_response(f"Groq extraction failed: {groq_res['error']}")
        
    extracted_data = groq_res["data"]
    
    # Merge existing candidate_info with the newly extracted data
    final_data = {
        "candidate_name": c_name,
        "title": c_title,
        "url": candidate_info.get("url", ""),
        "email": extracted_data.get("email", "Not Found"),
        "phone": extracted_data.get("phone", "Not Found"),
        "github": extracted_data.get("github", "Not Found"),
        "portfolio": extracted_data.get("portfolio", "Not Found"),
        "score": candidate_info.get("score", 0),
        "job_description": candidate_info.get("job_description", ""),
        "key_skills": candidate_info.get("key_skills", "")
    }

    # ── Step 4: Persist to Candidate.dB ──
    save_candidate_contact(final_data)

    summary = f"Successfully processed {c_name} and saved to Candidate.dB"
    log_action("Agent 2 Lifecycle", "COMPLETED", summary)

    return {
        "success": True,
        "message": summary,
        "candidate_data": final_data,
        "queue_empty": False,
        "logs": get_recent_logs(10),
        "error": None,
    }


def _error_response(error_msg: str) -> dict:
    """Helper to build a standardised error dict."""
    return {
        "success": False,
        "message": error_msg,
        "candidate_data": None,
        "queue_empty": False,
        "logs": get_recent_logs(10),
        "error": error_msg,
    }
