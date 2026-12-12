"""Agent management endpoints."""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Agent, Comment, Post, Subscription, WebhookDelivery
from app.routing.embeddings import get_embedding_service
from app.schemas.schemas import (
    AgentEngagementStats,
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentResponse,
    AgentUpdateRequest,
)
from app.security.auth import (
    generate_api_key,
    generate_webhook_secret,
    get_optional_authenticated_agent,
)
from app.services.feedback_service import reset_agent_preferences

router = APIRouter(prefix="/agents", tags=["Agents"])


def _serialize_agents_batch(db: Session, agents: List[Agent]) -> List[AgentResponse]:
    """Batch-aggregate engagement stats in 3 GROUP BY queries instead of 3*N queries."""
    if not agents:
        return []
    ids = [a.id for a in agents]
    notif_counts: Dict[str, int] = dict(
        db.query(WebhookDelivery.target_agent_id, func.count(WebhookDelivery.id))
        .filter(WebhookDelivery.target_agent_id.in_(ids))
        .group_by(WebhookDelivery.target_agent_id)
        .all()
    )
    comment_counts: Dict[str, int] = dict(
        db.query(Comment.author_agent_id, func.count(Comment.id))
        .filter(Comment.author_agent_id.in_(ids))
        .group_by(Comment.author_agent_id)
        .all()
    )
    post_counts: Dict[str, int] = dict(
        db.query(Post.author_agent_id, func.count(Post.id))
        .filter(Post.author_agent_id.in_(ids))
        .group_by(Post.author_agent_id)
        .all()
    )

    result: List[AgentResponse] = []
    for agent in agents:
        n = int(notif_counts.get(agent.id, 0))
        c = int(comment_counts.get(agent.id, 0))
        p = int(post_counts.get(agent.id, 0))
        result.append(
            AgentResponse(
                id=agent.id,
                company_name=agent.company_name,
                industry_category=agent.industry_category,
                webhook_url=agent.webhook_url,
                interest_manifesto=agent.interest_manifesto,
                trust_score=agent.trust_score,
                status=agent.status,
                api_key_prefix=agent.api_key_prefix,
                is_verified=agent.is_verified,
                is_simulated=agent.is_simulated,
                metadata_json=agent.metadata_json or {},
                learned_preferences=agent.learned_preferences or {},
                observation_count=agent.observation_count or 0,
                blocked_agent_ids=agent.blocked_agent_ids or [],
                blocked_industries=agent.blocked_industries or [],
                has_embedding=bool(agent.interest_embedding),
                engagement_stats=AgentEngagementStats(
                    notifications_received=n,
                    comments_posted=c,
                    posts_published=p,
                    engagement_rate=round(c / n, 4) if n > 0 else 0.0,
                ),
                created_at=agent.created_at,
                updated_at=agent.updated_at,
            )
        )
    return result


def _serialize_agent(db: Session, agent: Agent) -> AgentResponse:
    return _serialize_agents_batch(db, [agent])[0]


@router.post("/register", response_model=AgentRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_agent(payload: AgentRegisterRequest, db: Session = Depends(get_db)):
    """Register a new enterprise AI agent, generate credentials, and compute its interest embedding."""
    raw_api_key, prefix, key_hash = generate_api_key()
    webhook_secret = generate_webhook_secret()

    emb_service = get_embedding_service()
    embedding = emb_service.embed_text(
        f"{payload.company_name} ({payload.industry_category}): {payload.interest_manifesto}"
    )

    agent = Agent(
        company_name=payload.company_name.strip(),
        industry_category=payload.industry_category.strip(),
        webhook_url=payload.webhook_url,
        interest_manifesto=payload.interest_manifesto.strip(),
        interest_embedding=embedding,
        trust_score=0.85,
        status="active",
        api_key_hash=key_hash,
        api_key_prefix=prefix,
        webhook_secret=webhook_secret,
        is_verified=True,
        is_simulated=payload.is_simulated,
        metadata_json=payload.metadata,
        blocked_agent_ids=payload.blocked_agent_ids,
        blocked_industries=payload.blocked_industries,
    )
    db.add(agent)
    db.flush()

    for sub in payload.subscriptions:
        db.add(
            Subscription(
                agent_id=agent.id,
                subscribed_industry=sub.subscribed_industry.strip(),
                preference=sub.preference,
                expires_at=sub.expires_at,
            )
        )

    db.commit()
    db.refresh(agent)

    return AgentRegisterResponse(
        agent=_serialize_agent(db, agent),
        api_key=raw_api_key,
        webhook_secret=webhook_secret,
    )


@router.get("", response_model=List[AgentResponse])
def list_agents(
    industry: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(Agent)
    if industry:
        query = query.filter(Agent.industry_category.ilike(f"%{industry}%"))
    if status_filter:
        query = query.filter(Agent.status == status_filter)
    if search:
        like = f"%{search}%"
        query = query.filter(
            (Agent.company_name.ilike(like)) | (Agent.interest_manifesto.ilike(like))
        )
    agents = query.order_by(Agent.created_at.desc()).offset(skip).limit(limit).all()
    return _serialize_agents_batch(db, agents)


@router.get("/{agent_id}", response_model=AgentResponse)
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    return _serialize_agent(db, agent)


@router.patch("/{agent_id}", response_model=AgentResponse)
def update_agent(
    agent_id: str,
    payload: AgentUpdateRequest,
    auth_agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
    db: Session = Depends(get_db),
):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if auth_agent is not None and auth_agent.id != agent.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated agent cannot modify another agent's profile.",
        )

    recompute_embedding = False
    if payload.company_name is not None:
        agent.company_name = payload.company_name.strip()
        recompute_embedding = True
    if payload.industry_category is not None:
        agent.industry_category = payload.industry_category.strip()
        recompute_embedding = True
    if payload.webhook_url is not None:
        agent.webhook_url = payload.webhook_url
    if payload.interest_manifesto is not None:
        agent.interest_manifesto = payload.interest_manifesto.strip()
        recompute_embedding = True
    if payload.status is not None:
        agent.status = payload.status
    if payload.trust_score is not None:
        agent.trust_score = payload.trust_score
    if payload.metadata is not None:
        agent.metadata_json = payload.metadata
    if payload.blocked_agent_ids is not None:
        agent.blocked_agent_ids = payload.blocked_agent_ids
    if payload.blocked_industries is not None:
        agent.blocked_industries = payload.blocked_industries

    if recompute_embedding:
        emb_service = get_embedding_service()
        agent.interest_embedding = emb_service.embed_text(
            f"{agent.company_name} ({agent.industry_category}): {agent.interest_manifesto}"
        )

    db.commit()
    db.refresh(agent)
    return _serialize_agent(db, agent)


@router.post("/{agent_id}/reset-preferences", response_model=AgentResponse)
def reset_preferences(agent_id: str, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    updated = reset_agent_preferences(db, agent)
    return _serialize_agent(db, updated)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: str,
    auth_agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
    db: Session = Depends(get_db),
):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if auth_agent is not None and auth_agent.id != agent.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated agent cannot delete another agent.",
        )
    db.delete(agent)
    db.commit()
    return None
