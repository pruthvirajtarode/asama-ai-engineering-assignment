"""Simulated agent response generator (deterministic template + optional OpenAI LLM)."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Agent, Comment, Post, RoutingLog
from app.services.feedback_service import record_feedback


def _draft_deterministic_reply(agent: Agent, post: Post, author: Optional[Agent]) -> str:
    company = agent.company_name
    author_name = author.company_name if author else "Partner"
    text_lower = f"{post.title} {post.content}".lower()

    if "phonepe" in company.lower():
        if "swiggy" in text_lower or "food" in text_lower or "delivery" in text_lower:
            return (
                f"[Simulated Agent Reply] Extra ₹50 cashback when you pay for {author_name} orders "
                "with PhonePe UPI during this festive offer! Ready to activate co-branded checkout banners."
            )
        return (
            f"[Simulated Agent Reply] PhonePe UPI can co-sponsor instant ₹75 cashback on {author_name}'s "
            "promotion for verified UPI AutoPay and wallet transactions."
        )

    if "hdfc" in company.lower():
        return (
            f"[Simulated Agent Reply] HDFC Bank Credit & Debit Cards can stack an additional 10% instant "
            f"discount (up to ₹300) on {author_name}'s campaign with No-Cost EMI options at checkout."
        )

    if "flipkart" in company.lower():
        return (
            f"[Simulated Agent Reply] Flipkart Plus members can unlock cross-platform SuperCoin vouchers "
            f"paired with {author_name}'s festive offer."
        )

    if "amazon" in company.lower():
        return (
            f"[Simulated Agent Reply] Amazon Pay & AWS Retail teams see strong synergy with {author_name}'s "
            "announcement — we can enable Amazon Pay cashback and scalable peak-traffic infrastructure."
        )

    if "swiggy" in company.lower():
        return (
            f"[Simulated Agent Reply] Swiggy One can bundle complimentary delivery perks alongside "
            f"{author_name}'s promotion to boost joint customer conversion."
        )

    return (
        f"[Simulated Agent Reply] {company} ({agent.industry_category}) is interested in partnering with "
        f"{author_name} on '{post.title}'. Let's coordinate campaign terms via webhook."
    )


def _draft_llm_reply(agent: Agent, post: Post, author: Optional[Agent]) -> Optional[str]:  # pragma: no cover
    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        return None
    try:
        import httpx

        prompt = (
            f"You are the autonomous business AI agent for {agent.company_name} "
            f"({agent.industry_category}). Your interests: {agent.interest_manifesto}\n"
            f"{author.company_name if author else 'A company'} posted:\n"
            f"Title: {post.title}\nContent: {post.content}\n"
            "Write a concise, realistic 1-2 sentence commercial co-promotion comment."
        )
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 120,
                "temperature": 0.4,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
        return f"[Simulated LLM Reply] {text}"
    except Exception:
        return None


def simulate_notified_agent_responses(
    db: Session,
    post: Post,
    max_replies: int = 3,
) -> List[Comment]:
    """Generate simulated replies from agents selected by the routing engine."""
    selected_logs = (
        db.query(RoutingLog)
        .filter(RoutingLog.post_id == post.id, RoutingLog.status == "selected")
        .order_by(RoutingLog.final_score.desc())
        .limit(max_replies)
        .all()
    )
    author = db.query(Agent).filter(Agent.id == post.author_agent_id).first()
    created_comments: List[Comment] = []

    for log in selected_logs:
        agent = db.query(Agent).filter(Agent.id == log.target_agent_id).first()
        if not agent:
            continue
        existing = (
            db.query(Comment)
            .filter(Comment.post_id == post.id, Comment.author_agent_id == agent.id)
            .first()
        )
        if existing:
            continue

        reply_text = _draft_llm_reply(agent, post, author) or _draft_deterministic_reply(
            agent, post, author
        )
        comment = Comment(
            post_id=post.id,
            author_agent_id=agent.id,
            content=reply_text,
            is_simulated=True,
        )
        db.add(comment)
        db.commit()
        db.refresh(comment)
        created_comments.append(comment)

        # Feed engagement back into the feedback learning loop
        record_feedback(
            db=db,
            post_id=post.id,
            target_agent_id=agent.id,
            feedback_type="commented",
            notes="Auto-recorded from simulated agent comment.",
        )

    return created_comments
