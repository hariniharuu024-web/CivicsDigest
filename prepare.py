"""Step 1: download YouTube captions and turn them into transcript.json / transcript.txt"""
import os, re, json, sys, subprocess
from config import VIDEO

if not os.path.exists("meeting.en.vtt"):
    print("Downloading captions ...")
    subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--write-auto-subs",
                    "--sub-langs", "en", "--sub-format", "vtt", "-o", "meeting", VIDEO], check=True)
else:
    print("meeting.en.vtt already exists, using it.")

def to_sec(t):
    parts = t.split(":")
    if len(parts) == 2:
        parts = ["0"] + parts
    h, m, s = parts
    return int(h) * 3600 + int(m) * 60 + float(s)

cues, cur = [], None
for line in open("meeting.en.vtt", encoding="utf-8"):
    line = line.strip()
    if "-->" in line:
        cur = to_sec(line.split("-->")[0].strip())
        continue
    if not line or line.startswith(("WEBVTT", "Kind:", "Language:")) or cur is None:
        continue
    text = re.sub(r"<[^>]+>", "", line).strip()
    if text:
        cues.append((cur, text))

out, last = [], ""
for t, text in cues:
    if text != last:
        out.append((t, text))
        last = text

chunks = []
for t, text in out:
    idx = int(t // 30)
    if chunks and chunks[-1]["idx"] == idx:
        chunks[-1]["text"] += " " + text
    else:
        chunks.append({"idx": idx, "start": int(t), "text": text})

json.dump(chunks, open("transcript.json", "w", encoding="utf-8"), indent=2)
with open("transcript.txt", "w", encoding="utf-8") as f:
    for c in chunks:
        f.write(f"[{c['start']//60:02d}:{c['start']%60:02d}] {c['text']}\n")

words = sum(len(c["text"].split()) for c in chunks)
print(f"Done. Words: {words} | Chunks: {len(chunks)} | saved transcript.json")
