# CivicDigest: how to run (5 minutes)

1. Extract this zip into a folder (for example Desktop\CivicDigest).
2. Open the file `.env` in Notepad/VS Code. Replace PASTE_YOUR_KEY_HERE with your Gemini key. Save.
3. Open a terminal in the folder and run:

       python -m venv venv
       venv\Scripts\activate
       pip install -r requirements.txt
       python prepare.py
       python civicdigest.py

   (Quick test without typing y for each item: `python civicdigest.py --auto`)

4. Outputs: digest.md (final summary), results.json (evaluation numbers), history.json (tracking memory).

If Google says 503/busy, just wait. The program retries by itself and caches finished answers,
so if you stop it and run again it continues quickly.
Your key lives only in .env. Never upload .env to GitHub.
