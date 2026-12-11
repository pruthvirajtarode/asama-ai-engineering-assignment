"""Asynchronous Celery tasks for post routing and webhook delivery."""

from __future__ import annotations

from app.core.database import SessionLocal
from app.models.models import Post
from app.routing.engine import evaluate_post_routing
from app.services.notification_service import deliver_webhook, enqueue_deliveries_for_post
from app.workers.celery_app import celery_app


def _run_route_and_notify(post_id: str) -> dict:
    db = SessionLocal()
    try:
        post = db.query(Post).filter(Post.id == post_id).first()
        if not post:
            return {"status": "not_found", "post_id": post_id}
        summary = evaluate_post_routing(db=db, post=post)
        selected_ids = [c.target_agent_id for c in summary.selected_agents]
        deliveries = enqueue_deliveries_for_post(db, post, selected_ids, deliver_immediately=True)
        return {
            "status": "completed",
            "post_id": post_id,
            "selected_count": len(selected_ids),
            "deliveries": len(deliveries),
        }
    finally:
        db.close()


def _run_deliver_webhook(delivery_id: str) -> dict:
    db = SessionLocal()
    try:
        delivery = deliver_webhook(db, delivery_id)
        return {
            "delivery_id": delivery.id,
            "status": delivery.delivery_status,
            "attempts": delivery.attempts,
        }
    finally:
        db.close()


if celery_app is not None:  # pragma: no cover
    @celery_app.task(name="agentconnect.process_post_routing", bind=True, max_retries=3)
    def process_post_routing_task(self, post_id: str) -> dict:
        return _run_route_and_notify(post_id)

    @celery_app.task(name="agentconnect.deliver_webhook", bind=True, max_retries=3)
    def deliver_webhook_task(self, delivery_id: str) -> dict:
        return _run_deliver_webhook(delivery_id)
else:
    process_post_routing_task = _run_route_and_notify
    deliver_webhook_task = _run_deliver_webhook
