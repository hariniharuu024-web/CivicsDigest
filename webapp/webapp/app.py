import json, os, re
import streamlit as st

VIDEO = "https://youtu.be/WRXWpsUc2PI"
HERE = os.path.dirname(os.path.abspath(__file__))

st.set_page_config(page_title="CivicDigest", page_icon="🏛️", layout="wide")

def load_digest():
    text = open(os.path.join(HERE, "digest.md"), encoding="utf-8").read()
    items = []
    for block in re.split(r"\n(?=## )", text):
        m = re.match(r"## (.+?) \[(\d\d:\d\d)\]\((.+?)\)\n(.*)", block, re.S)
        if not m:
            continue
        title, mmss, link, body = m.groups()
        mm, ss = mmss.split(":")
        bullets = [l[2:].strip() for l in body.splitlines() if l.startswith("- ")]
        items.append({"title": title, "time": mmss, "link": link,
                      "start": int(mm) * 60 + int(ss), "claims": bullets})
    return items

def load_results():
    try:
        return json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
    except Exception:
        return {}

items = load_digest()
res = load_results()

st.title("🏛️ CivicDigest")
st.caption("Verified, timestamped summaries of local government meetings, produced by a team of 7 AI agents "
           "(LangGraph) with a human reviewer. Project #34, Agentic AI final-semester project.")

tab1, tab2, tab3, tab4 = st.tabs(["📄 Digest", "🔔 Topic alerts demo", "📊 Evaluation", "⚙️ How it works"])

with tab1:
    st.subheader("Council meeting summary")
    left, right = st.columns([3, 2])
    with right:
        names = [f"{i['time']}  {i['title']}" for i in items]
        pick = st.selectbox("Jump the video to an agenda item", names)
        chosen = items[names.index(pick)]
        st.video(VIDEO, start_time=chosen["start"])
        st.markdown(f"[Open on YouTube at {chosen['time']}]({chosen['link']})")
    with left:
        for it in items:
            with st.expander(f"{it['title']}  ·  {it['time']}", expanded=(it['title'] == chosen['title'])):
                for c in it["claims"]:
                    st.markdown(f"- {c}")
                st.markdown(f"[Watch this part of the meeting]({it['link']})")
    st.info("Every item was reviewed and approved by a human before publishing. "
            "Summaries are generated from YouTube auto-captions, so names can be misspelled.")

with tab2:
    st.subheader("Citizen topic alerts")
    st.write("A citizen subscribes to topics. When a new approved summary mentions a topic, an alert is created.")
    raw = st.text_input("Your topics (comma separated)", "bylaw, minutes, planning")
    topics = [t.strip().lower() for t in raw.split(",") if t.strip()]
    hits = 0
    for it in items:
        blob = (it["title"] + " " + " ".join(it["claims"])).lower()
        found = [t for t in topics if t in blob]
        if found:
            hits += 1
            st.success(f"ALERT: {it['title']} ({it['time']}) matched {', '.join(found)}")
            st.markdown(f"[Watch this part]({it['link']})")
    if topics and hits == 0:
        st.warning("No agenda item matched your topics.")
    st.caption("Limitation: this demo uses simple keyword matching, which can match words in unrelated contexts. "
               "Semantic matching is planned as future work.")

with tab3:
    st.subheader("Evaluation results")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Agenda items", res.get("agenda_items", "-"))
    c2.metric("Claims checked", res.get("claims_total", "-"))
    c3.metric("Verifier retries", res.get("verifier_retries", "-"))
    c4.metric("Alerts (test run)", res.get("alerts_sent", "-"))
    st.write("**Faithfulness (share of summary sentences supported by the transcript)**")
    st.bar_chart({"Faithfulness %": {
        "AI verifier, first pass": res.get("first_pass_faithfulness_pct", 91.4),
        "Manual full read": 94.3,
        "AI verifier, after loop": res.get("final_faithfulness_pct", 100.0)}})
    st.markdown(
        "- **AI verifier:** 91.4% on the first pass, 100% after one regeneration loop.\n"
        "- **Manual check of 10 high-risk claims:** 9 of 10 fully supported (1 overstated).\n"
        "- **Manual read of all 35 claims:** 33 of 35 clearly supported (94.3%). One name in the Bylaws item "
        "does not appear in the transcript, and one phrase overstated a vote.\n"
        "- **Lesson:** the AI verifier is useful but not perfect, which is why a human review step is part of the design.")

with tab4:
    st.subheader("The 7 agents")
    st.table({
        "Agent": ["Supervisor", "Ingestion", "Segmentation", "Summarizer", "Verifier", "Human review", "Tracker and alerts"],
        "Job": ["Routes work and controls the retry loop (max 2)",
                "Loads meeting captions into a timestamped transcript",
                "Splits the transcript into agenda items",
                "Writes a neutral, fact-only summary of each item",
                "Checks every sentence against the transcript and flags unsupported or biased ones",
                "A person approves or rejects every item",
                "Publishes the digest, saves history and matches citizen topics"]})
    st.code("Supervisor -> Ingestion -> Segmentation -> Summarizer -> Verifier\n"
            "   if flagged: back to Summarizer (max 2 retries)\n"
            "   else: Human review -> Tracker and alerts", language="text")
    st.caption("This public page shows the results of a pipeline run. The full pipeline code is in the GitHub repository.")
