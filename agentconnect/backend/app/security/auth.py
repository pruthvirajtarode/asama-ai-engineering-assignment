"""Agent API key generation, hashing, and FastAPI authentication dependencies."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional, Tuple

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import Agent


def generate_api_key() -> Tuple[str, str, str]:
    """Return (raw_api_key, prefix, salted_hash)."""
    raw = f"ac_live_{secrets.token_urlsafe(32)}"
    prefix = raw[:14]
    hashed = hash_api_key(raw)
    return raw, prefix, hashed


def generate_webhook_secret() -> str:
    return f"whsec_{secrets.token_hex(24)}"


def hash_api_key(raw_key: str) -> str:
    secret = get_settings().SECRET_KEY.encode("utf-8")
    return hmac.new(secret, raw_key.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_api_key(raw_key: str, expected_hash: str) -> bool:
    computed = hash_api_key(raw_key)
    return hmac.compare_digest(computed, expected_hash)


def _extract_token(
    x_agent_api_key: Optional[str],
    authorization: Optional[str],
) -> Optional[str]:
    if x_agent_api_key:
        return x_agent_api_key.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def get_optional_authenticated_agent(
    x_agent_api_key: Optional[str] = Header(default=None, alias="X-Agent-API-Key"),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[Agent]:
    token = _extract_token(x_agent_api_key, authorization)
    if not token:
        return None
    key_hash = hash_api_key(token)
    agent = db.query(Agent).filter(Agent.api_key_hash == key_hash).first()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agent API key.",
        )
    if agent.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Agent account is {agent.status}.",
        )
    return agent


def require_authenticated_agent(
    agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
) -> Agent:
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing agent authentication credentials (X-Agent-API-Key or Bearer token).",
        )
    return agent
