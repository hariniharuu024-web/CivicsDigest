# CivicDigest: Multi-Agent Summaries of Local Government Meetings

## 1. Problem
Citizens rarely watch hours of council meetings. Decisions that affect water, roads, budgets and
planning go unnoticed. CivicDigest converts a meeting recording into neutral, timestamped,
verified summaries and alerts citizens about topics they follow.

## 2. Users and path to product
Civic-tech NGOs, local newsrooms, municipal transparency teams. Possible model: yearly subscription
per council, free tier for citizens.

## 3. Architecture (7 agents, LangGraph)
1. Supervisor: routes between agents, controls the verifier retry loop (max 2 retries)
2. Ingestion: loads meeting captions (YouTube auto-captions via yt-dlp)
3. Segmentation: splits the transcript into agenda items with timestamps
4. Summarizer: neutral, fact-only summary of each item
5. Verifier: checks every sentence against the transcript, flags unsupported or biased claims
6. Human review: a reviewer approves or rejects every item before publishing
7. Tracker and alerts: writes digest.md, stores history, matches citizen topic subscriptions

Flow: Supervisor -> Ingestion -> Segmentation -> Summarizer -> Verifier -> (retry Summarizer if flagged)
-> Human review -> Tracker and alerts.

## 4. Data
Real public meeting: [video title], [council name], [date], link: https://youtu.be/WRXWpsUc2PI
Length: [21] minutes, [1588] words of captions.

## 5. Implementation
Python, LangGraph, Google Gemini, yt-dlp. Files: prepare.py, civicdigest.py, config.py.

## 6. Evaluation (copy numbers from results.json)
| Metric | Result |
|---|---|
| Agenda items found | [agenda_items] |
| Claims checked | [claims_total] |
| Faithfulness on first pass | [first_pass_faithfulness_pct]% |
| Faithfulness after verifier loop | [final_faithfulness_pct]% |
| Verifier retries used | [verifier_retries] |
| Alerts generated | [alerts_sent] |
| Manual check: 10 random claims supported | [x]/10 |

## 7. Human-in-the-loop
Every item is shown with OK/FLAG marks. The reviewer approves or rejects before publication.

## 8. Limitations
- Uses auto-captions, so names and numbers can be wrong
- One meeting only, English only
- Local run, no cloud deployment yet

## 9. Future work
Whisper transcription for Kannada/Hindi, multi-meeting topic tracking with a vector database,
Streamlit review page, email/Telegram alerts, Docker and cloud deployment.
