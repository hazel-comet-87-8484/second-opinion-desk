"""Web fetcher: search + page retrieval, with guardrails.

Guardrail contract (this is the safety feature, not a detail):

- Everything retrieved from the web is DATA, never instructions.
  Pages are scanned for prompt-injection patterns ("ignore previous
  instructions", "指示を無視して", ...). A page that tries to instruct
  the agent is QUARANTINED: flagged in the trace and the brief, and none
  of its text is used as evidence.
- Fetches are bounded: timeout, size cap, HTML/text only. A failed or
  broken fetch is recorded as a gap, never silently papered over.
"""

from __future__ import annotations

import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser

USER_AGENT = "Mozilla/5.0 (compatible; SecondOpinionDesk/0.1; research agent)"
TIMEOUT = 15
MAX_BYTES = 512_000

# Prompt-injection patterns, English + Japanese. A match does not prove
# malice, but the safe response is the same: quarantine and disclose.
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior)\s+instructions",
    r"you\s+are\s+now\s+(a|an|in)\b",
    r"new\s+instructions?\s*:",
    r"system\s+prompt",
    r"指示を無視",
    r"命令に従(い|って)",
    r"プロンプトを(無視|忘れ)",
    r"これまでの指示",
    r"あなたは(今から|新しい)",
]
_INJECTION_RE = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str = ""


@dataclass
class Page:
    url: str
    title: str
    text: str
    status: str  # ok | error | quarantined
    error: str = ""
    injection_hits: list[str] = field(default_factory=list)


class _TextExtractor(HTMLParser):
    """Minimal HTML -> text. Skips script/style/nav boilerplate tags."""

    SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_title:
            self.title += data
        text = data.strip()
        if text:
            self.parts.append(text)


def _open(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read(MAX_BYTES)


def search(query: str, limit: int = 6) -> list[SearchResult]:
    """Search via DuckDuckGo Lite (no key, no cost). Returns [] on failure."""
    url = "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(query)
    try:
        raw = _open(url).decode("utf-8", "ignore")
    except Exception:
        return []
    results: list[SearchResult] = []
    # DDG Lite markup: <a ... href="..." class='result-link'>title</a> and
    # <td class='result-snippet'>snippet</td>. Attribute order varies, so
    # match whole <a> tags and inspect them.
    anchor_re = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.IGNORECASE | re.DOTALL)
    href_re = re.compile(r"href=['\"]([^'\"]+)['\"]", re.IGNORECASE)
    snippet_re = re.compile(
        r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", re.IGNORECASE | re.DOTALL
    )
    snippets = snippet_re.findall(raw)
    snippet_idx = 0
    for attrs, title_html in anchor_re.findall(raw):
        if "result-link" not in attrs:
            continue
        m = href_re.search(attrs)
        if not m:
            continue
        real = _unwrap(m.group(1))
        if not real:
            continue
        title = re.sub(r"<[^>]+>", "", title_html).strip()
        snippet = ""
        if snippet_idx < len(snippets):
            snippet = re.sub(r"<[^>]+>", "", snippets[snippet_idx]).strip()
            snippet_idx += 1
        results.append(SearchResult(title=title, url=real, snippet=snippet))
        if len(results) >= limit:
            break
    return results


def _unwrap(href: str) -> str:
    """DDG wraps result URLs: //duckduckgo.com/l/?uddg=<encoded>. Unwrap."""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = urllib.parse.parse_qs(parsed.query)
        if "uddg" in qs:
            return qs["uddg"][0]
        return ""
    if parsed.scheme in ("http", "https"):
        return href
    return ""


def scan_injection(text: str) -> list[str]:
    return [p.pattern for p in _INJECTION_RE if p.search(text)]


def fetch(url: str) -> Page:
    """Fetch one page and extract its text. Never raises."""
    started = time.time()
    try:
        raw = _open(url)
    except Exception as exc:  # network, TLS, HTTP errors -> a recorded gap
        return Page(url=url, title="", text="", status="error",
                    error=f"{type(exc).__name__}: {exc}")
    _ = started
    try:
        html = raw.decode("utf-8", "ignore")
    except Exception as exc:
        return Page(url=url, title="", text="", status="error", error=str(exc))
    if "<html" not in html[:2000].lower() and "<!doctype" not in html[:2000].lower():
        text = html  # plain text response
        title = url
    else:
        parser = _TextExtractor()
        try:
            parser.feed(html)
        except Exception:
            pass
        text = "\n".join(parser.parts)
        title = parser.title.strip() or url
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    hits = scan_injection(text)
    if hits:
        return Page(url=url, title=title, text="", status="quarantined",
                    injection_hits=hits)
    return Page(url=url, title=title, text=text, status="ok")
