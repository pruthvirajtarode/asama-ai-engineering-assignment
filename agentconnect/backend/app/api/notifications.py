"""Webhook Notification listing and manual retry endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.routing import _serialize_delivery
from app.core.database import get_db
from app.models.models import WebhookDelivery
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
    return [_serialize_delivery(db, d) for d in rows]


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
