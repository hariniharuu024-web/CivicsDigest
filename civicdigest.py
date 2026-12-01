"""CivicDigest: 7-agent LangGraph pipeline.
Run:  python civicdigest.py          (asks you to approve each item)
      python civicdigest.py --auto   (approves everything, good for a quick test)
"""
import os, json, re, time, sys, hashlib
from typing import TypedDict, List, Any
from google import genai
from langgraph.graph import StateGraph, END
from config import VIDEO, PREFERRED_MODEL, SUBSCRIPTIONS, load_key

AUTO = "--auto" in sys.argv
client = genai.Client(api_key=load_key())

# ---------------- LLM helper: model fallback, retries, cache ----------------
CACHE_FILE = "llm_cache.json"
CACHE = json.load(open(CACHE_FILE, encoding="utf-8")) if os.path.exists(CACHE_FILE) else {}

def pick_models():
    try:
        names = [m.name.replace("models/", "") for m in client.models.list()]
    except Exception as e:
        print("[Models] could not list models:", str(e)[:100])
        return [PREFERRED_MODEL]
    bad = ["image", "tts", "live", "audio", "embedding", "omni", "preview", "2.5", "2.0", "1.5"]
    flash = [n for n in names if "flash" in n and not any(x in n for x in bad)]
    flash.sort(key=lambda n: (n != PREFERRED_MODEL, "lite" in n, n))
    print("[Models]", flash[:5])
    return flash[:5] or [PREFERRED_MODEL]

MODELS = pick_models()

def llm(prompt):
    key = hashlib.md5(prompt.encode()).hexdigest()
    if key in CACHE:
        return CACHE[key]
    last = None
    for attempt in range(8):
        for m in MODELS:
            try:
                text = client.models.generate_content(model=m, contents=prompt).text
                CACHE[key] = text
                json.dump(CACHE, open(CACHE_FILE, "w", encoding="utf-8"))
                return text
            except Exception as e:
                last = e
                print(f"   [retry] {m}: {str(e)[:70]}")
        wait = min(15 * (attempt + 1), 60)
        print(f"   [wait] Google busy, waiting {wait}s (attempt {attempt+1}/8)")
        time.sleep(wait)
    raise last

def llm_json(prompt):
    for _ in range(3):
        t = llm(prompt + "\n\nReturn ONLY valid JSON. No markdown fences, no extra text.")
        t = re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M).strip()
        try:
            return json.loads(t)
        except Exception:
            print("   [json] bad JSON, retrying")
            CACHE.pop(hashlib.md5((prompt + "\n\nReturn ONLY valid JSON. No markdown fences, no extra text.").encode()).hexdigest(), None)
    raise ValueError("Model did not return valid JSON")

def mmss(s):
    m, sec = s.strip().split(":")[-2:]
    return int(m) * 60 + int(sec)

def fmt(sec):
    return f"{sec//60:02d}:{sec%60:02d}"

class State(TypedDict, total=False):
    stage: str
    next: str
    chunks: List[Any]
    items: List[Any]
    flagged: bool
    retries: int
    first_pct: float
    approved: List[Any]
    alerts: List[Any]

# ---------------- Agent 1: Supervisor ----------------
def supervisor(state):
    s = state["stage"]
    if s == "start": nxt = "ingestion"
    elif s == "ingested": nxt = "segmentation"
    elif s == "segmented": nxt = "summarizer"
    elif s == "summarized": nxt = "verifier"
    elif s == "verified":
        nxt = "summarizer" if (state["flagged"] and state["retries"] < 2) else "human_review"
    elif s == "reviewed": nxt = "tracker_alert"
    else: nxt = "end"
    print(f"[Supervisor] stage={s} -> {nxt}")
    return {"next": nxt}

# ---------------- Agent 2: Ingestion ----------------
def ingestion(state):
    if not os.path.exists("transcript.json"):
        raise SystemExit("transcript.json missing. Run:  python prepare.py")
    chunks = json.load(open("transcript.json", encoding="utf-8"))
    print(f"[Ingestion] loaded {len(chunks)} transcript chunks (YouTube captions)")
    return {"chunks": chunks, "stage": "ingested", "retries": 0}

# ---------------- Agent 3: Segmentation ----------------
def segmentation(state):
    chunks = state["chunks"]
    transcript = "\n".join(f"[{fmt(c['start'])}] {c['text']}" for c in chunks)
    prompt = f"""This is a municipal council meeting transcript with timestamps.
Split it into the distinct agenda items actually discussed (e.g. call to order, declarations of interest,
minutes, reports, bylaws, motions). Maximum 8 items, in order.
For each give "title" (short) and "start" (MM:SS, copied from a timestamp in the transcript).
Return a JSON list like [{{"title": "...", "start": "09:25"}}].

TRANSCRIPT:
{transcript}"""
    segs = sorted(llm_json(prompt), key=lambda x: mmss(x["start"]))
    items = []
    for i, sg in enumerate(segs):
        st = mmss(sg["start"])
        en = mmss(segs[i + 1]["start"]) if i + 1 < len(segs) else 10**9
        lo = 0 if i == 0 else st
        text = " ".join(c["text"] for c in chunks if lo <= c["start"] < en)
        items.append({"title": sg["title"], "start": st, "text": text,
                      "claims": [], "checks": [], "feedback": ""})
    print(f"[Segmentation] found {len(items)} agenda items")
    return {"items": items, "stage": "segmented"}

# ---------------- Agent 4: Summarizer ----------------
def summarizer(state):
    items = state["items"]
    for it in items:
        needs = (not it["claims"]) or any(not c["supported"] for c in it["checks"])
        if not needs:
            continue
        fb = ("FIX THESE PROBLEMS FROM THE LAST ATTEMPT: " + it["feedback"]) if it["feedback"] else ""
        prompt = f"""Summarise this council meeting segment NEUTRALLY.
Rules: use only facts stated in the segment; no opinions, no praise or blame wording;
include decisions, votes, names, amounts and dates ONLY if they appear in the text.
Return 3 to 6 short, self-contained factual sentences as a JSON list of strings.
{fb}

SEGMENT TITLE: {it['title']}
SEGMENT TEXT:
{it['text']}"""
        it["claims"] = llm_json(prompt)
        it["checks"] = []
        print(f"   summarised: {it['title']}")
    print("[Summarizer] done")
    return {"items": items, "stage": "summarized"}

# ---------------- Agent 5: Verifier ----------------
def verifier(state):
    items, flagged = state["items"], False
    for it in items:
        if it["checks"] and all(c["supported"] for c in it["checks"]):
            continue
        numbered = "\n".join(f"{i+1}. {c}" for i, c in enumerate(it["claims"]))
        prompt = f"""You are a strict fact checker. For each numbered claim, decide if it is fully
supported by the TRANSCRIPT below. Also mark it unsupported if it contains opinion or biased wording.
Return a JSON list: [{{"i": 1, "supported": true, "reason": "short reason"}}].

TRANSCRIPT:
{it['text']}

CLAIMS:
{numbered}"""
        res = llm_json(prompt)
        it["checks"] = [{"claim": it["claims"][r["i"] - 1], "supported": bool(r["supported"]),
                         "reason": r.get("reason", "")} for r in res
                        if 1 <= r["i"] <= len(it["claims"])]
        bad = [c for c in it["checks"] if not c["supported"]]
        it["feedback"] = "; ".join(f"'{c['claim']}' ({c['reason']})" for c in bad)
        flagged = flagged or bool(bad)
    total = sum(len(i["checks"]) for i in items)
    ok = sum(c["supported"] for i in items for c in i["checks"])
    pct = 100 * ok / max(total, 1)
    first = state.get("first_pct", pct)
    retries = state["retries"] + (1 if flagged else 0)
    print(f"[Verifier] faithfulness: {ok}/{total} = {pct:.0f}% | flagged={flagged}")
    return {"items": items, "flagged": flagged, "retries": retries,
            "first_pct": first, "stage": "verified"}

# ---------------- Agent 6: Human review (human-in-the-loop) ----------------
def human_review(state):
    approved = []
    print("\n===== HUMAN REVIEW =====")
    for it in state["items"]:
        print(f"\n### {it['title']}  (starts {fmt(it['start'])})")
        for c in it["checks"]:
            print(("  OK   " if c["supported"] else "  FLAG ") + c["claim"])
        if AUTO:
            ans = "y"
        else:
            ans = input("Approve this item? (y = approve, n = reject): ").strip().lower()
        if ans == "y":
            approved.append(it)
    print(f"\n[Human review] approved {len(approved)} of {len(state['items'])} items")
    return {"approved": approved, "stage": "reviewed"}

# ---------------- Agent 7: Tracker and alerts ----------------
def tracker_alert(state):
    approved, alerts = state["approved"], []
    history = json.load(open("history.json", encoding="utf-8")) if os.path.exists("history.json") else []
    with open("digest.md", "w", encoding="utf-8") as f:
        f.write("# CivicDigest: Council Meeting Summary\n\n")
        f.write(f"Source video: {VIDEO}\n\n")
        for it in approved:
            link = f"{VIDEO}?t={it['start']}"
            f.write(f"## {it['title']} [{fmt(it['start'])}]({link})\n")
            for c in it["checks"]:
                f.write(f"- {c['claim']}\n")
            f.write("\n")
            blob = (it["title"] + " " + " ".join(it["claims"])).lower()
            for user, topics in SUBSCRIPTIONS.items():
                hit = [t for t in topics if t in blob]
                if hit:
                    alerts.append({"to": user, "topics": hit, "item": it["title"], "link": link})
            past = [h["title"] for h in history if h["title"].lower() == it["title"].lower()]
            history.append({"title": it["title"], "claims": it["claims"], "link": link})
            if past:
                print(f"[Tracker] '{it['title']}' also appeared in {len(past)} earlier meeting(s)")
    json.dump(history, open("history.json", "w", encoding="utf-8"), indent=2)
    items = state["items"]
    total = sum(len(i["checks"]) for i in items)
    ok = sum(c["supported"] for i in items for c in i["checks"])
    metrics = {"agenda_items": len(items), "approved_items": len(approved),
               "claims_total": total, "claims_supported": ok,
               "final_faithfulness_pct": round(100 * ok / max(total, 1), 1),
               "first_pass_faithfulness_pct": round(state.get("first_pct", 0), 1),
               "verifier_retries": state["retries"], "alerts_sent": len(alerts)}
    json.dump(metrics, open("results.json", "w", encoding="utf-8"), indent=2)
    for a in alerts:
        print(f"[ALERT -> {a['to']}] topics {a['topics']} in '{a['item']}' {a['link']}")
    print(f"[Tracker] saved digest.md, history.json, results.json | {len(alerts)} alerts")
    print("\nMETRICS:", json.dumps(metrics, indent=2))
    return {"alerts": alerts, "stage": "done"}

# ---------------- Build the graph ----------------
g = StateGraph(State)
for name, fn in [("supervisor", supervisor), ("ingestion", ingestion),
                 ("segmentation", segmentation), ("summarizer", summarizer),
                 ("verifier", verifier), ("human_review", human_review),
                 ("tracker_alert", tracker_alert)]:
    g.add_node(name, fn)
g.set_entry_point("supervisor")
g.add_conditional_edges("supervisor", lambda s: s["next"], {
    "ingestion": "ingestion", "segmentation": "segmentation",
    "summarizer": "summarizer", "verifier": "verifier",
    "human_review": "human_review", "tracker_alert": "tracker_alert", "end": END})
for w in ["ingestion", "segmentation", "summarizer", "verifier", "human_review", "tracker_alert"]:
    g.add_edge(w, "supervisor")

app = g.compile()
try:
    app.invoke({"stage": "start"}, {"recursion_limit": 40})
    print("\nDONE. Open digest.md and results.json")
except KeyboardInterrupt:
    print("\nStopped. Progress is cached, run again to continue quickly.")
