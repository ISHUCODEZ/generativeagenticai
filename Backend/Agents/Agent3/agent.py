# Agent 3 — Outreach & Email Generator
# Checks Candidate.dB (FIFO format) for screened candidates.
# If an email is available, uses Groq to generate a customized outreach email
# referring to scraped skills and the JD. It includes a responder link.

import os
import sys
import base64
import json
from datetime import datetime
from pathlib import Path

# Ensure the Backend directory is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from Agents.Agent3.tools import (
    pop_candidate_queue,
    groq_generate_email,
    log_action,
    get_recent_logs,
    _init_databases,
)

def process_queue(config: dict) -> dict:
    """
    Main entry point for Agent 3. Pops the oldest candidate from Candidate.dB.
    If they have an email, generates an outreach email and returns it.
    """
    _init_databases()
    
    groq_api_key = config.get("groq_api_key", "")
    groq_model   = config.get("groq_model", "qwen/qwen3-32b")

    if not groq_api_key:
        return _error_response("GROQ_API_KEY is missing. Set it in Backend/.env")

    # ── Step 1: Pop candidate from Candidate.dB queue ──
    candidate_data = pop_candidate_queue()
    if not candidate_data:
        msg = "Queue is empty. Waiting for new candidates from Agent 2."
        return {
            "success": True,
            "message": msg,
            "candidate_data": None,
            "email_generated": None,
            "queue_empty": True,
            "logs": get_recent_logs(10),
            "error": None,
        }

    c_name = candidate_data.get("candidate_name", "Unknown")
    c_email = candidate_data.get("email", "")

    # Clean the email check
    valid_email = c_email and str(c_email) != "None" and "not found" not in str(c_email).lower()

    if not valid_email:
        log_action("Agent 3 Lifecycle", "COMPLETED", f"Candidate {c_name} has no valid email ({c_email}). Discarded from queue.")
        return {
            "success": True,
            "message": f"Candidate {c_name} popped but had no valid email.",
            "candidate_data": candidate_data,
            "email_generated": None,
            "queue_empty": False,
            "logs": get_recent_logs(10),
            "error": None,
        }

    log_action("Agent 3 Lifecycle", "STARTED", f"Crafting outreach email to {c_name} at {c_email}")

    # ── Step 2: Generate Responder Stateless Link ──
    # We serialize the candidate data into a token so the GET endpoint knows exactly who clicked without DB lookups
    candidate_json = json.dumps(candidate_data)
    token = base64.urlsafe_b64encode(candidate_json.encode('utf-8')).decode('utf-8')
    responder_link = f"http://127.0.0.1:5000/api/respond?token={token}"

    # ── Step 3: Groq Email Text Generating ──
    email_res = groq_generate_email(groq_api_key, groq_model, candidate_data, responder_link)
    
    if not email_res["success"]:
        log_action("Agent 3 Lifecycle", "FAILED", email_res["error"])
        return _error_response(f"Groq email generator failed: {email_res['error']}")

    email_text = email_res["email_text"]

    summary = f"Successfully drafted outreach email for {c_name}. Link: {responder_link}"
    log_action("Agent 3 Lifecycle", "COMPLETED", summary)

    # In a real environment, you would use smtplib here to send `email_text` to `c_email`
    
    return {
        "success": True,
        "message": summary,
        "candidate_data": candidate_data,
        "email_generated": email_text,
        "responder_link": responder_link,
        "queue_empty": False,
        "logs": get_recent_logs(10),
        "error": None,
    }

def _error_response(error_msg: str) -> dict:
    return {
        "success": False,
        "message": error_msg,
        "candidate_data": None,
        "email_generated": None,
        "queue_empty": False,
        "logs": get_recent_logs(10),
        "error": error_msg,
    }
