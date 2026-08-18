import sqlite3
import os

def init_db():
    db_path = 'database.db'
    sql_path = 'merged_database.sql'
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Load the merged data from Task 1 if it exists
    if os.path.exists(sql_path):
        with open(sql_path, 'r') as f:
            sql_script = f.read()
            cursor.executescript(sql_script)
        print("Task 1 candidates table loaded.")
    
    # 2. Create the audio submissions table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS audio_submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        phone TEXT,
        filepath TEXT,
        duration FLOAT,
        sample_rate FLOAT,
        bitrate FLOAT,
        loudness FLOAT,
        quality_estimate TEXT,
        submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    print("Database initialized successfully at database.db")

if __name__ == '__main__':
    init_db()
