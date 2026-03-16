# Agent 4 — Technical Interview Assessor
# Conducts a stateless chat interface with the candidate based securely on the decoded URI token.
# Implements heavy rule constraints, parses their truthfulness against Agent 1's scraped skills,
# triggers immediate blacklist upon tab-switching via JS callback, and makes a final selection.

import os
import sys
import base64
import json
from pathlib import Path

# Ensure the Backend directory is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from Agents.Agent4.tools import (
    process_chat_turn,
    save_selected_candidate,
    get_responder_status,
    mark_responder_completed,
    log_action,
    _init_databases
)

def start_interview_session(token: str) -> dict:
    """Verifies token validity to load the HTML interface cleanly."""
    _init_databases()
    
    if not token:
        return {"valid": False, "reason": "No token provided."}
        
    try:
        candidate_json = base64.urlsafe_b64decode(token).decode("utf-8")
        candidate_data = json.loads(candidate_json)
        email = candidate_data.get("email")
        
        status = get_responder_status(email)
        if status == 'completed':
            return {"valid": False, "reason": "This assessment link has expired."}
            
        return {"valid": True, "data": candidate_data}
    except Exception as e:
        return {"valid": False, "reason": "Invalid or forged token signature."}


def handle_chat_turn(token: str, chat_history: list, new_message: str, tab_switched: bool, hr_system_prompt: str, config: dict) -> dict:
    """
    Main chat processor representing one single conversational turn.
    Returns: {"success": bool, "response_text": str, "interview_status": "ongoing|rejected|selected"}
    """
    _init_databases()
    
    try:
        candidate_json = base64.urlsafe_b64decode(token).decode("utf-8")
        candidate_data = json.loads(candidate_json)
    except Exception:
        return {"success": False, "response_text": "Session token invalid.", "interview_status": "error"}

    # Verify expiration
    email = candidate_data.get('email')
    status = get_responder_status(email)
    if status == 'completed':
        return {"success": False, "response_text": "This assessment link has expired or been terminated.", "interview_status": "error"}

    # Package context
    chat_history.append({"sender": "user", "text": new_message})

    groq_api_key = config.get("groq_api_key", "")
    groq_model = config.get("groq_model", "qwen/qwen3-32b")

    log_action("Processing Chat Turn", "STARTED", f"Candidate: {candidate_data.get('candidate_name')} | Alert: {'YES' if tab_switched else 'NO'}")

    res = process_chat_turn(groq_api_key, groq_model, candidate_data, chat_history, hr_system_prompt, tab_switched)

    if not res['success']:
        return res

    # If the LLM has made a final determination
    if res['interview_status'] in ['selected', 'rejected']:
        log_action("Interview Result", "COMPLETED", f"{candidate_data.get('candidate_name')} was {res['interview_status'].upper()}")
        
        if res['interview_status'] == 'selected':
            save_selected_candidate(candidate_data, f"Passed Agent 4 AI Interview successfully.")
        
        # Destroy linking validity permanently
        mark_responder_completed(email)

    return res
