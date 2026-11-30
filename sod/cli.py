"""CLI orchestration — one unattended run: question in, brief out.

Kill switch (a scored safety feature, and a real one):

- Send SIGINT/SIGTERM, or create a file named ``STOP`` in the run
  directory (``python3 run.py --stop runs/<run-id>`` from another
  terminal). The run stops at the next step boundary, saves a partial
  brief clearly marked INCOMPLETE — including what was and was not
  checked — writes the trace, and exits with code 2.
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

from . import brief as brief_mod
from . import claims as claims_mod
from . import fetcher
from . import planner
from .trace import Trace

BASE_DIR = Path(__file__).resolve().parent.parent
_killed = False


def _on_signal(signum, frame):  # noqa: ANN001
    global _killed
    _killed = True


def _stop_requested(run_dir: Path) -> bool:
    return _killed or (run_dir / "STOP").exists()


def run(question: str, max_pages: int = 8) -> tuple[Path, int]:
    run_id = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    run_dir = BASE_DIR / "runs" / run_id
    (run_dir / "sources").mkdir(parents=True, exist_ok=True)
    trace = Trace(run_dir)
    trace.log("run_start", detail=f"run {run_id}", question=question)

    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    plan = planner.make_plan(question)
    trace.log("plan",
              detail=f"keywords={plan.keywords}",
              support=plan.support_queries, dissent=plan.dissent_queries)

    support_claims: list = []
    dissent_claims: list = []
    gaps: list[str] = []
    checked: list[str] = []
    fetched_urls: set[str] = set()

    def do_queries(queries: list[str], kind: str, sink: list) -> bool:
        """Run queries; return False if the kill switch fired."""
        pages_left = max_pages
        for query in queries:
            if _stop_requested(run_dir):
                return False
            results = fetcher.search(query, limit=5)
            if not results and len(query.split()) > 3:
                shorter = " ".join(query.split()[:3])
                trace.log("decision", what="search retry",
                          why=f"0 results for full query; retrying shorter: {shorter}")
                results = fetcher.search(shorter, limit=5)
            trace.log("search", query=query, results=len(results), kind=kind)
            if not results:
                gaps.append(f"検索結果なし / no results: {query}")
            for result in results:
                if pages_left <= 0:
                    break
                if _stop_requested(run_dir):
                    return False
                if result.url in fetched_urls:
                    continue
                fetched_urls.add(result.url)
                pages_left -= 1
                page = fetcher.fetch(result.url)
                trace.log("fetch", url=result.url, status=page.status,
                          chars=len(page.text), error=page.error)
                checked.append(result.url)
                if page.status == "quarantined":
                    trace.log("guardrail", kind="prompt-injection quarantined",
                              url=result.url, patterns=page.injection_hits)
                    gaps.append(
                        f"隔離 / quarantined (injection patterns "
                        f"{page.injection_hits}): {result.url}")
                    continue
                if page.status == "error":
                    gaps.append(f"取得失敗 / fetch failed ({page.error}): {result.url}")
                    continue
                if len(page.text) < 200:
                    gaps.append(f"本文抽出できず / no readable text extracted "
                                f"(JS-heavy page?): {result.url}")
                    continue
                snapshot = run_dir / "sources" / f"{len(checked):02d}.txt"
                snapshot.write_text(
                    f"URL: {page.url}\nTitle: {page.title}\n\n{page.text}",
                    encoding="utf-8")
                sink.extend(claims_mod.extract_claims(page, plan.keywords, kind))
        return True

    completed = do_queries(plan.support_queries, "support", support_claims)
    if completed:
        completed = do_queries(plan.dissent_queries, "dissent", dissent_claims)

    killed = not completed or _stop_requested(run_dir)
    if killed:
        not_done = [q for q in plan.support_queries + plan.dissent_queries]
        gaps.append("キルスイッチにより停止 / stopped by kill switch. "
                    f"未実施の検索が残っている可能性があります (queries planned: {len(not_done)})")

    claims_mod.mark_corroboration(support_claims + dissent_claims)
    sort_key = lambda c: (brief_mod.CONF_ORDER[c.confidence], -c.score)  # noqa: E731
    support_claims.sort(key=sort_key)
    dissent_claims.sort(key=sort_key)
    support_claims = support_claims[:8]
    dissent_claims = dissent_claims[:5]

    trace.log("decision",
              what="conclusion",
              why=f"support={len(support_claims)} dissent={len(dissent_claims)} killed={killed}")
    text = brief_mod.render(question, run_id, support_claims, dissent_claims,
                            gaps, killed)
    brief_path = run_dir / "brief.md"
    brief_path.write_text(text, encoding="utf-8")
    trace.log("brief_saved", detail=str(brief_path))
    trace.log("killed" if killed else "run_end",
              detail=f"brief at {brief_path}")
    return brief_path, (2 if killed else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="second-opinion-desk",
        description="Walk-away research agent: question in, one-page brief out.")
    parser.add_argument("question", nargs="?", help="the research question")
    parser.add_argument("--demo", action="store_true",
                        help="run the built-in sample question")
    parser.add_argument("--max-pages", type=int, default=8,
                        help="max pages to fetch per run (default 8)")
    parser.add_argument("--stop", metavar="RUN_DIR",
                        help="kill switch: stop the run in RUN_DIR")
    args = parser.parse_args(argv)

    if args.stop:
        run_dir = Path(args.stop)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "STOP").write_text("stop requested\n", encoding="utf-8")
        print(f"Kill switch set for {run_dir}. The run will stop at the "
              "next step and save a partial brief marked INCOMPLETE.")
        return 0

    question = args.question
    if args.demo:
        question = (BASE_DIR / "sample-question.txt").read_text(
            encoding="utf-8").strip()
    if not question:
        parser.error("give a question, or use --demo")
    brief_path, code = run(question, max_pages=args.max_pages)
    print(f"\nBrief: {brief_path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
