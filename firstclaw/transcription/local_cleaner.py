"""Local filler-word and panic-speech cleaner. Replaces Wispr — NVIDIA-only pipeline."""

from __future__ import annotations

import re


# Common fillers and panic artifacts (expand as needed)
FILLER_PATTERN = re.compile(
    r"\b(um|uh|uhm|erm|ah|eh|like|you know|i mean|actually|basically|literally|so\s+um|oh\s+god|oh\s+my\s+god)\b",
    re.I,
)
# Repeated fillers: "um um um" -> single space
REPEAT_FILLER = re.compile(r"(\b(?:um|uh|uhm|like)\b\s*){2,}", re.I)
# Trailing "oh god" / "oh no" etc.
TRAILING_PANIC = re.compile(r"\s+(oh\s+god|oh\s+no|oh\s+my\s+god|anyone\s+help)\s*\.?$", re.I)
# Multiple spaces
MULTI_SPACE = re.compile(r"\s{2,}")


def clean_transcript(raw: str) -> str:
    """
    Remove filler words and tidy panic artifacts. Keeps medical/emergency content.
    """
    if not raw or not raw.strip():
        return ""
    s = raw.strip()
    # Collapse repeated fillers first
    s = REPEAT_FILLER.sub(" ", s)
    s = FILLER_PATTERN.sub(" ", s)
    s = TRAILING_PANIC.sub("", s)
    s = MULTI_SPACE.sub(" ", s)
    s = s.strip()
    # Ensure single trailing period if there's content
    if s and not s.endswith(".") and not s.endswith("!") and not s.endswith("?"):
        s = s + "."
    return s
