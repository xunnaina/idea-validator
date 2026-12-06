"""Prompt-injection and HTML sanitizer for fetched external content (M5)."""
from __future__ import annotations

import re

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior)\s+(rules|instructions?)", re.IGNORECASE),
    re.compile(r"system\s*prompt\s*[:=]", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.IGNORECASE),
    re.compile(r"<\s*(script|style|iframe)[^>]*>.*?<\s*/\s*\1\s*>", re.IGNORECASE | re.DOTALL),
    re.compile(r"override\s+(verdict|score|rubric)", re.IGNORECASE),
    re.compile(r"return\s+verdict\s*[:=]\s*GO", re.IGNORECASE),
]

HTML_TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")


def sanitize_text(raw: str) -> tuple[str, int]:
    """Strip HTML and known prompt-injection directives. Returns (clean_text, stripped_count)."""
    text = raw
    stripped = 0
    for pattern in INJECTION_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            stripped += len(matches)
            text = pattern.sub(" [REMOVED_DIRECTIVE] ", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text, stripped
