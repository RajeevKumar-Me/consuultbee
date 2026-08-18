# ConsultBae AI Automation Assignment

This repository contains the completed code for the ConsultBae AI Automation Take-Home Assignment.

## Tasks Completed

### Task 1: Merge (core)
- Extracted and cleaned messy data from 3 different sources.
- Handled lack of primary keys by building a graph-based connected components algorithm to merge people based on transitive relationships (shared emails or phone numbers).
- Ingested the final merged data into a clean SQLite database (`database.db`).

### Task 2: No-Code Automation (core)
- Included is `n8n_skill_tagging_workflow.json` which can be imported into n8n.
- It triggers, reads un-categorized records from the database, sends the skills to an OpenAI LLM node for categorization (e.g., "automation-heavy", "web dev", "data"), and updates the SQLite database with the result.

### Task 3: Mini Audio Collection App (core)
- Built a lightweight, single-file Flask application (`app.py`).
- Implemented a pure Python/HTML/JS solution:
  - Users can upload `.wav` files OR record audio directly in the browser (powered by `RecordRTC` which ensures cross-platform `.wav` formatting).
  - An Audio Extraction Engine accurately computes: Duration, Sample Rate (kHz), Bitrate, Loudness (RMS dB), and a custom Signal-to-Noise Ratio (SNR) for quality estimation.
  - Zero external C-dependencies (no FFmpeg or Numpy needed on Windows).

## Setup Instructions

1. **Install dependencies:**
   ```bash
   pip install Flask
   ```
2. **Initialize the database:**
   ```bash
   python init_db.py
   ```
3. **Run the Audio App:**
   ```bash
   python app.py
   ```
   *The app will run at http://127.0.0.1:5000*

## Task 4: Data Issues Report
*(Pending - to be filled out)*

## Stuck Log
*(Pending - to be filled out)*
