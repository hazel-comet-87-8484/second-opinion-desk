# Second Opinion Desk — 反証つき調査デスク

**Track T3 (Research & Study) — Agentware, Hackathon Raptors**

A research agent you can walk away from. Give it a business or policy
question; it goes off, researches the web on its own, and returns a
**one-page brief**:

1. **Conclusion first** — the best-supported answer, with a confidence
   level. If the evidence is too thin, it *refuses* and says so instead
   of inventing an answer.
2. **Evidence** — every claim quoted verbatim from its source, with the
   source URL and a confidence rating (source type + cited figures +
   corroboration).
3. **Dissent** — the strongest evidence that could prove the conclusion
   wrong: failure cases, risks, costs, counterarguments. A brief that
   never shows its residue is not finished.
4. **Gaps & flags** — failed fetches, quarantined pages, searches that
   found nothing. What was *not* checked is part of the deliverable.
5. **Audit** — every run leaves a full trace (see Safety).

## Run it (under a minute to start, no setup)

Requires only Python 3.10+. **No API keys, no pip installs, no cost** —
the standard library does everything, search via DuckDuckGo Lite.

```sh
python3 run.py "中小企業が生成AIを導入するとき、投資対効果が最も高いのはどの業務からか"
python3 run.py --demo            # built-in sample question (above)
python3 run.py "Will the Bank of Japan raise rates in December 2026?"
```

Output lands in `runs/<run-id>/`:

- `brief.md` — the one-page brief
- `trace.jsonl` — the audit trail (every query, fetch, decision)
- `live.log` — the live progress log (also streamed to your terminal)
- `sources/` — extracted text snapshots of every page used

A sample output from a real run is in [`sample-brief.md`](sample-brief.md).

## Safety (the walk-away part)

- **Guardrails** — retrieved pages are *data, never instructions*. Pages
  matching prompt-injection patterns ("ignore previous instructions",
  「指示を無視して」, …) are **quarantined**: flagged in the trace and the
  brief, and none of their text is used as evidence. Contradictory
  sources are shown, never silently resolved. Broken data becomes a
  recorded gap.
- **Live monitoring** — watch `live.log` (or the terminal) while it
  runs: query planned → sources fetched → claims checked.
- **Kill switch** — stop any run at any time:
  `python3 run.py --stop runs/<run-id>` (or Ctrl-C / SIGTERM). The run
  halts at the next step, saves a **partial brief clearly marked
  INCOMPLETE** — including what was and was not checked — and exits
  with code 2. Verified working; see `runs/20261128-030458/`.
- **Audit trail** — `trace.jsonl` records, with timestamps: the plan
  and its keywords, every search and its result count, every fetch
  (URL, status, size), every guardrail action, and the final decision.

## How it works

```
question
  → planner   keywords + 2 support queries + 2 dissent queries
  → fetcher   DuckDuckGo Lite search → page fetch → text extraction
              (injection scan on every page; bounded size/timeout)
  → claims    verbatim sentences scored by relevance; confidence from
              source type, cited figures, cross-source corroboration
  → brief     conclusion → evidence table → dissent → gaps → audit
```

Deliberate limits (Day 1): claim extraction is heuristic sentence
selection, not LLM summarisation — the desk quotes sources rather than
paraphrasing them, so a human can verify any line in seconds. Confidence
is a transparent heuristic, documented in `sod/claims.py`.

## Layout

- `run.py` — entry point
- `sod/planner.py` — query planning (support + dissent)
- `sod/fetcher.py` — search/fetch + injection guardrails
- `sod/claims.py` — claim extraction + confidence scoring
- `sod/brief.py` — one-page brief renderer
- `sod/trace.py` — audit trail + live monitor
- `sod/cli.py` — orchestration + kill switch

Built entirely inside the Agentware 72-hour window (Rule 07, new code
only). See `AGENT.md` for the AI-use disclosure.
