# Agent 1 — Resume Screener
# Accepts a job description (natural language) and number of resumes to screen.
# Autonomously searches for resumes via Exa, scores them via Groq, and saves results.

import os
import sys
from datetime import datetime
from pathlib import Path

# Ensure the Backend directory is on sys.path so we can import tools
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from Agents.Agent1.tools import (
    exa_search_resumes,
    groq_score_resumes,
    log_action,
    save_screened_resumes,
    get_recent_logs,
    _init_databases,
)


def run_agent(job_description: str, num_resumes: int, config: dict) -> dict:
    """
    Main entry point for Agent 1 - Resume Screener.

    Parameters
    ----------
    job_description : str
        Natural-language description of the role the HR wants to hire for.
    num_resumes : int
        How many resumes to search for and screen.
    config : dict
        Must contain:
            - groq_api_key   : str
            - groq_model     : str  (e.g. "qwen3-32b")
            - exa_api_key    : str

    Returns
    -------
    dict with keys:
        - success           : bool
        - message           : str   (human-readable summary)
        - filtered_resumes  : list  (scored resume dicts, sorted best-first)
        - num_searched      : int   (how many raw results Exa returned)
        - num_screened      : int   (how many made it through Groq scoring)
        - logs              : list  (activity log entries for this run)
        - error             : str | None
    """
    _init_databases()

    groq_api_key = config.get("groq_api_key", "")
    groq_model   = config.get("groq_model", "qwen3-32b")
    exa_api_key  = config.get("exa_api_key", "")

    # ── Validation ──
    if not job_description or not job_description.strip():
        return _error_response("Job description cannot be empty.")

    if num_resumes < 1 or num_resumes > 100:
        return _error_response("Number of resumes must be between 1 and 100.")

    if not groq_api_key:
        return _error_response("GROQ_API_KEY is missing. Set it in Backend/.env")

    if not exa_api_key:
        return _error_response("EXA_API_KEY is missing. Set it in Backend/.env")

    # ── Step 1: Log start ──
    log_action(
        "Screening Pipeline",
        "STARTED",
        f"Screening {num_resumes} resumes for: {job_description[:120]}...",
    )

    # ── Step 2: Search with Exa ──
    search_result = exa_search_resumes(
        exa_api_key=exa_api_key,
        job_description=job_description,
        num_results=num_resumes,
    )

    if not search_result["success"]:
        log_action("Screening Pipeline", "FAILED", search_result["error"])
        return _error_response(search_result["error"])

    raw_results = search_result["results"]
    if not raw_results:
        msg = "Exa search returned 0 results. Try broadening the job description."
        log_action("Screening Pipeline", "COMPLETED", msg)
        return {
            "success": True,
            "message": msg,
            "filtered_resumes": [],
            "num_searched": 0,
            "num_screened": 0,
            "logs": get_recent_logs(20),
            "error": None,
        }

    # ── Step 3: Score with Groq ──
    score_result = groq_score_resumes(
        groq_api_key=groq_api_key,
        model=groq_model,
        job_description=job_description,
        exa_results=raw_results,
    )

    if not score_result["success"]:
        log_action("Screening Pipeline", "FAILED", score_result["error"])
        return _error_response(score_result["error"])

    scored_resumes = score_result["scored_resumes"]

    # Sort by score descending (just in case the LLM didn't)
    scored_resumes.sort(key=lambda x: x.get("score", 0), reverse=True)

    # ── Step 4: Persist results ──
    save_screened_resumes(scored_resumes, job_description)

    summary = (
        f"Successfully screened {len(scored_resumes)} resumes. "
        f"Top score: {scored_resumes[0].get('score', 'N/A') if scored_resumes else 'N/A'}. "
        f"Lowest score: {scored_resumes[-1].get('score', 'N/A') if scored_resumes else 'N/A'}."
    )
    log_action("Screening Pipeline", "COMPLETED", summary)

    return {
        "success": True,
        "message": summary,
        "filtered_resumes": scored_resumes,
        "num_searched": len(raw_results),
        "num_screened": len(scored_resumes),
        "logs": get_recent_logs(20),
        "error": None,
    }


def _error_response(error_msg: str) -> dict:
    """Helper to build a standardised error dict."""
    return {
        "success": False,
        "message": error_msg,
        "filtered_resumes": [],
        "num_searched": 0,
        "num_screened": 0,
        "logs": get_recent_logs(20),
        "error": error_msg,
    }
