import time
import requests
import sqlite3
import os

BASE_URL = "http://127.0.0.1:5000"

def wait_for_server():
    print("Waiting for server to start...")
    for _ in range(15):
        try:
            r = requests.get(f"{BASE_URL}/")
            if r.status_code == 200:
                print("✅ Server is up!")
                return True
        except:
            pass
        time.sleep(2)
    print("❌ Server failed to start.")
    return False

def test_pipeline():
    print("\n--- [1] Triggering Agent 1 (HR Input) ---")
    payload = {
        "job_description": "Frontend Web Developer with React, JavaScript, HTML, and CSS. Strong UI/UX skills.",
        "num_resumes": 10
    }
    print("POST /api/agent1/screen -> Requesting 10 resumes...")
    r = requests.post(f"{BASE_URL}/api/agent1/screen", json=payload, timeout=200)
    res = r.json()
    print(f"Agent 1 returned: success={res.get('success')}. Found {len(res.get('scored_resumes', []))} scored resumes.")
    
    print("\n--- [2] Watching Background Workers (Agents 2, 3, 0) ---")
    print("Waiting 60 seconds to allow the Queues to process in parallel...")
    for i in range(6):
        time.sleep(10)
        status_req = requests.get(f"{BASE_URL}/api/agent0/status")
        status = status_req.json()
        print(f"[{i*10}s] Pipeline Status:")
        print(f"   Resume.dB (Waiting for Agent 2): {status['resume_db']['screened_resumes']}")
        print(f"   Candidate.dB (Waiting for Agent 3): {status['candidate_db']['candidates_in_queue']}")
        print(f"   Responder.dB (Emails sent, waiting for Candidate click): {status['responder_db']['total_responders']}")

    print("\n--- [3] Checking for Generated Responder Links via Database ---")
    try:
        conn = sqlite3.connect('Databases/Master.dB')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT details FROM agent_logs WHERE agent='Agent3' AND details LIKE '%Link:%' ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
        conn.close()
        
        if row:
            details = row['details']
            link = details.split('Link: ')[1].strip()
            print(f"✅ Extracted link from logs: {link}")
            
            print("\n--- [4] Simulating Candidate Clicking Link (Agent 4 Interview Initialization) ---")
            print(f"GET {link}")
            resp = requests.get(link)
            if resp.status_code == 200:
                print("✅ Interview initialized successfully (HTML interface loaded).")
                
                print("\n--- [5] Simulating Candidate Chat to Agent 4 ---")
                token = link.split('token=')[1]
                chat_payload = {
                    "token": token,
                    "history": [],
                    "new_message": "Hello! I received your email and am excited about the Frontend Web Developer position. I have 3 years of React experience.",
                    "tab_switched": False
                }
                chat_req = requests.post(f"{BASE_URL}/api/agent4/chat", json=chat_payload)
                chat_res = chat_req.json()
                print("🤖 Agent 4 Reply:")
                print(chat_res.get('response_text'))
                print("Status:", chat_res.get('interview_status'))
            else:
                print(f"❌ Failed to click link: {resp.status_code}")
        else:
            print("❌ No responder link found in logs yet. They might still be generating.")
    except Exception as e:
         print("Error testing Agent 4:", e)

if __name__ == "__main__":
    if wait_for_server():
        test_pipeline()
