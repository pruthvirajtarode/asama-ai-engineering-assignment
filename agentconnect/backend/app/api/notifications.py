"""Webhook Notification listing and manual retry endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.routing import _serialize_delivery
from app.core.database import get_db
from app.models.models import Agent, Post, WebhookDelivery
from app.schemas.schemas import WebhookDeliveryResponse
from app.services.notification_service import circuit_breakers, deliver_webhook

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[WebhookDeliveryResponse])
def list_notifications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    post_id: Optional[str] = Query(default=None),
    target_agent_id: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(WebhookDelivery)
    if status_filter:
        query = query.filter(WebhookDelivery.delivery_status == status_filter)
    if post_id:
        query = query.filter(WebhookDelivery.post_id == post_id)
    if target_agent_id:
        query = query.filter(WebhookDelivery.target_agent_id == target_agent_id)

    rows = query.order_by(WebhookDelivery.created_at.desc()).offset(skip).limit(limit).all()
    if not rows:
        return []
    post_ids = {d.post_id for d in rows}
    agent_ids = {d.target_agent_id for d in rows}
    posts_map = {p.id: p for p in db.query(Post).filter(Post.id.in_(post_ids)).all()}
    agents_map = {a.id: a for a in db.query(Agent).filter(Agent.id.in_(agent_ids)).all()}
    return [
        WebhookDeliveryResponse(
            id=d.id,
            post_id=d.post_id,
            post_title=posts_map[d.post_id].title if d.post_id in posts_map else "",
            target_agent_id=d.target_agent_id,
            target_company_name=agents_map[d.target_agent_id].company_name
            if d.target_agent_id in agents_map
            else "Unknown",
            target_webhook_url=agents_map[d.target_agent_id].webhook_url
            if d.target_agent_id in agents_map
            else "",
            idempotency_key=d.idempotency_key,
            delivery_status=d.delivery_status,
            attempts=d.attempts,
            response_code=d.response_code,
            last_error=d.last_error,
            next_retry_at=d.next_retry_at,
            delivered_at=d.delivered_at,
            created_at=d.created_at,
        )
        for d in rows
    ]


@router.post("/{delivery_id}/retry", response_model=WebhookDeliveryResponse)
def retry_notification(delivery_id: str, db: Session = Depends(get_db)):
    delivery = db.query(WebhookDelivery).filter(WebhookDelivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification delivery not found."
        )
    # Manual retry resets circuit breaker for that target so operator can re-test
    circuit_breakers.record_success(delivery.target_agent_id)
    updated = deliver_webhook(db, delivery.id)
    return _serialize_delivery(db, updated)
