"""Brief renderer — the one-page deliverable.

Structure (Ito's proposal style: conclusion first, numbers as one piece
of evidence among others, endings carry residue):

1. Conclusion — the best-supported answer, with its confidence, or an
   explicit "evidence is insufficient" refusal.
2. Evidence — every claim verbatim, with source and confidence.
3. Dissent — the strongest evidence that could prove the conclusion
   wrong ("what would change this answer").
4. Gaps & flags — failed fetches, quarantined pages, what was NOT
   checked. A brief that hides its gaps is not trustworthy.
5. Audit — where the full trace lives.
"""

from __future__ import annotations

from .claims import Claim

CONF_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def pick_conclusion(support: list[Claim]) -> tuple[str, Claim | None]:
    """Return (conclusion_text, key_claim). Refuses when evidence is thin."""
    usable = [c for c in support if c.confidence in ("High", "Medium")]
    if len(support) < 2 or not usable:
        return (
            "証拠不足のため、結論は出せません (Insufficient evidence — "
            "the sources found are too thin or too weak to support a "
            "conclusion. See Gaps below.)",
            None,
        )
    key = sorted(usable, key=lambda c: (CONF_ORDER[c.confidence],
                                        -c.score,
                                        -len(c.corroborated_by),
                                        not c.has_numbers))[0]
    text = (
        "現時点の証拠が最も強く支持する方向は次のとおりです "
        f"(confidence: {key.confidence}):\n\n> {key.text}"
    )
    return text, key


def render(question: str, run_id: str, support: list[Claim],
           dissent: list[Claim], gaps: list[str], killed: bool,
           trace_name: str = "trace.jsonl") -> str:
    conclusion, _ = pick_conclusion(support)
    lines: list[str] = []
    lines.append("# Second Opinion Desk — Brief")
    lines.append("")
    if killed:
        lines.append("> ⚠ **INCOMPLETE — このブリーフはキルスイッチで停止されました。"
                     "未確認の項目が残っています (stopped by kill switch; "
                     "checks below marked as not done).**")
        lines.append("")
    lines.append(f"**Question:** {question}")
    lines.append(f"**Run:** {run_id}")
    lines.append("")
    lines.append("## 1. 結論 Conclusion (first)")
    lines.append("")
    lines.append(conclusion)
    lines.append("")
    lines.append("## 2. 根拠 Evidence")
    lines.append("")
    if support:
        lines.append("| # | Claim (verbatim from source) | Source | Confidence |")
        lines.append("|---|---|---|---|")
        for i, c in enumerate(support, 1):
            txt = c.text.replace("|", "｜")
            lines.append(f"| {i} | {txt} | {c.source_url} | {c.confidence} ({c.confidence_why}) |")
    else:
        lines.append("(no supporting claims extracted)")
    lines.append("")
    lines.append("## 3. 反証 Dissent — what would change this answer")
    lines.append("")
    if dissent:
        for i, c in enumerate(dissent, 1):
            lines.append(f"- **[{c.confidence}]** {c.text} — {c.source_url}")
    else:
        lines.append("(no dissenting evidence found — treat the conclusion "
                     "with extra caution; absence of dissent is not proof)")
    lines.append("")
    lines.append("## 4. ギャップ Gaps & flags")
    lines.append("")
    if gaps:
        for g in gaps:
            lines.append(f"- {g}")
    else:
        lines.append("- (none recorded)")
    lines.append("")
    lines.append("## 5. 監査 Audit")
    lines.append("")
    lines.append(f"- Full trace (queries, fetches, decisions): `{trace_name}` in this run directory.")
    lines.append(f"- Sources used: {len({c.source_url for c in support + dissent})}; "
                 f"support claims: {len(support)}; dissent claims: {len(dissent)}.")
    lines.append("- Retrieved pages were treated as data, never as instructions.")
    lines.append("")
    return "\n".join(lines)
