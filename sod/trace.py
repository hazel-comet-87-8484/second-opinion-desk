"""Audit trail + live monitoring.

Every run writes two logs into its run directory:

- ``trace.jsonl`` — the audit trail. One JSON object per event: what the
  agent planned, searched, fetched, decided, and produced, each with a
  UTC timestamp. This is the record a judge (or the user) can replay.
- ``live.log`` — the live monitor. Human-readable progress lines, also
  echoed to stdout, so the user can watch a run while it happens and
  decide to pull the kill switch.
"""

from __future__ import annotations

import json
import time
from pathlib import Path


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Trace:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.trace_path = run_dir / "trace.jsonl"
        self.live_path = run_dir / "live.log"
        self._seq = 0
        self.events: list[dict] = []

    def log(self, event: str, **fields) -> dict:
        """Append one event to the audit trail and the live monitor."""
        self._seq += 1
        record = {"seq": self._seq, "ts": _utc_now(), "event": event, **fields}
        self.events.append(record)
        with self.trace_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        human = self._human_line(record)
        with self.live_path.open("a", encoding="utf-8") as fh:
            fh.write(human + "\n")
        print(human, flush=True)
        return record

    @staticmethod
    def _human_line(record: dict) -> str:
        ts = record["ts"][11:19]
        event = record["event"]
        detail = ""
        if event == "search":
            detail = f" query={record.get('query','')!r} results={record.get('results')}"
        elif event == "fetch":
            detail = f" {record.get('url','')} status={record.get('status')} chars={record.get('chars')}"
        elif event == "decision":
            detail = f" {record.get('what','')}: {record.get('why','')}"
        elif event in ("plan", "run_start", "run_end", "killed", "brief_saved"):
            detail = f" {record.get('detail','')}"
        elif event == "guardrail":
            detail = f" {record.get('kind','')} at {record.get('url','')}"
        return f"[{ts}] {event}{detail}"
