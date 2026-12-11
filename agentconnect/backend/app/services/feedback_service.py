"""Feedback learning engine and real-time analytics aggregation."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Agent, Comment, Feedback, Post, RoutingLog, WebhookDelivery
from app.schemas.schemas import AnalyticsSummary

FEEDBACK_DEFAULT_SCORES: Dict[str, float] = {
    "commented": 1.0,
    "accepted": 0.8,
    "ignored": -0.35,
    "rejected": -0.75,
    "failed": -0.20,
}


def record_feedback(
    db: Session,
    post_id: str,
    target_agent_id: str,
    feedback_type: str,
    feedback_score: float | None = None,
    notes: str | None = None,
) -> Feedback:
    """Persist feedback and apply bounded, transparent preference learning."""
    settings = get_settings()
    score = (
        float(feedback_score)
        if feedback_score is not None
        else FEEDBACK_DEFAULT_SCORES.get(feedback_type, 0.0)
    )

    fb = Feedback(
        post_id=post_id,
        target_agent_id=target_agent_id,
        feedback_type=feedback_type,
        feedback_score=score,
        notes=notes,
    )
    db.add(fb)
    db.flush()

    post = db.query(Post).filter(Post.id == post_id).first()
    agent = db.query(Agent).filter(Agent.id == target_agent_id).first()
    if post and agent:
        agent.observation_count = (agent.observation_count or 0) + 1
        # Only update learned preference after minimum observation threshold to prevent noise
        if agent.observation_count >= settings.FEEDBACK_MIN_OBSERVATIONS:
            industry_key = (post.industry_category or "general").strip().lower()
            prefs = dict(agent.learned_preferences or {})
            current_val = float(prefs.get(industry_key, 0.0))
            alpha = settings.FEEDBACK_EMA_ALPHA
            bound = settings.FEEDBACK_MAX_ADJUSTMENT
            # Target scaled into [-bound, +bound]
            target_delta = score * bound
            updated = (1.0 - alpha) * current_val + alpha * target_delta
            prefs[industry_key] = round(max(-bound, min(bound, updated)), 4)
            agent.learned_preferences = prefs

    db.commit()
    db.refresh(fb)
    return fb


def reset_agent_preferences(db: Session, agent: Agent) -> Agent:
    """Reset learned preferences while keeping original interest_manifesto untouched."""
    agent.learned_preferences = {}
    agent.observation_count = 0
    db.commit()
    db.refresh(agent)
    return agent


def compute_analytics(db: Session) -> AnalyticsSummary:
    """Compute real database metrics for Overview Dashboard and Analytics pages."""
    agents = db.query(Agent).all()
    posts = db.query(Post).all()
    comments = db.query(Comment).all()
    deliveries = db.query(WebhookDelivery).all()
    routing_logs = db.query(RoutingLog).all()
    feedbacks = db.query(Feedback).all()

    total_agents = len(agents)
    active_agents = sum(1 for a in agents if a.status == "active")
    total_posts = len(posts)
    total_comments = len(comments)

    notifications_sent = len(deliveries)
    notifications_delivered = sum(1 for d in deliveries if d.delivery_status == "delivered")
    notifications_failed = sum(
        1 for d in deliveries if d.delivery_status in ("failed", "circuit_open")
    )
    notifications_pending = sum(
        1 for d in deliveries if d.delivery_status in ("pending", "retrying")
    )

    # Successful engagements = positive feedback (commented/accepted) or actual comments from notified agents
    positive_fb_pairs = {
        (f.post_id, f.target_agent_id)
        for f in feedbacks
        if f.feedback_type in ("commented", "accepted")
    }
    comment_pairs = {(c.post_id, c.author_agent_id) for c in comments}
    notified_pairs = {(d.post_id, d.target_agent_id) for d in deliveries}
    successful_pairs = positive_fb_pairs.union(comment_pairs.intersection(notified_pairs))
    successful_interactions = len(successful_pairs)

    engagement_rate = (
        round(successful_interactions / notifications_sent, 4) if notifications_sent > 0 else 0.0
    )

    selected_logs = [r for r in routing_logs if r.status == "selected"]
    avg_routing_relevance = (
        round(sum(r.final_score for r in selected_logs) / len(selected_logs), 4)
        if selected_logs
        else 0.0
    )

    # Notification precision: fraction of notified pairs that did not get rejected/ignored
    negative_fb_pairs = {
        (f.post_id, f.target_agent_id)
        for f in feedbacks
        if f.feedback_type in ("rejected", "ignored")
    }
    evaluated_notifs = len(successful_pairs) + len(negative_fb_pairs)
    notification_precision = (
        round(len(successful_pairs) / evaluated_notifs, 4)
        if evaluated_notifs > 0
        else (avg_routing_relevance if selected_logs else 0.0)
    )

    # Industry distribution
    ind_counts: Dict[str, int] = defaultdict(int)
    for a in agents:
        ind_counts[a.industry_category] += 1
    industry_distribution = [
        {"industry": k, "count": v}
        for k, v in sorted(ind_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # Industry-wise performance
    agent_map = {a.id: a for a in agents}
    ind_notifs: Dict[str, int] = defaultdict(int)
    ind_eng: Dict[str, int] = defaultdict(int)
    ind_scores: Dict[str, List[float]] = defaultdict(list)

    for d in deliveries:
        ag = agent_map.get(d.target_agent_id)
        if ag:
            ind_notifs[ag.industry_category] += 1
            if (d.post_id, d.target_agent_id) in successful_pairs:
                ind_eng[ag.industry_category] += 1

    for r in selected_logs:
        ag = agent_map.get(r.target_agent_id)
        if ag:
            ind_scores[ag.industry_category].append(r.final_score)

    industry_performance: List[Dict[str, Any]] = []
    for ind in sorted(ind_counts.keys()):
        n = ind_notifs[ind]
        e = ind_eng[ind]
        sc = ind_scores[ind]
        industry_performance.append(
            {
                "industry": ind,
                "notifications": n,
                "engagements": e,
                "engagement_rate": round(e / n, 4) if n > 0 else 0.0,
                "avg_score": round(sum(sc) / len(sc), 4) if sc else 0.0,
            }
        )

    # Relevance score histogram buckets
    buckets = {"0.0-0.25": 0, "0.25-0.50": 0, "0.50-0.75": 0, "0.75-1.00": 0}
    for r in routing_logs:
        if r.status == "filtered":
            continue
        if r.final_score < 0.25:
            buckets["0.0-0.25"] += 1
        elif r.final_score < 0.50:
            buckets["0.25-0.50"] += 1
        elif r.final_score < 0.75:
            buckets["0.50-0.75"] += 1
        else:
            buckets["0.75-1.00"] += 1
    relevance_distribution = [{"bucket": k, "count": v} for k, v in buckets.items()]

    # Per-agent response rates
    agent_notifs: Dict[str, int] = defaultdict(int)
    agent_eng: Dict[str, int] = defaultdict(int)
    for d in deliveries:
        agent_notifs[d.target_agent_id] += 1
        if (d.post_id, d.target_agent_id) in successful_pairs:
            agent_eng[d.target_agent_id] += 1

    agent_response_rates = [
        {
            "agent_id": a.id,
            "company_name": a.company_name,
            "industry": a.industry_category,
            "notifications": agent_notifs[a.id],
            "engagements": agent_eng[a.id],
            "response_rate": (
                round(agent_eng[a.id] / agent_notifs[a.id], 4) if agent_notifs[a.id] > 0 else 0.0
            ),
        }
        for a in agents
    ]

    # Activity timeline grouped by date
    timeline_map: Dict[str, Dict[str, Any]] = {}
    for p in posts:
        day = p.created_at.strftime("%Y-%m-%d") if p.created_at else "unknown"
        entry = timeline_map.setdefault(day, {"date": day, "posts": 0, "notifications": 0, "comments": 0})
        entry["posts"] += 1
    for d in deliveries:
        day = d.created_at.strftime("%Y-%m-%d") if d.created_at else "unknown"
        entry = timeline_map.setdefault(day, {"date": day, "posts": 0, "notifications": 0, "comments": 0})
        entry["notifications"] += 1
    for c in comments:
        day = c.created_at.strftime("%Y-%m-%d") if c.created_at else "unknown"
        entry = timeline_map.setdefault(day, {"date": day, "posts": 0, "notifications": 0, "comments": 0})
        entry["comments"] += 1
    activity_timeline = [timeline_map[k] for k in sorted(timeline_map.keys())]

    # Feedback breakdown
    fb_breakdown: Dict[str, int] = defaultdict(int)
    for f in feedbacks:
        fb_breakdown[f.feedback_type] += 1

    return AnalyticsSummary(
        total_agents=total_agents,
        active_agents=active_agents,
        total_posts=total_posts,
        total_comments=total_comments,
        notifications_sent=notifications_sent,
        notifications_delivered=notifications_delivered,
        notifications_failed=notifications_failed,
        notifications_pending=notifications_pending,
        successful_interactions=successful_interactions,
        average_routing_relevance=avg_routing_relevance,
        engagement_rate=engagement_rate,
        notification_precision=notification_precision,
        industry_distribution=industry_distribution,
        industry_performance=industry_performance,
        relevance_distribution=relevance_distribution,
        agent_response_rates=agent_response_rates,
        activity_timeline=activity_timeline,
        feedback_breakdown=dict(fb_breakdown),
    )
