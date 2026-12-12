# CodeCompass — HOLOCRON 2026 PS 1
A beginner-friendly adaptive competitive programming learning engine. It analyses completed practice history, identifies weak prerequisites and updates a personalised roadmap. No API key required.

## Run in VS Code (Windows)
1. Extract the ZIP and open the CodeCompass folder in VS Code.
2. Install Python 3.10 or newer if needed.
3. Open Terminal > New Terminal and run:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Open the local URL printed in the terminal (usually localhost:8501). Stop with Ctrl+C. If `python` is not recognised, try `py`.

## Deploy on Streamlit Community Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Use these settings:
   - **Repository:** `remote-leather/CodeCompass`
   - **Branch:** `main`
   - **Main file path:** `CodeCompass/app.py`
4. Click **Deploy!**

## Demo for judges
1. Open the dashboard with the included synthetic history.
2. Show weak recursion and dynamic programming scores.
3. Open the roadmap and concept graph: recursion precedes memoization and dynamic programming.
4. Log several successful, low-retry recursion attempts. Show the updated mastery and roadmap.
5. Open Progress and select a comparison date. Export the history to keep your changes.

## How it works
- Pandas groups the most recent 10 attempts per topic and calculates success, difficulty, time, retries and abandonment.
- Mastery = 100 × (0.65 × success fraction + 0.15 × non-abandonment fraction + 0.10 / (1 + mean retries) + 0.10 × min(1, 30 / max(1, mean minutes))).
- A directed prerequisite graph orders weak topics before advanced topics. Scores below 75 or fewer than three attempts trigger practice recommendations.
- Suggested difficulty is the historical mean rating minus 200 (minimum 800); unseen topics start at 800.
- New attempts immediately recompute the model. Progress compares success rates across a user-selected date.

## CSV format
`date,topic,difficulty,minutes,retries,outcome`
Use topic names from engine.py, difficulty 800–3500, nonnegative minutes/retries, and outcome solved, failed or abandoned. Use one row per completed problem attempt/session, including historical contest problems. Dates should use ISO format.

## Files
- app.py: Streamlit interface
- engine.py: scoring, validation, dependency graph and recommendations
- sample.csv: synthetic demo data, not real student results
- requirements.txt: dependencies

## Pitch
Most CP platforms tell learners what they failed. CodeCompass uses historical evidence and concept prerequisites to suggest what to learn next and adapts as they practise.

## Limitations
This is a rule-based MVP, not a trained AI model. The graph and scoring weights are manually chosen, and mastery is not independently validated. Difficulty is analysed and used for recommendations but not directly weighted in mastery. The system identifies possible prerequisite gaps, not proven causes of failure. No live contest integration or automatic platform imports. Progress comparisons do not establish causation. Session changes are temporary unless exported and reuploaded. Only completed practice/contest data should be used. Future work: real platform integration, richer topic graph, difficulty-normalised mastery and controlled learning-effectiveness evaluation.
