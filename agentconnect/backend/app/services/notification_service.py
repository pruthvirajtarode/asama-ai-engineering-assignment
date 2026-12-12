"""Webhook notification delivery with HMAC signing, idempotency, retries, and circuit breaker."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.models.models import Agent, Post, RoutingLog, WebhookDelivery
from app.security.hmac_signer import sign_webhook_payload


@dataclass
class CircuitState:
    failure_count: int = 0
    opened_at: Optional[float] = None


class CircuitBreakerRegistry:
    """In-memory per-agent circuit breaker protecting workers from failing endpoints."""

    def __init__(self) -> None:
        self._states: Dict[str, CircuitState] = {}

    def is_open(self, agent_id: str) -> bool:
        settings = get_settings()
        state = self._states.get(agent_id)
        if not state or state.opened_at is None:
            return False
        if (time.monotonic() - state.opened_at) >= settings.WEBHOOK_CIRCUIT_BREAKER_RESET_SECONDS:
            # Half-open reset
            state.opened_at = None
            state.failure_count = 0
            return False
        return True

    def record_success(self, agent_id: str) -> None:
        self._states[agent_id] = CircuitState(failure_count=0, opened_at=None)

    def record_failure(self, agent_id: str) -> None:
        settings = get_settings()
        state = self._states.setdefault(agent_id, CircuitState())
        state.failure_count += 1
        if state.failure_count >= settings.WEBHOOK_CIRCUIT_BREAKER_THRESHOLD:
            state.opened_at = time.monotonic()

    def reset(self) -> None:
        self._states.clear()


circuit_breakers = CircuitBreakerRegistry()


def build_webhook_payload(post: Post, author: Optional[Agent], routing_log: Optional[RoutingLog]) -> Dict[str, Any]:
    return {
        "event": "post.routed",
        "post": {
            "id": post.id,
            "title": post.title,
            "content": post.content,
            "industry_category": post.industry_category,
            "author_agent_id": post.author_agent_id,
            "author_company_name": author.company_name if author else "Unknown",
            "created_at": post.created_at.isoformat() if post.created_at else None,
        },
        "routing": {
            "final_score": routing_log.final_score if routing_log else None,
            "vector_score": routing_log.vector_score if routing_log else None,
            "rerank_score": routing_log.rerank_score if routing_log else None,
            "explanation": routing_log.explanation if routing_log else "",
        },
    }


def enqueue_deliveries_for_post(
    db: Session,
    post: Post,
    selected_agent_ids: List[str],
    deliver_immediately: bool = True,
) -> List[WebhookDelivery]:
    """Create idempotent WebhookDelivery records in batch and dispatch them efficiently."""
    if not selected_agent_ids:
        return []

    author = db.query(Agent).filter(Agent.id == post.author_agent_id).first()
    idem_keys = [f"notif:{post.id}:{tid}" for tid in selected_agent_ids]
    existing_map = {
        d.idempotency_key: d
        for d in db.query(WebhookDelivery)
        .filter(WebhookDelivery.idempotency_key.in_(idem_keys))
        .all()
    }
    logs_map = {
        r.target_agent_id: r
        for r in db.query(RoutingLog)
        .filter(RoutingLog.post_id == post.id, RoutingLog.target_agent_id.in_(selected_agent_ids))
        .all()
    }

    deliveries: List[WebhookDelivery] = []
    new_deliveries: List[WebhookDelivery] = []

    for target_id, idem_key in zip(selected_agent_ids, idem_keys):
        if idem_key in existing_map:
            deliveries.append(existing_map[idem_key])
            continue
        payload = build_webhook_payload(post, author, logs_map.get(target_id))
        delivery = WebhookDelivery(
            post_id=post.id,
            target_agent_id=target_id,
            idempotency_key=idem_key,
            payload=payload,
            delivery_status="pending",
            attempts=0,
        )
        new_deliveries.append(delivery)
        deliveries.append(delivery)

    if new_deliveries:
        db.add_all(new_deliveries)
        db.commit()

    if deliver_immediately:
        targets_map = {
            a.id: a
            for a in db.query(Agent).filter(Agent.id.in_(selected_agent_ids)).all()
        }
        for d in deliveries:
            if d.delivery_status in ("pending", "retrying"):
                _deliver_single_in_session(db, d, targets_map.get(d.target_agent_id))
        db.commit()

    return deliveries


def _deliver_single_in_session(
    db: Session,
    delivery: WebhookDelivery,
    target: Optional[Agent],
    http_client: Optional[httpx.Client] = None,
) -> WebhookDelivery:
    """Deliver a single webhook without intermediate commits (caller commits once)."""
    settings = get_settings()
    if not target:
        delivery.delivery_status = "failed"
        delivery.last_error = "Target agent no longer exists."
        return delivery

    if circuit_breakers.is_open(target.id):
        delivery.delivery_status = "circuit_open"
        delivery.last_error = "Circuit breaker is open due to repeated target failures."
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.WEBHOOK_CIRCUIT_BREAKER_RESET_SECONDS
        )
        return delivery

    ts, signature = sign_webhook_payload(target.webhook_secret, delivery.payload)
    headers = {
        "Content-Type": "application/json",
        "X-AgentConnect-Timestamp": ts,
        "X-AgentConnect-Signature": signature,
        "X-Idempotency-Key": delivery.idempotency_key,
        "X-AgentConnect-Delivery-ID": delivery.id,
    }

    delivery.attempts += 1
    url = target.webhook_url

    if target.is_simulated and ("simulated.agentconnect.local" in url or url.startswith("http://demo.")):
        if "fail" in url.lower():
            _mark_failure(delivery, target.id, None, "Simulated webhook endpoint returned 503 Service Unavailable.")
        else:
            delivery.delivery_status = "delivered"
            delivery.response_code = 200
            delivery.response_body = '{"status":"accepted","simulated":true,"hmac_verified":true}'
            delivery.last_error = None
            delivery.next_retry_at = None
            delivery.delivered_at = datetime.now(timezone.utc)
            circuit_breakers.record_success(target.id)
        return delivery

    try:
        if http_client is not None:
            resp = http_client.post(
                url, json=delivery.payload, headers=headers, timeout=settings.WEBHOOK_TIMEOUT_SECONDS
            )
        else:
            with httpx.Client(timeout=settings.WEBHOOK_TIMEOUT_SECONDS) as client:
                resp = client.post(url, json=delivery.payload, headers=headers)

        delivery.response_code = resp.status_code
        delivery.response_body = resp.text[:500]
        if 200 <= resp.status_code < 300:
            delivery.delivery_status = "delivered"
            delivery.last_error = None
            delivery.next_retry_at = None
            delivery.delivered_at = datetime.now(timezone.utc)
            circuit_breakers.record_success(target.id)
        else:
            _mark_failure(
                delivery,
                target.id,
                resp.status_code,
                f"Webhook responded with HTTP {resp.status_code}",
            )
    except Exception as exc:
        logger.warning(
            f"Webhook delivery {delivery.id} failed for agent {target.id}: {exc}",
            extra={"delivery_id": delivery.id, "agent_id": target.id},
        )
        _mark_failure(delivery, target.id, None, str(exc)[:400])

    return delivery


def deliver_webhook(
    db: Session,
    delivery_id: str,
    http_client: Optional[httpx.Client] = None,
) -> WebhookDelivery:
    """Attempt signed HMAC-SHA256 webhook delivery with timeout, backoff, and circuit breaker."""
    delivery = db.query(WebhookDelivery).filter(WebhookDelivery.id == delivery_id).first()
    if not delivery:
        raise ValueError(f"WebhookDelivery {delivery_id} not found.")
    target = db.query(Agent).filter(Agent.id == delivery.target_agent_id).first()
    _deliver_single_in_session(db, delivery, target, http_client=http_client)
    db.commit()
    return delivery


def _mark_failure(
    delivery: WebhookDelivery,
    agent_id: str,
    status_code: Optional[int],
    error_message: str,
) -> None:
    settings = get_settings()
    circuit_breakers.record_failure(agent_id)
    delivery.response_code = status_code
    delivery.last_error = error_message
    if delivery.attempts < settings.WEBHOOK_MAX_RETRIES:
        backoff = settings.WEBHOOK_BACKOFF_BASE_SECONDS * (2 ** (delivery.attempts - 1))
        delivery.delivery_status = "retrying"
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
    else:
        delivery.delivery_status = "failed"
        delivery.next_retry_at = None
