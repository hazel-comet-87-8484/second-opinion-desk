# AGENT.md

## Entrant
- Name: Yoko Ito (solo entrant)
- Role: entrant, direction, and final decisions. All judging questions are answered by the entrant personally.

## Agent
- This project was built by an AI agent (Muse, powered by Muse Spark 1.3, Meta) working under the entrant's direction during the official 72-hour event window (2026-11-27 18:00 UTC – 11-30 18:00 UTC).
- The agent wrote the code, ran the tests, and recorded the demo. The entrant reviewed the concept, made the key product decisions, and approved the final submission.

## Models and tools used
- Muse Spark 1.3 (Meta) via the Muse app — planning, coding, testing, documentation
- Python 3.12 standard library only at runtime — no third-party packages, no paid APIs, no API keys
- DuckDuckGo Lite (public web search, no key) as the research source
- The submitted program itself is a deterministic pipeline (planner → fetcher → claim extractor → brief renderer). It does not call an LLM at runtime; it quotes sources verbatim so every claim is human-checkable.

## What the agent did
- Day 1 (2026-11-28): designed and built the full scaffold — CLI entry (`run.py`), query planner (support + dissent queries), web fetcher with prompt-injection quarantine guardrails, verbatim claim extraction with transparent confidence scoring, one-page brief renderer (conclusion → evidence → dissent → gaps → audit), JSONL audit trace + live monitor, and a working kill switch (STOP file / signals → partial brief marked INCOMPLETE, exit code 2).
- Ran the first end-to-end sample run on the entrant's approved demo question and verified the kill switch on a live run (see `runs/`).
- Fixed, during Day-1 testing: search-result parsing against the real DuckDuckGo Lite markup, a User-Agent challenge response, boilerplate/nav text leaking into claims, and an over-broad injection pattern that quarantined legitimate pages.
- (Day 2/3 entries to be appended: Trap Pack runs, demo recording, polish.)

## What the human did
- Chose the concept and priorities from the brief (Track T3, "Second Opinion Desk")
- Approved the track and the demo question (2026-11-28)
- Reviewed progress and made scope decisions
- Recorded / approved the final demo and submission
- Answers all judges' questions personally

## Demo
- The demo video shows one full unattended run of the submitted program, from trigger to result, with no human interaction during the run.
