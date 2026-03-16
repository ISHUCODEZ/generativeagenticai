import time
import requests
import sqlite3

BASE_URL = "http://127.0.0.1:5000"

def test_rest_of_pipeline():
    print("\n--- [2] Watching Background Workers (Agents 2, 3, 0) ---")
    print("Checking Queue status every 10 seconds...")
    for i in range(6):
        status_req = requests.get(f"{BASE_URL}/api/agent0/status")
        status = status_req.json()
        print(f"[{i*10}s] Pipeline Status:")
        print(f"   Resume.dB (Waiting for Agent 2): {status['resume_db']['screened_resumes']}")
        print(f"   Candidate.dB (Waiting for Agent 3): {status['candidate_db']['candidates_in_queue']}")
        print(f"   Responder.dB (Emails sent, waiting for Candidate click): {status['responder_db']['total_responders']}")
        
        # If no more candidates in queues and some responders arrived, we can proceed
        if status['resume_db']['screened_resumes'] == 0 and status['candidate_db']['candidates_in_queue'] == 0 and status['responder_db']['total_responders'] > 0:
            print("🚀 Queues processed!")
            break
        time.sleep(10)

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
                print("✅ Interview initialized successfully.")
                
                print("\n--- [5] Simulating Candidate Chat to Agent 4 ---")
                token = link.split('token=')[1]
                chat_payload = {
                    "token": token,
                    "history": [],
                    "new_message": "Hello! I am a very experienced React Web Developer and I would like to join your team.",
                    "tab_switched": False
                }
                chat_req = requests.post(f"{BASE_URL}/api/agent4/chat", json=chat_payload)
                chat_res = chat_req.json()
                print("🤖 Agent 4 Reply:")
                print(chat_res.get('response_text'))
                print("Status:", chat_res.get('interview_status'))
                
                print("\n--- Checking Updated Responder Status ---")
                status_req = requests.get(f"{BASE_URL}/api/agent0/status")
                print("Selected Candidate counts:", status_req.json()['selected_db']['selected_candidates'])
            else:
                print(f"❌ Failed to click link: {resp.status_code}")
        else:
            print("❌ No responder link found in logs.")
    except Exception as e:
         print("Error testing Agent 4:", e)

if __name__ == "__main__":
    test_rest_of_pipeline()
