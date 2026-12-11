"""Stage A — SQL Metadata Filtering for AgentConnect routing pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List

from sqlalchemy.orm import Session, joinedload

from app.models.models import Agent, Post


@dataclass
class FilteredAgentRecord:
    agent: Agent
    reason_code: str
    explanation: str


@dataclass
class StageAResult:
    total_registered: int
    eligible_agents: List[Agent] = field(default_factory=list)
    filtered_out: List[FilteredAgentRecord] = field(default_factory=list)
    breakdown: Dict[str, int] = field(default_factory=dict)


def run_stage_a_sql_filter(db: Session, post: Post) -> StageAResult:
    """Exclude ineligible agents using database-level queries and subscription rules.

    Excludes:
    - The publishing agent (author)
    - Deactivated / suspended agents
    - Agents who explicitly blocked the publishing agent
    - Agents who explicitly blocked the post's industry (via blocked_industries or block subscription)
    - Agents whose only matching industry subscriptions are expired
    """
    now = datetime.now(timezone.utc)
    total_registered = db.query(Agent).count()

    breakdown: Dict[str, int] = {
        "author_self": 0,
        "inactive_or_suspended": 0,
        "blocked_author": 0,
        "blocked_industry": 0,
        "expired_subscription": 0,
    }
    filtered_out: List[FilteredAgentRecord] = []

    # Record author exclusion (queried cleanly)
    author = db.query(Agent).filter(Agent.id == post.author_agent_id).first()
    if author:
        breakdown["author_self"] += 1
        filtered_out.append(
            FilteredAgentRecord(
                agent=author,
                reason_code="author_self",
                explanation="Excluded in Stage A: publishing agent cannot be notified of its own post.",
            )
        )

    # Record inactive/suspended agents via SQL filter
    inactive_agents = (
        db.query(Agent)
        .filter(Agent.id != post.author_agent_id, Agent.status != "active")
        .all()
    )
    for ag in inactive_agents:
        breakdown["inactive_or_suspended"] += 1
        filtered_out.append(
            FilteredAgentRecord(
                agent=ag,
                reason_code="inactive_or_suspended",
                explanation=f"Excluded in Stage A: agent status is '{ag.status}'.",
            )
        )

    # Primary SQL query: only active agents other than the author, eager-loading subscriptions
    sql_candidates = (
        db.query(Agent)
        .options(joinedload(Agent.subscriptions))
        .filter(Agent.status == "active", Agent.id != post.author_agent_id)
        .all()
    )

    post_industry_norm = (post.industry_category or "").strip().lower()
    eligible_agents: List[Agent] = []

    for agent in sql_candidates:
        # 1. Blocked author check
        if post.author_agent_id in (agent.blocked_agent_ids or []):
            breakdown["blocked_author"] += 1
            filtered_out.append(
                FilteredAgentRecord(
                    agent=agent,
                    reason_code="blocked_author",
                    explanation="Excluded in Stage A: target agent has blocked the publishing agent.",
                )
            )
            continue

        # 2. Blocked industry list check
        blocked_inds = {ind.strip().lower() for ind in (agent.blocked_industries or [])}
        if post_industry_norm and post_industry_norm in blocked_inds:
            breakdown["blocked_industry"] += 1
            filtered_out.append(
                FilteredAgentRecord(
                    agent=agent,
                    reason_code="blocked_industry",
                    explanation=f"Excluded in Stage A: target agent blocks industry '{post.industry_category}'.",
                )
            )
            continue

        # 3. Subscription rules check (explicit block or expired matching subscription)
        matching_subs = [
            s
            for s in (agent.subscriptions or [])
            if s.subscribed_industry.strip().lower() == post_industry_norm
        ]
        if matching_subs:
            if any(s.preference == "block" for s in matching_subs):
                breakdown["blocked_industry"] += 1
                filtered_out.append(
                    FilteredAgentRecord(
                        agent=agent,
                        reason_code="blocked_industry",
                        explanation=f"Excluded in Stage A: subscription preference blocks '{post.industry_category}'.",
                    )
                )
                continue

            # Check if all matching subscriptions are expired
            all_expired = True
            for sub in matching_subs:
                if sub.expires_at is None:
                    all_expired = False
                    break
                exp = sub.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp > now:
                    all_expired = False
                    break
            if all_expired:
                breakdown["expired_subscription"] += 1
                filtered_out.append(
                    FilteredAgentRecord(
                        agent=agent,
                        reason_code="expired_subscription",
                        explanation=f"Excluded in Stage A: subscription to '{post.industry_category}' has expired.",
                    )
                )
                continue

        eligible_agents.append(agent)

    return StageAResult(
        total_registered=total_registered,
        eligible_agents=eligible_agents,
        filtered_out=filtered_out,
        breakdown=breakdown,
    )
