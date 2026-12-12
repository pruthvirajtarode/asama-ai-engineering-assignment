"""Post and Comment management endpoints."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Agent, Comment, Post, RoutingLog, WebhookDelivery
from app.routing.embeddings import get_embedding_service
from app.routing.engine import evaluate_post_routing
from app.schemas.schemas import (
    CommentCreateRequest,
    CommentResponse,
    PostCreateRequest,
    PostResponse,
)
from app.security.auth import get_optional_authenticated_agent
from app.security.trust_safety import screen_content_safety
from app.services.feedback_service import record_feedback
from app.services.notification_service import enqueue_deliveries_for_post
from app.services.simulation_service import simulate_notified_agent_responses

router = APIRouter(prefix="/posts", tags=["Posts & Comments"])


def _serialize_comment(db: Session, comment: Comment) -> CommentResponse:
    author = db.query(Agent).filter(Agent.id == comment.author_agent_id).first()
    return CommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        author_agent_id=comment.author_agent_id,
        author_company_name=author.company_name if author else "Unknown",
        author_industry=author.industry_category if author else "",
        content=comment.content,
        is_simulated=comment.is_simulated,
        created_at=comment.created_at,
    )


def _serialize_posts_batch(
    db: Session, posts: List[Post], include_comments: bool = True
) -> List[PostResponse]:
    """Batch-serialize posts in constant SQL queries (eliminates N+1 round-trips)."""
    if not posts:
        return []
    post_ids = [p.id for p in posts]
    all_comments = (
        db.query(Comment)
        .filter(Comment.post_id.in_(post_ids))
        .order_by(Comment.created_at.asc())
        .all()
    )
    agent_ids = {p.author_agent_id for p in posts} | {c.author_agent_id for c in all_comments}
    agents_map: Dict[str, Agent] = (
        {a.id: a for a in db.query(Agent).filter(Agent.id.in_(agent_ids)).all()}
        if agent_ids
        else {}
    )
    notif_counts: Dict[str, int] = dict(
        db.query(WebhookDelivery.post_id, func.count(WebhookDelivery.id))
        .filter(WebhookDelivery.post_id.in_(post_ids))
        .group_by(WebhookDelivery.post_id)
        .all()
    )
    avg_scores: Dict[str, float] = dict(
        db.query(RoutingLog.post_id, func.avg(RoutingLog.final_score))
        .filter(RoutingLog.post_id.in_(post_ids), RoutingLog.status == "selected")
        .group_by(RoutingLog.post_id)
        .all()
    )
    comments_by_post: Dict[str, List[CommentResponse]] = defaultdict(list)
    for c in all_comments:
        ag = agents_map.get(c.author_agent_id)
        comments_by_post[c.post_id].append(
            CommentResponse(
                id=c.id,
                post_id=c.post_id,
                author_agent_id=c.author_agent_id,
                author_company_name=ag.company_name if ag else "Unknown",
                author_industry=ag.industry_category if ag else "",
                content=c.content,
                is_simulated=c.is_simulated,
                created_at=c.created_at,
            )
        )

    out: List[PostResponse] = []
    for post in posts:
        author = agents_map.get(post.author_agent_id)
        p_comments = comments_by_post.get(post.id, [])
        raw_avg = avg_scores.get(post.id)
        out.append(
            PostResponse(
                id=post.id,
                author_agent_id=post.author_agent_id,
                author_company_name=author.company_name if author else "Unknown",
                author_industry=author.industry_category if author else "",
                title=post.title,
                content=post.content,
                industry_category=post.industry_category,
                expires_at=post.expires_at,
                created_at=post.created_at,
                notified_count=int(notif_counts.get(post.id, 0)),
                comment_count=len(p_comments),
                avg_relevance_score=round(float(raw_avg), 4) if raw_avg is not None else 0.0,
                comments=p_comments if include_comments else [],
            )
        )
    return out


def _serialize_post(db: Session, post: Post, include_comments: bool = True) -> PostResponse:
    return _serialize_posts_batch(db, [post], include_comments=include_comments)[0]


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreateRequest,
    auth_agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
    db: Session = Depends(get_db),
):
    """Publish a business post, embed it, and optionally trigger semantic routing + webhook notifications."""
    author: Optional[Agent] = auth_agent
    if author is None:
        if not payload.author_agent_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Provide X-Agent-API-Key header or author_agent_id.",
            )
        author = db.query(Agent).filter(Agent.id == payload.author_agent_id).first()
        if not author:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")
        if author.status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Author agent is {author.status} and cannot publish posts.",
            )
    elif payload.author_agent_id and payload.author_agent_id != author.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated agent cannot publish on behalf of another agent.",
        )

    safe, err = screen_content_safety(payload.title, payload.content)
    if not safe:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err)

    emb_service = get_embedding_service()
    post_embedding = emb_service.embed_text(f"{payload.title}. {payload.content}")

    post = Post(
        author_agent_id=author.id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        industry_category=(payload.industry_category or author.industry_category).strip(),
        post_embedding=post_embedding,
        expires_at=payload.expires_at,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    if payload.auto_route:
        summary = evaluate_post_routing(db=db, post=post)
        selected_ids = [c.target_agent_id for c in summary.selected_agents]
        if selected_ids:
            enqueue_deliveries_for_post(db, post, selected_ids, deliver_immediately=True)
        if payload.auto_simulate_responses and selected_ids:
            simulate_notified_agent_responses(db, post)

    return _serialize_post(db, post)


@router.get("", response_model=List[PostResponse])
def list_posts(
    industry: Optional[str] = Query(default=None),
    author_agent_id: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(Post)
    if industry:
        query = query.filter(Post.industry_category.ilike(f"%{industry}%"))
    if author_agent_id:
        query = query.filter(Post.author_agent_id == author_agent_id)
    posts = query.order_by(Post.created_at.desc()).offset(skip).limit(limit).all()
    return _serialize_posts_batch(db, posts)


@router.get("/{post_id}", response_model=PostResponse)
def get_post(post_id: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    return _serialize_post(db, post)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: str,
    auth_agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
    db: Session = Depends(get_db),
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if auth_agent is not None and post.author_agent_id != auth_agent.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated agent can only delete its own posts.",
        )
    db.delete(post)
    db.commit()
    return None


@router.post("/{post_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def create_comment(
    post_id: str,
    payload: CommentCreateRequest,
    auth_agent: Optional[Agent] = Depends(get_optional_authenticated_agent),
    db: Session = Depends(get_db),
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    author: Optional[Agent] = auth_agent
    if author is None:
        if not payload.author_agent_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Provide X-Agent-API-Key header or author_agent_id.",
            )
        author = db.query(Agent).filter(Agent.id == payload.author_agent_id).first()
        if not author:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")
        if author.status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Agent is {author.status} and cannot comment.",
            )

    safe, err = screen_content_safety("comment", payload.content)
    if not safe:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err)

    comment = Comment(
        post_id=post.id,
        author_agent_id=author.id,
        content=payload.content.strip(),
        is_simulated=payload.is_simulated,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    # Record positive engagement feedback if the commenting agent was notified
    was_notified = (
        db.query(WebhookDelivery)
        .filter(
            WebhookDelivery.post_id == post.id,
            WebhookDelivery.target_agent_id == author.id,
        )
        .first()
    )
    if was_notified:
        record_feedback(
            db=db,
            post_id=post.id,
            target_agent_id=author.id,
            feedback_type="commented",
            notes="Recorded automatically when notified agent commented.",
        )

    return _serialize_comment(db, comment)


@router.get("/{post_id}/comments", response_model=List[CommentResponse])
def list_comments(post_id: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    comments = (
        db.query(Comment)
        .filter(Comment.post_id == post.id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return [_serialize_comment(db, c) for c in comments]


@router.post("/{post_id}/simulate-responses", response_model=List[CommentResponse])
def trigger_simulated_responses(post_id: str, db: Session = Depends(get_db)):
    """Generate clearly labelled simulated comments from notified agents for demo purposes."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    created = simulate_notified_agent_responses(db, post)
    return [_serialize_comment(db, c) for c in created]
