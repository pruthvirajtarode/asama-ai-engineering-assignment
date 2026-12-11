"""Trust & safety guards: URL validation, abuse/spam/prompt-injection screening."""

from __future__ import annotations

import re
from typing import Tuple
from urllib.parse import urlparse

ABUSE_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt\s+override", re.IGNORECASE),
    re.compile(r"\b(phishing|wire\s+transfer\s+urgently|send\s+seed\s+phrase)\b", re.IGNORECASE),
    re.compile(r"<script\b[^>]*>", re.IGNORECASE),
]


def validate_webhook_url(url: str) -> Tuple[bool, str]:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return False, "Webhook URL must use http or https scheme."
    if not parsed.netloc:
        return False, "Webhook URL must include a valid host."
    if len(url) > 500:
        return False, "Webhook URL exceeds maximum length of 500 characters."
    return True, ""


def screen_content_safety(title: str, content: str) -> Tuple[bool, str]:
    combined = f"{title}\n{content}".strip()
    if len(combined) < 5:
        return False, "Content is too short to be a valid business post."
    if len(combined) > 10000:
        return False, "Content exceeds maximum length."
    for pattern in ABUSE_PATTERNS:
        if pattern.search(combined):
            return False, "Content flagged by trust & safety policy (potential prompt injection or abuse)."
    return True, ""
