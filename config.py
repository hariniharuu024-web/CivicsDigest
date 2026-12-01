import os

VIDEO = "https://youtu.be/WRXWpsUc2PI"
PREFERRED_MODEL = "gemini-3.7-flash"

SUBSCRIPTIONS = {
    "citizen1@example.com": ["budget", "road", "water", "tax"],
    "citizen2@example.com": ["planning", "development", "bylaw", "land"],
}

def load_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key and os.path.exists(".env"):
        for line in open(".env", encoding="utf-8"):
            if line.startswith("GEMINI_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key or "PASTE_YOUR_KEY" in key:
        raise SystemExit("ERROR: open the file .env and put your key after GEMINI_API_KEY=")
    return key
