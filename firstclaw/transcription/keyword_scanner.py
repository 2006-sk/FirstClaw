"""Local keyword → severity_hint scanner. Zero latency, no external APIs. NVIDIA-only pipeline."""

from __future__ import annotations

import re
from typing import Optional

# Default emergency keywords (can be overridden via env)
DEFAULT_IMMEDIATE = [
    "bleeding", "blood", "unconscious", "not breathing", "no pulse",
    "cardiac", "seizure", "choking", "stroke", "heart attack",
    "not responsive", "unresponsive", "cpr", "drowning",
]
DEFAULT_DELAYED = [
    "broken", "fracture", "pain", "can't move", "can't move",
    "dislocated", "swollen", "injured", "fall", "fell",
]
DEFAULT_MINOR = [
    "cut", "scrape", "bruise", "sprain", "burn", "scratch",
]


def parse_keywords_from_env(
    immediate_str: Optional[str] = None,
    delayed_str: Optional[str] = None,
    minor_str: Optional[str] = None,
) -> tuple[list[str], list[str], list[str]]:
    """Parse comma-separated keyword strings from env. Empty/None = use defaults."""
    def parse(s: Optional[str], default: list[str]) -> list[str]:
        if not s or not s.strip():
            return default
        return [k.strip().lower() for k in s.split(",") if k.strip()]

    return (
        parse(immediate_str, DEFAULT_IMMEDIATE),
        parse(delayed_str, DEFAULT_DELAYED),
        parse(minor_str, DEFAULT_MINOR),
    )


class KeywordScanner:
    """Scans text for emergency keywords and returns severity_hint + list of matches."""

    def __init__(
        self,
        immediate_keywords: Optional[list[str]] = None,
        delayed_keywords: Optional[list[str]] = None,
        minor_keywords: Optional[list[str]] = None,
    ):
        self.immediate = immediate_keywords or DEFAULT_IMMEDIATE
        self.delayed = delayed_keywords or DEFAULT_DELAYED
        self.minor = minor_keywords or DEFAULT_MINOR
        # Word-boundary–friendly patterns (case-insensitive)
        self._immediate_re = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in self.immediate) + r")\b",
            re.I,
        )
        self._delayed_re = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in self.delayed) + r")\b",
            re.I,
        )
        self._minor_re = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in self.minor) + r")\b",
            re.I,
        )

    def scan(self, text: str) -> tuple[list[str], Optional[str]]:
        """
        Returns (detected_keywords, severity_hint).
        severity_hint is "IMMEDIATE" | "DELAYED" | "MINOR" | None (priority: IMMEDIATE > DELAYED > MINOR).
        """
        if not text or not text.strip():
            return [], None
        text_lower = text.lower()
        found: list[str] = []
        for m in self._immediate_re.finditer(text_lower):
            found.append(m.group(1).lower())
        for m in self._delayed_re.finditer(text_lower):
            found.append(m.group(1).lower())
        for m in self._minor_re.finditer(text_lower):
            found.append(m.group(1).lower())
        # Dedupe and preserve order
        seen = set()
        unique = []
        for w in found:
            if w not in seen:
                seen.add(w)
                unique.append(w)
        # Severity: first match wins by priority
        for w in unique:
            if w in self.immediate:
                return unique, "IMMEDIATE"
        for w in unique:
            if w in self.delayed:
                return unique, "DELAYED"
        for w in unique:
            if w in self.minor:
                return unique, "MINOR"
        return unique, None
