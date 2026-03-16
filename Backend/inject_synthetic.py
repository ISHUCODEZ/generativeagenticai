import sqlite3
import json
from datetime import datetime

DATABASES_DIR = "Databases"
RESUME_DB = f"{DATABASES_DIR}/Resume.dB"

def setup_synthetic_data():
    conn = sqlite3.connect(RESUME_DB)
    # Ensure table exists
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
    
    # 10 Synthetic Web Developer Resumes
    synthetic_resumes = [
        {"name": "Alice Developer", "title": "Senior Frontend Web Developer", "score": 95, "skills": ["React", "JavaScript", "CSS"], "url": "https://alice.dev"},
        {"name": "Bob Smith", "title": "React Engineer", "score": 88, "skills": ["React", "HTML5", "Redux"], "url": "https://bob.dev"},
        {"name": "Charlie C", "title": "Fullstack Web Dev", "score": 82, "skills": ["React", "Node", "JavaScript"], "url": "https://charlie.com"},
        {"name": "Diana Design", "title": "UI/UX Developer", "score": 90, "skills": ["CSS", "Figma", "React"], "url": "https://diana.dev"},
        {"name": "Evan E", "title": "Web Developer", "score": 75, "skills": ["JavaScript", "HTML", "CSS"], "url": "https://evan.net"},
        {"name": "Fiona Front", "title": "Frontend Software Engineer", "score": 89, "skills": ["React", "TypeScript", "Tailwind"], "url": "https://fiona.dev"},
        {"name": "George G", "title": "Junior Web Developer", "score": 60, "skills": ["HTML", "CSS", "jQuery"], "url": "https://george.co"},
        {"name": "Hannah H", "title": "React Native & Web Dev", "score": 85, "skills": ["React", "JavaScript", "Mobile"], "url": "https://hannah.app"},
        {"name": "Ian I", "title": "Lead Web Developer", "score": 98, "skills": ["React", "Next.js", "System Architecture"], "url": "https://ian.tech"},
        {"name": "Jackie J", "title": "Frontend Specialist", "score": 92, "skills": ["React", "CSS", "Storybook"], "url": "https://jackie.io"}
    ]

    jd = "Frontend Web Developer with React, JavaScript, HTML, and CSS. Strong UI/UX skills."
    ts = datetime.now().isoformat()

    print("Injecting 10 Synthetic Resumes into Resume.dB...")
    for r in synthetic_resumes:
        conn.execute(
            """INSERT INTO screened_resumes
               (timestamp, candidate_name, title, url, score, reasoning, key_skills, summary, job_description)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ts, r["name"], r["title"], r["url"], r["score"],
                "Matches requirements well.", json.dumps(r["skills"]),
                f"Synthetic profile for {r['name']}", jd
            )
        )
    conn.commit()
    conn.close()
    print("Injection complete!")

if __name__ == "__main__":
    setup_synthetic_data()
