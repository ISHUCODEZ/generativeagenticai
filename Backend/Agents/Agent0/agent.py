# Agent 0 — HR Dashboard Conversational Chatbot
# Provides an interactive chat interface powered by Groq LLM.
# The LLM receives a live data snapshot from all databases on every turn,
# giving it complete up-to-date awareness of the recruitment pipeline.

import json
import re
import requests
from datetime import datetime

from Agents.Agent0.tools import (
    get_full_context_snapshot,
    get_pipeline_status,
    get_agent_logs,
    get_screened_resumes,
    get_candidates_in_queue,
    get_responders,
    get_selected_candidates,
    get_agent_statistics,
    log_action,
)

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TOOL DEFINITIONS — described to the LLM for function-calling
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AVAILABLE_TOOLS = {
    "get_pipeline_status": {
        "description": "Returns real-time counts of candidates at every stage: screened resumes, candidates in queue, responders, selected candidates, and total logs.",
        "fn": get_pipeline_status,
    },
    "get_agent_logs": {
        "description": "Fetch recent log entries. Pass agent_name='Agent1' to filter by agent, or leave empty for all agents. Pass limit to control how many rows.",
        "fn": get_agent_logs,
    },
    "get_screened_resumes": {
        "description": "Fetch recently screened resumes with candidate names, scores, key skills, and reasoning. Pass limit to control how many.",
        "fn": get_screened_resumes,
    },
    "get_candidates_in_queue": {
        "description": "Fetch candidates currently waiting in the Candidate queue (contact extracted, not yet emailed).",
        "fn": get_candidates_in_queue,
    },
    "get_responders": {
        "description": "Fetch candidates who clicked the responder link and showed interest.",
        "fn": get_responders,
    },
    "get_selected_candidates": {
        "description": "Fetch candidates who passed the AI interview and were selected.",
        "fn": get_selected_candidates,
    },
    "get_agent_statistics": {
        "description": "Returns per-agent action counts with success/failure breakdowns from Master.dB.",
        "fn": get_agent_statistics,
    },
}


def _build_system_prompt(snapshot: dict) -> str:
    """
    Build a detailed system prompt that gives the LLM full context about
    the recruitment pipeline and the available tools.
    """
    return f"""You are Agent 0 — the HR Dashboard Assistant for an AI-powered recruitment automation system.

You are chatting with an HR professional who wants real-time updates about the automated recruitment pipeline.

## YOUR ROLE
- You are a helpful, professional assistant who reports on the recruitment pipeline status.
- You answer questions about candidates, agents, scores, logs, and pipeline health.
- You speak clearly and concisely. Use bullet points and formatting when helpful.
- If the HR asks about specific candidates, look them up from the data you have.
- If you don't have enough data, say so honestly.

## THE PIPELINE ARCHITECTURE
The recruitment system consists of 4 autonomous agents:

1. **Agent 1 — Resume Screener**: Searches for public resumes using Exa API, scores them using Groq AI against a job description. Results → Resume.dB
2. **Agent 2 — Contact Extractor**: Pops candidates from Resume.dB (FIFO), uses Exa to find contact details (email, GitHub, LinkedIn, portfolio). Results → Candidate.dB  
3. **Agent 3 — Email Generator**: Pops candidates from Candidate.dB, drafts personalized outreach emails via Groq, embeds a responder link. Clicks → Responder.dB
4. **Agent 4 — AI Interviewer**: When a candidate clicks their responder link, they enter an AI-powered interview chat. Agent 4 evaluates them strictly. Passed → selected-candidate.dB

Agents 2 and 3 run as background daemon threads, continuously polling their queues.
All actions are logged in Master.dB.

## CURRENT LIVE DATA SNAPSHOT
{json.dumps(snapshot, indent=2, default=str)}

## ANSWERING INSTRUCTIONS
- Use the live data above to answer questions.  
- When the HR asks about a specific topic (e.g., "how many resumes were screened?"), pull the number from the snapshot.
- If the HR asks for detailed candidate info, list the candidates from the relevant section.
- Be proactive: if the data reveals something noteworthy (e.g., a candidate scored 0, or an agent has many failures), mention it.
- Use clear formatting with Markdown.
- Do NOT fabricate data. Only report what is in the snapshot.

You MUST first think step-by-step and write your reasoning inside <think>...</think> tags.
After your <think> tags, output only the final response text to show the HR user. No JSON wrapper needed — just natural conversational text with markdown formatting.
"""


def handle_chat(chat_history: list, new_message: str, config: dict) -> dict:
    """
    Process a chat turn from the HR user.
    
    1. Fetches a fresh data snapshot from all databases.
    2. Builds a system prompt with the live data.
    3. Sends the full conversation history + new message to Groq.
    4. Returns the assistant's response.
    
    Args:
        chat_history: List of {"role": "user"|"assistant", "content": "..."}
        new_message: The HR user's latest message
        config: {"groq_api_key": ..., "groq_model": ...}
    
    Returns:
        {"success": bool, "response": str, "error": str|None}
    """
    groq_api_key = config.get("groq_api_key", "")
    model = config.get("groq_model", "qwen/qwen3-32b")

    if not groq_api_key:
        return {"success": False, "response": "", "error": "GROQ_API_KEY is not set."}

    log_action("Chat", "STARTED", f"HR asked: {new_message[:120]}...")

    # 1. Fresh snapshot on every turn for real-time awareness
    try:
        snapshot = get_full_context_snapshot()
    except Exception as e:
        snapshot = {"error": f"Failed to fetch snapshot: {str(e)}"}

    # 2. Build messages
    system_prompt = _build_system_prompt(snapshot)
    messages = [{"role": "system", "content": system_prompt}]

    # Add conversation history
    for msg in chat_history:
        messages.append({
            "role": msg.get("role", "user"),
            "content": msg.get("content", ""),
        })

    # Add the new user message
    messages.append({"role": "user", "content": new_message})

    # 3. Call Groq
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 2048,
    }

    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=60)

        if resp.status_code != 200:
            error_msg = f"Groq API returned {resp.status_code}: {resp.text[:300]}"
            log_action("Chat", "FAILED", error_msg)
            return {"success": False, "response": "", "error": error_msg}

        data = resp.json()
        raw_content = data["choices"][0]["message"]["content"].strip()

        # Strip <think> tags
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL)
        response_text = raw_content.strip()

        if not response_text:
            response_text = "I apologize, I wasn't able to formulate a response. Could you please rephrase your question?"

        log_action("Chat", "COMPLETED", f"Responded to HR query successfully.")
        return {"success": True, "response": response_text, "error": None}

    except requests.exceptions.Timeout:
        error_msg = "Groq API request timed out."
        log_action("Chat", "FAILED", error_msg)
        return {"success": False, "response": "", "error": error_msg}

    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        log_action("Chat", "FAILED", error_msg)
        return {"success": False, "response": "", "error": error_msg}


# Global memory for the background daemon to avoid spamming the log
_last_counts = {
    "agent_logs": -1,
    "screened_resumes": -1,
    "candidates_in_queue": -1,
    "responders": -1,
    "selected": -1
}

def monitor_pipeline(config: dict) -> dict:
    """
    Runs autonomously in the background. It polls the database counts,
    and if there is meaningful new activity across the pipeline,
    it triggers an LLM generation step to create a system summary
    and logs it in Master.dB.
    """
    global _last_counts
    
    try:
        status = get_pipeline_status()
    except Exception as e:
        return {"success": False, "error": str(e), "status": "db_error"}

    current = {
        "agent_logs": status.get("master_db", {}).get("total_logs", 0),
        "screened_resumes": status.get("resume_db", {}).get("screened_resumes", 0),
        "candidates_in_queue": status.get("candidate_db", {}).get("candidates_in_queue", 0),
        "responders": status.get("responder_db", {}).get("total_responders", 0),
        "selected": status.get("selected_db", {}).get("selected_candidates", 0),
    }

    # Initialize at first run
    if _last_counts["agent_logs"] == -1:
        _last_counts = current
        log_action("Monitor Initialization", "COMPLETED", "Agent 0 background parallel monitor started.")
        return {"success": True, "status": "initialized"}

    # Check if anything structural changed (ignore agent_logs growing to avoid recursion from its own logs, focus on data movement)
    changed = False
    for key in ["screened_resumes", "candidates_in_queue", "responders", "selected"]:
        if current[key] != _last_counts[key]:
            changed = True
            break
            
    if not changed:
        return {"success": True, "status": "no_change"}
        
    # Data has moved! Let's generate a proactive insight.
    _last_counts = current
    
    groq_api_key = config.get("groq_api_key", "")
    model = config.get("groq_model", "qwen/qwen3-32b")
    if not groq_api_key:
         return {"success": False, "error": "No API key"}

    system_prompt = (
        "You are Agent 0, the HR Dashboard Assistant. You are currently running in autonomous background monitoring mode.\n"
        "Look at the pipeline snapshot counts below. The state has recently changed.\n"
        f"NEW STATE:\n- Screened Resumes: {current['screened_resumes']}\n- Candidates Pending Email: {current['candidates_in_queue']}\n"
        f"- Responders Clicked: {current['responders']}\n- Selected After Interview: {current['selected']}\n\n"
        "Write a very brief 2-sentence autonomous status report on the recruitment pipeline. "
        "Just output the sentences. NO <think> tags, NO markdown blocks."
    )
    
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}],
        "temperature": 0.4,
        "max_tokens": 150,
    }
    
    try:
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=60)
        data = resp.json()
        raw_content = data["choices"][0]["message"]["content"].strip()
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL).strip()
        
        # Log this autonomous insight
        log_action("System Health Insight", "COMPLETED", raw_content)
        return {"success": True, "status": "insight_generated", "insight": raw_content}
        
    except Exception as e:
        return {"success": False, "error": str(e), "status": "llm_error"}
