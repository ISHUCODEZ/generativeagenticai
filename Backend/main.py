# Backend — Flask API Server
# Central entry point that exposes all agents as REST endpoints.

import os
import sys
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

# ── Paths & env ──
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(BACKEND_DIR / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MODEL_NAME   = os.getenv("MODEL_NAME", "qwen/qwen3-32b")
MODEL_ID     = os.getenv("MODEL_ID", "qwen/qwen3-32b")
EXA_API_KEY  = os.getenv("EXA_API_KEY", "")

# ── Flask app ──
app = Flask(__name__)
CORS(app)  # allow Streamlit or any frontend to call

AUTOMATION_RUNNING = True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  HEALTH CHECK
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "agents": ["agent0", "agent1", "agent2", "agent3", "agent4"]})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  AGENT 1 — Resume Screener
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/agent1/screen", methods=["POST"])
def agent1_screen():
    """
    POST JSON body:
    {
        "job_description": "...",
        "num_resumes": 10
    }
    """
    from Agents.Agent1.agent import run_agent

    data = request.get_json(force=True)
    job_description = data.get("job_description", "")
    num_resumes     = data.get("num_resumes", 10)

    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model":   MODEL_NAME or MODEL_ID or "qwen3-32b",
        "exa_api_key":  EXA_API_KEY,
    }

    result = run_agent(job_description, num_resumes, config)
    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@app.route("/api/agent1/logs", methods=["GET"])
def agent1_logs():
    """Return the most recent Agent1 log rows."""
    from Agents.Agent1.tools import get_recent_logs
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": get_recent_logs(limit)})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Placeholder routes for other agents
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/agent0/chat", methods=["POST"])
def agent0_chat():
    """
    POST JSON body:
    {
        "history": [{"role": "user"|"assistant", "content": "..."}],
        "new_message": "What's the pipeline status?"
    }
    """
    from Agents.Agent0.agent import handle_chat

    data = request.get_json(force=True)
    chat_history = data.get("history", [])
    new_message = data.get("new_message", "")

    if not new_message.strip():
        return jsonify({"success": False, "response": "", "error": "Empty message"}), 400

    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model":   MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
    }

    result = handle_chat(chat_history, new_message, config)
    status_code = 200 if result.get("success") else 500
    return jsonify(result), status_code


@app.route("/api/agent0/logs", methods=["GET"])
def agent0_logs():
    """Return the most recent Agent0 log rows."""
    from Agents.Agent0.tools import get_agent_logs
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": get_agent_logs("Agent0", limit)})


@app.route("/api/agent0/status", methods=["GET"])
def agent0_pipeline_status():
    """Return the full pipeline status overview."""
    from Agents.Agent0.tools import get_pipeline_status
    return jsonify(get_pipeline_status())

@app.route("/api/agent0/chat", methods=["POST"])
def agent0_chat_interface():
    """Interactive HR Chatbot endpoint for Agent 0."""
    from Agents.Agent0.agent import handle_chat
    data = request.get_json(force=True)
    history = data.get("history", [])
    new_message = data.get("new_message", "")
    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model": MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
    }
    result = handle_chat(history, new_message, config)
    return jsonify(result)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  DATABASE VIEWING ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/db/<db_name>", methods=["GET"])
def get_db_data(db_name):
    """Fetch raw contents from specific databases for the 3D dashboard."""
    limit = request.args.get("limit", 50, type=int)
    from Agents.Agent0.tools import (
        get_agent_logs, get_screened_resumes, get_candidates_in_queue,
        get_responders, get_selected_candidates
    )
    
    if db_name == "master":
        data = get_agent_logs(limit=limit)
    elif db_name == "resume":
        data = get_screened_resumes(limit=limit)
    elif db_name == "candidate":
        data = get_candidates_in_queue(limit=limit)
    elif db_name == "responder":
        data = get_responders(limit=limit)
    elif db_name == "selected":
        data = get_selected_candidates(limit=limit)
    else:
        return jsonify({"error": "Unknown database."}), 404
        
    return jsonify({"db": db_name, "data": data})

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  AGENT 2 — Queue Processor (Candidate info extractor)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/agent2/process_queue", methods=["POST"])
def agent2_process_queue():
    """Trigger Agent 2 to pop ONE candidate from Resume.dB and extract contact info."""
    from Agents.Agent2.agent import process_queue
    
    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model":   MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
        "exa_api_key":  EXA_API_KEY,
    }

    result = process_queue(config)
    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code

@app.route("/api/agent2/logs", methods=["GET"])
def agent2_logs():
    """Return the most recent Agent2 log rows."""
    from Agents.Agent2.tools import get_recent_logs
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": get_recent_logs(limit)})

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  AGENT 3 — Outreach & Email Generator
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/agent3/process_queue", methods=["POST"])
def agent3_process_queue():
    """Trigger Agent 3 to pop ONE candidate from Candidate.dB and draft an email."""
    from Agents.Agent3.agent import process_queue
    
    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model":   MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
    }

    result = process_queue(config)
    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code

@app.route("/api/agent3/logs", methods=["GET"])
def agent3_logs():
    """Return the most recent Agent3 log rows."""
    from Agents.Agent3.tools import get_recent_logs
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": get_recent_logs(limit)})

@app.route("/api/respond", methods=["GET"])
def handle_responder():
    """The responder link clicked by candidate is routed here."""
    from flask import render_template
    from Agents.Agent3.tools import save_responder
    from Agents.Agent4.agent import start_interview_session

    token = request.args.get("token")
    if not token:
        return "Invalid link: No token provided.", 400
    
    # Check token validity and expiration
    session_info = start_interview_session(token)
    if not session_info.get("valid"):
        return f"<h1>Link Expired or Invalid</h1><p>{session_info.get('reason')}</p>", 400

    # Record their interest in Responder.dB
    save_responder(session_info["data"])
    
    # Show the Chat Interface for Agent 4
    return render_template("interview.html")

@app.route("/api/agent4/chat", methods=["POST"])
def agent4_chat():
    """Handles conversational turns from the Candidate through the Agent 4 Interview interface."""
    from Agents.Agent4.agent import handle_chat_turn
    
    data = request.get_json(force=True)
    token = data.get("token")
    history = data.get("history", [])
    new_msg = data.get("new_message", "")
    tab_switched = data.get("tab_switched", False)
    # Load prompt from config if available
    hr_system_prompt = "Our company expects very precise technical knowledge. We have zero tolerance for candidates lying about their resume. Plagiarism or looking up answers is an immediate failure."
    config_path = Path(__file__).parent / "hr_config.json"
    if config_path.exists():
        try:
            with open(config_path, "r") as f:
                import json as json_mod
                cfg = json_mod.load(f)
                if cfg.get("agent4_prompt"):
                    hr_system_prompt = cfg["agent4_prompt"]
        except Exception:
            pass

    config = {
        "groq_api_key": GROQ_API_KEY,
        "groq_model":   MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
    }

    result = handle_chat_turn(token, history, new_msg, tab_switched, hr_system_prompt, config)
    return jsonify(result), 200

@app.route("/api/agent4/config", methods=["POST"])
def agent4_config():
    """Endpoint for HR to set Agent 4's system prompt from the 3D dashboard."""
    data = request.get_json(force=True)
    prompt = data.get("hr_system_prompt", "")
    
    config_path = Path(__file__).parent / "hr_config.json"
    cfg = {}
    if config_path.exists():
        import json as json_mod
        try:
            with open(config_path, "r") as f:
                cfg = json_mod.load(f)
        except:
            pass
            
    cfg["agent4_prompt"] = prompt
    import json as json_mod
    with open(config_path, "w") as f:
        json_mod.dump(cfg, f)
        
    return jsonify({"success": True}), 200

@app.route("/api/agent4/logs", methods=["GET"])
def agent4_logs():
    """Return the most recent Agent 4 log rows."""
    from Agents.Agent4.tools import get_recent_logs
    limit = request.args.get("limit", 50, type=int)
    return jsonify({"logs": get_recent_logs(limit)})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Run & Background Workers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/toggle", methods=["POST"])
def toggle_automation():
    global AUTOMATION_RUNNING
    data = request.get_json(force=True)
    if "running" in data:
        AUTOMATION_RUNNING = bool(data["running"])
    return jsonify({"success": True, "automation_running": AUTOMATION_RUNNING})

@app.route("/api/toggle_status", methods=["GET"])
def toggle_status():
    global AUTOMATION_RUNNING
    return jsonify({"automation_running": AUTOMATION_RUNNING})
if __name__ == "__main__":
    import threading
    import time
    
    def agent2_worker():
        from Agents.Agent2.agent import process_queue
        config = {
            "groq_api_key": GROQ_API_KEY,
            "groq_model": MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
            "exa_api_key": EXA_API_KEY,
        }
        while True:
            global AUTOMATION_RUNNING
            if not AUTOMATION_RUNNING:
                time.sleep(2)
                continue
            try:
                res = process_queue(config)
                # If queue is empty, wait 10 seconds before polling again
                if res and res.get("queue_empty"):
                    time.sleep(10)
                else:
                    # Give it a small 2-second sleep before processing the next candidate so they work in parallel quietly
                    time.sleep(2)
            except Exception as e:
                time.sleep(15)

    def agent3_worker():
        from Agents.Agent3.agent import process_queue
        config = {
            "groq_api_key": GROQ_API_KEY,
            "groq_model": MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
        }
        while True:
            global AUTOMATION_RUNNING
            if not AUTOMATION_RUNNING:
                time.sleep(2)
                continue
            try:
                res = process_queue(config)
                # Same polling strategy as Agent 2: Wait 10s if empty, otherwise 2s
                if res and res.get("queue_empty"):
                    time.sleep(10)
                else:
                    time.sleep(2)
            except Exception as e:
                time.sleep(15)

    def agent0_worker():
        from Agents.Agent0.agent import monitor_pipeline
        config = {
            "groq_api_key": GROQ_API_KEY,
            "groq_model": MODEL_NAME or MODEL_ID or "qwen/qwen3-32b",
        }
        while True:
            global AUTOMATION_RUNNING
            if not AUTOMATION_RUNNING:
                time.sleep(2)
                continue
            try:
                monitor_pipeline(config)
                # Sleep for 30 seconds before checking the database again
                time.sleep(30)
            except Exception as e:
                time.sleep(30)

    # To avoid threads duplicating due to Flask's auto-reloader sub-process
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        threading.Thread(target=agent0_worker, daemon=True).start()
        threading.Thread(target=agent2_worker, daemon=True).start()
        threading.Thread(target=agent3_worker, daemon=True).start()
        print("[server] Started parallel background threads for Agents 0, 2, and 3.")

    print(f"[server] GROQ model : {MODEL_NAME}")
    print(f"[server] EXA key    : {EXA_API_KEY[:8]}..." if EXA_API_KEY else "[server] EXA key    : NOT SET")
    app.run(host="0.0.0.0", port=5000, debug=True)
