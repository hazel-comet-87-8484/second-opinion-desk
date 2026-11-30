"""Claim extraction and confidence scoring.

A claim is one sentence pulled verbatim from a fetched source — the desk
never paraphrases evidence into existence. Each claim keeps its source
URL, so every line of the brief can be checked by a human in seconds.

Confidence is a transparent heuristic, not a vibe:

- base by source type: government/official domains start higher,
  unknown blogs lower;
- +1 level if the claim carries concrete numbers (%, 円, 倍, counts);
- +1 level if a similar claim appears in an independent second source
  (corroboration);
- dissent claims are labelled as dissent, not downgraded — disagreement
  is information.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field

from .fetcher import Page

NUMBER_RE = re.compile(r"\d")
OFFICIAL_SUFFIXES = (".go.jp", ".lg.jp", ".gov", ".edu", ".ac.jp")
NEWS_HINTS = ("nikkei", "asahi", "mainichi", "yomiuri", "nhk", "reuters",
              "bloomberg", "kyodo", "jiji", "itmedia", "impress")


@dataclass
class Claim:
    text: str
    source_url: str
    source_title: str
    kind: str  # support | dissent
    confidence: str  # High | Medium | Low
    confidence_why: str
    has_numbers: bool
    score: float = 0.0  # relevance to the question (keyword overlap)
    corroborated_by: list[str] = field(default_factory=list)


# Navigation / boilerplate markers: chunks carrying these are page
# furniture (menus, TOCs, contact banners), not evidence.
BOILERPLATE_RE = re.compile(
    r"電話で相談|タップで発信|目次|よくある質問|受付：|担当者が直接|ホーム ›|"
    r"cookie|Cookie|プライバシーポリシー|利用規約", re.IGNORECASE)


def _is_boilerplate(sentence: str) -> bool:
    if BOILERPLATE_RE.search(sentence):
        return True
    if sentence.count("｜") >= 2 or sentence.count("›") >= 1:
        return True
    return False


def split_sentences(text: str, jp: bool) -> list[str]:
    if jp:
        parts = re.split(r"(?<=。)", text)
    else:
        parts = re.split(r"(?<=[.!?])\s+", text)
    out = []
    for part in parts:
        s = " ".join(part.split()).strip()
        if 25 <= len(s) <= (220 if jp else 300) and not _is_boilerplate(s):
            out.append(s)
    return out


def _source_base(url: str) -> tuple[int, str]:
    host = urllib.parse.urlparse(url).netloc.lower()
    if any(host.endswith(s) or s in host for s in OFFICIAL_SUFFIXES):
        return 2, "official/government domain"
    if any(h in host for h in NEWS_HINTS):
        return 1, "established news domain"
    return 0, "general web source"


def _level(score: int) -> str:
    return "High" if score >= 3 else "Medium" if score == 2 else "Low"


def extract_claims(page: Page, keywords: list[str], kind: str,
                   per_page: int = 3) -> list[Claim]:
    jp = any(re.search(r"[぀-ヿ一-鿿]", k) for k in keywords)
    sentences = split_sentences(page.text, jp)
    scored: list[tuple[float, str]] = []
    for s in sentences:
        overlap = sum(1 for k in keywords if k and k in s)
        if overlap == 0:
            continue
        score = overlap + (0.5 if NUMBER_RE.search(s) else 0)
        scored.append((score, s))
    scored.sort(key=lambda x: -x[0])
    base, base_why = _source_base(page.url)
    claims: list[Claim] = []
    seen: set[str] = set()
    for score, sentence in scored[:per_page]:
        if sentence in seen:
            continue
        seen.add(sentence)
        has_num = bool(NUMBER_RE.search(sentence))
        c_score = base + (1 if has_num else 0)
        why = base_why + ("; cites figures" if has_num else "")
        claims.append(Claim(
            text=sentence, source_url=page.url, source_title=page.title,
            kind=kind, confidence=_level(c_score), confidence_why=why,
            has_numbers=has_num, score=score))
    return claims


def mark_corroboration(claims: list[Claim]) -> None:
    """Raise confidence when independent sources say similar things."""
    def key_tokens(c: Claim) -> set[str]:
        tokens: set[str] = set(re.findall(r"[A-Za-z0-9]+", c.text.lower()))
        # Japanese: character bigrams over kana/kanji runs approximate
        # word overlap well enough for corroboration checks.
        for run in re.findall(r"[぀-ヿ一-鿿]{2,}", c.text):
            tokens.update(run[i:i + 2] for i in range(len(run) - 1))
        return tokens

    for i, claim in enumerate(claims):
        tokens = key_tokens(claim)
        if not tokens:
            continue
        for j, other in enumerate(claims):
            if i == j or other.source_url == claim.source_url:
                continue
            overlap = tokens & key_tokens(other)
            if len(overlap) >= 5 and len(overlap) >= len(tokens) // 3:
                if other.source_url not in claim.corroborated_by:
                    claim.corroborated_by.append(other.source_url)
    for claim in claims:
        if claim.corroborated_by and claim.confidence != "High":
            claim.confidence = "Medium" if claim.confidence == "Low" else "High"
            claim.confidence_why += "; corroborated by another source"
