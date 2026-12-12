"""Routing Intelligence endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import Agent, Post, RoutingLog, WebhookDelivery
from app.routing.engine import evaluate_post_routing
from app.schemas.schemas import (
    RoutingCandidateDetail,
    RoutingEvaluateRequest,
    RoutingPipelineSummary,
    WebhookDeliveryResponse,
)
from app.services.notification_service import enqueue_deliveries_for_post

router = APIRouter(prefix="/routing", tags=["Routing Intelligence"])


def _serialize_delivery(db: Session, d: WebhookDelivery) -> WebhookDeliveryResponse:
    post = db.query(Post).filter(Post.id == d.post_id).first()
    agent = db.query(Agent).filter(Agent.id == d.target_agent_id).first()
    return WebhookDeliveryResponse(
        id=d.id,
        post_id=d.post_id,
        post_title=post.title if post else "",
        target_agent_id=d.target_agent_id,
        target_company_name=agent.company_name if agent else "Unknown",
        target_webhook_url=agent.webhook_url if agent else "",
        idempotency_key=d.idempotency_key,
        delivery_status=d.delivery_status,
        attempts=d.attempts,
        response_code=d.response_code,
        last_error=d.last_error,
        next_retry_at=d.next_retry_at,
        delivered_at=d.delivered_at,
        created_at=d.created_at,
    )


@router.post("/evaluate", response_model=RoutingPipelineSummary)
def evaluate_routing(payload: RoutingEvaluateRequest, db: Session = Depends(get_db)):
    """Run the 3-stage semantic routing pipeline for a post and optionally dispatch notifications."""
    post = db.query(Post).filter(Post.id == payload.post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    summary = evaluate_post_routing(
        db=db,
        post=post,
        threshold=payload.threshold,
        top_k=payload.top_k,
        max_notifications=payload.max_notifications,
    )

    if payload.dispatch_notifications and summary.selected_agents:
        selected_ids = [c.target_agent_id for c in summary.selected_agents]
        deliveries = enqueue_deliveries_for_post(db, post, selected_ids, deliver_immediately=True)
        summary.deliveries = [_serialize_delivery(db, d) for d in deliveries]
    else:
        existing_deliveries = (
            db.query(WebhookDelivery).filter(WebhookDelivery.post_id == post.id).all()
        )
        summary.deliveries = [_serialize_delivery(db, d) for d in existing_deliveries]

    return summary


@router.get("/logs", response_model=List[RoutingCandidateDetail])
def get_routing_logs(
    post_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(RoutingLog)
    if post_id:
        query = query.filter(RoutingLog.post_id == post_id)
    if status_filter:
        query = query.filter(RoutingLog.status == status_filter)

    rows = (
        query.order_by(RoutingLog.created_at.desc(), RoutingLog.final_score.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    agent_ids = {r.target_agent_id for r in rows}
    agents = {a.id: a for a in db.query(Agent).filter(Agent.id.in_(agent_ids)).all()} if agent_ids else {}

    return [
        RoutingCandidateDetail(
            id=r.id,
            post_id=r.post_id,
            target_agent_id=r.target_agent_id,
            target_company_name=agents[r.target_agent_id].company_name
            if r.target_agent_id in agents
            else "Unknown",
            target_industry=agents[r.target_agent_id].industry_category
            if r.target_agent_id in agents
            else "",
            vector_score=r.vector_score,
            lexical_score=r.lexical_score,
            metadata_score=r.metadata_score,
            rerank_score=r.rerank_score,
            preference_adjustment=r.preference_adjustment,
            final_score=r.final_score,
            status=r.status,
            stage_reached=r.stage_reached,
            rejection_reason=r.rejection_reason,
            explanation=r.explanation,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/post/{post_id}", response_model=RoutingPipelineSummary)
def get_post_routing_breakdown(post_id: str, db: Session = Depends(get_db)):
    """Return the complete stored 6-step routing intelligence view for a specific post."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    logs = (
        db.query(RoutingLog)
        .filter(RoutingLog.post_id == post.id)
        .order_by(RoutingLog.final_score.desc())
        .all()
    )
    if not logs:
        summary = evaluate_post_routing(db=db, post=post)
        existing_deliveries = (
            db.query(WebhookDelivery).filter(WebhookDelivery.post_id == post.id).all()
        )
        summary.deliveries = [_serialize_delivery(db, d) for d in existing_deliveries]
        return summary

    author = db.query(Agent).filter(Agent.id == post.author_agent_id).first()
    all_agents = {a.id: a for a in db.query(Agent).all()}
    settings = get_settings()

    candidates: List[RoutingCandidateDetail] = []
    selected: List[RoutingCandidateDetail] = []
    breakdown = {
        "author_self": 0,
        "inactive_or_suspended": 0,
        "blocked_author": 0,
        "blocked_industry": 0,
        "expired_subscription": 0,
    }
    filtered_count = 0
    reranked_count = 0

    for r in logs:
        ag = all_agents.get(r.target_agent_id)
        detail = RoutingCandidateDetail(
            id=r.id,
            post_id=r.post_id,
            target_agent_id=r.target_agent_id,
            target_company_name=ag.company_name if ag else "Unknown",
            target_industry=ag.industry_category if ag else "",
            vector_score=r.vector_score,
            lexical_score=r.lexical_score,
            metadata_score=r.metadata_score,
            rerank_score=r.rerank_score,
            preference_adjustment=r.preference_adjustment,
            final_score=r.final_score,
            status=r.status,
            stage_reached=r.stage_reached,
            rejection_reason=r.rejection_reason,
            explanation=r.explanation,
            created_at=r.created_at,
        )
        candidates.append(detail)
        if r.status == "filtered":
            filtered_count += 1
            if r.rejection_reason in breakdown:
                breakdown[r.rejection_reason] += 1
        else:
            reranked_count += 1
            if r.status == "selected":
                selected.append(detail)

    deliveries = (
        db.query(WebhookDelivery)
        .filter(WebhookDelivery.post_id == post.id)
        .order_by(WebhookDelivery.created_at.desc())
        .all()
    )

    serialized_deliveries = [
        WebhookDeliveryResponse(
            id=d.id,
            post_id=d.post_id,
            post_title=post.title,
            target_agent_id=d.target_agent_id,
            target_company_name=all_agents[d.target_agent_id].company_name
            if d.target_agent_id in all_agents
            else "Unknown",
            target_webhook_url=all_agents[d.target_agent_id].webhook_url
            if d.target_agent_id in all_agents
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
        for d in deliveries
    ]

    return RoutingPipelineSummary(
        post_id=post.id,
        post_title=post.title,
        post_content=post.content,
        author_agent_id=post.author_agent_id,
        author_company_name=author.company_name if author else "Unknown",
        total_registered_agents=len(all_agents),
        stage_a_filtered_out=filtered_count,
        stage_a_eligible_count=reranked_count,
        stage_a_filter_breakdown=breakdown,
        stage_b_candidates_count=reranked_count,
        stage_c_reranked_count=reranked_count,
        final_selected_count=len(selected),
        threshold_used=settings.ROUTING_THRESHOLD,
        max_notifications_used=settings.ROUTING_MAX_NOTIFICATIONS,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        reranker_provider=settings.RERANKER_PROVIDER,
        latency_ms=0.0,
        candidates=candidates,
        selected_agents=selected,
        deliveries=serialized_deliveries,
    )
