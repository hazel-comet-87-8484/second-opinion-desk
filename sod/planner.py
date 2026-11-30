"""Query planner.

Turns one question into a small, explainable research plan:

- 2 supporting queries (what is true? what does the data say?)
- 1-2 dissent queries (what could make the obvious answer wrong?
  failures, risks, criticism) — the "second opinion" half of the desk.

Keyword extraction is deliberately simple and deterministic: split on
punctuation/particles, drop stopwords, keep content chunks. Every plan
is written to the trace, so a judge can see exactly why these queries
were issued.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

JP_STOP = set("がをにのはのともへでやかねよですますするしたしてからまでよりことものためとき最もどの何含めてください".split())
EN_STOP = {
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is",
    "are", "what", "which", "when", "how", "should", "would", "with",
    "please", "include", "give", "me",
}


@dataclass
class Plan:
    keywords: list[str]
    support_queries: list[str]
    dissent_queries: list[str]
    is_japanese: bool


def is_japanese(text: str) -> bool:
    return bool(re.search(r"[぀-ヿ一-鿿]", text))


def extract_keywords(question: str) -> list[str]:
    jp = is_japanese(question)
    if jp:
        chunks = re.split(r"[、。・「」『』（）\s　]+", question)
        words: list[str] = []
        for chunk in chunks:
            # split long chunks on common particles
            parts = re.split(r"(?:が|を|に|は|の|と|も|へ|で|から|まで|より)", chunk)
            for part in parts:
                part = part.strip("、。 ")
                if len(part) >= 2 and part not in JP_STOP:
                    words.append(part)
        return _dedupe(words)[:8]
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9\-']+", question)
    words = [t for t in tokens if t.lower() not in EN_STOP and len(t) >= 3]
    return _dedupe(words)[:8]


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def make_plan(question: str) -> Plan:
    jp = is_japanese(question)
    kw = extract_keywords(question)
    core = " ".join(kw[:4])
    if jp:
        support = [
            f"{core} 調査 データ",
            f"{core} 効果 事例",
        ]
        dissent = [
            f"{core} 失敗 リスク 課題",
            f"{core} 反対 意見 限界",
        ]
    else:
        support = [
            f"{core} survey data",
            f"{core} results case study",
        ]
        dissent = [
            f"{core} failures risks criticism",
            f"{core} counterargument limitations",
        ]
    return Plan(keywords=kw, support_queries=support,
                dissent_queries=dissent, is_japanese=jp)
