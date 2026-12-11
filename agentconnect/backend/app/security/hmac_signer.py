"""HMAC-SHA256 webhook signing and verification."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Tuple


def canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def sign_webhook_payload(
    secret: str,
    payload: Dict[str, Any],
    timestamp: int | None = None,
) -> Tuple[str, str]:
    """Compute HMAC-SHA256 signature over '<timestamp>.<canonical_json>'."""
    ts = str(timestamp if timestamp is not None else int(time.time()))
    body = canonical_json(payload)
    signed_content = f"{ts}.{body}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    return ts, f"sha256={digest}"


def verify_webhook_signature(
    secret: str,
    payload: Dict[str, Any],
    timestamp: str,
    signature: str,
    tolerance_seconds: int = 300,
) -> bool:
    """Verify HMAC signature and guard against replay attacks."""
    try:
        ts_int = int(timestamp)
    except ValueError:
        return False

    if abs(int(time.time()) - ts_int) > tolerance_seconds:
        return False

    _, expected = sign_webhook_payload(secret, payload, timestamp=ts_int)
    return hmac.compare_digest(expected, signature)
