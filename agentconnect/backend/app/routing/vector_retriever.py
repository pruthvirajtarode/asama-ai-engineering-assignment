"""Stage B — Hybrid Semantic Vector Retrieval (Dense + Lexical + Industry Metadata)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Agent, Post
from app.routing.embeddings import EmbeddingService, tokenize

STOPWORDS: Set[str] = {
    "the", "a", "an", "and", "or", "for", "on", "in", "to", "of", "with", "is",
    "are", "be", "this", "that", "from", "by", "at", "as", "our", "we", "all",
    "your", "their", "its", "can", "will", "more", "about", "into", "new",
}

# Cross-industry partnership synergy matrix (symmetric lookup)
INDUSTRY_SYNERGY: Dict[Tuple[str, str], float] = {
    ("food delivery", "payments and fintech"): 0.92,
    ("food delivery", "banking"): 0.88,
    ("food delivery", "e-commerce"): 0.65,
    ("food delivery", "e-commerce and cloud"): 0.60,
    ("food delivery", "logistics"): 0.72,
    ("e-commerce", "payments and fintech"): 0.90,
    ("e-commerce", "banking"): 0.88,
    ("e-commerce", "e-commerce and cloud"): 0.80,
    ("e-commerce", "logistics"): 0.82,
    ("e-commerce and cloud", "payments and fintech"): 0.85,
    ("e-commerce and cloud", "banking"): 0.82,
    ("payments and fintech", "banking"): 0.90,
    ("automotive", "banking"): 0.42,
    ("automotive", "payments and fintech"): 0.25,
    ("automotive", "food delivery"): 0.08,
    ("automotive", "e-commerce"): 0.18,
    ("automotive", "e-commerce and cloud"): 0.18,
}


def compute_industry_affinity(post_industry: str, agent: Agent) -> float:
    p = (post_industry or "").strip().lower()
    a = (agent.industry_category or "").strip().lower()
    if not p or not a:
        return 0.35
    if p == a:
        base = 0.85
    else:
        base = INDUSTRY_SYNERGY.get((p, a)) or INDUSTRY_SYNERGY.get((a, p)) or 0.22

    # Check explicit subscription boost
    for sub in agent.subscriptions or []:
        if sub.subscribed_industry.strip().lower() == p:
            if sub.preference == "boost":
                base = min(1.0, base + 0.15)
            elif sub.preference == "subscribe":
                base = min(1.0, base + 0.08)
    return round(base, 4)


def compute_lexical_relevance(post_text: str, manifesto_text: str) -> float:
    post_tokens = {t for t in tokenize(post_text) if t not in STOPWORDS and len(t) > 2}
    agent_tokens = {t for t in tokenize(manifesto_text) if t not in STOPWORDS and len(t) > 2}
    if not post_tokens or not agent_tokens:
        return 0.0
    overlap = post_tokens.intersection(agent_tokens)
    if not overlap:
        return 0.0
    # Overlap coefficient weighted with Jaccard to reward rich manifestos without penalizing length
    overlap_coeff = len(overlap) / min(len(post_tokens), len(agent_tokens))
    jaccard = len(overlap) / len(post_tokens.union(agent_tokens))
    score = 0.65 * overlap_coeff + 0.35 * jaccard
    return round(min(1.0, score), 4)


@dataclass
class RetrievalCandidate:
    agent: Agent
    vector_score: float
    lexical_score: float
    metadata_score: float
    hybrid_score: float


def run_stage_b_vector_retrieval(
    db: Session,
    post: Post,
    eligible_agents: List[Agent],
    embedding_service: EmbeddingService,
    top_k: int = 50,
) -> List[RetrievalCandidate]:
    """Retrieve top-K candidates combining dense cosine similarity, lexical relevance, and industry metadata."""
    if not eligible_agents:
        return []

    settings = get_settings()
    post_text = f"{post.title}. {post.content}"
    post_vec = post.post_embedding
    if not post_vec:
        post_vec = embedding_service.embed_text(post_text)
        post.post_embedding = post_vec

    # When running on PostgreSQL with pgvector, leverage HNSW cosine_distance ordering
    # directly for eligible IDs to scale to thousands of agents.
    ordered_agents = eligible_agents
    pg_vector_scores: Dict[str, float] = {}
    if settings.is_postgres and len(eligible_agents) > 0:
        try:  # pragma: no cover
            eligible_ids = [a.id for a in eligible_agents]
            dist_col = Agent.interest_embedding.cosine_distance(post_vec).label("distance")
            rows = (
                db.query(Agent, dist_col)
                .filter(Agent.id.in_(eligible_ids), Agent.interest_embedding.isnot(None))
                .order_by(dist_col)
                .limit(top_k * 2)
                .all()
            )
            ordered_agents = [row[0] for row in rows]
            for ag, dist in rows:
                pg_vector_scores[ag.id] = max(0.0, min(1.0, 1.0 - float(dist)))
        except Exception:
            ordered_agents = eligible_agents

    candidates: List[RetrievalCandidate] = []
    for agent in ordered_agents:
        if agent.id in pg_vector_scores:
            vec_score = pg_vector_scores[agent.id]
        else:
            agent_vec = agent.interest_embedding
            if not agent_vec:
                agent_vec = embedding_service.embed_text(
                    f"{agent.company_name} ({agent.industry_category}): {agent.interest_manifesto}"
                )
                agent.interest_embedding = agent_vec
            vec_score = embedding_service.cosine_similarity(post_vec, agent_vec)

        lex_score = compute_lexical_relevance(post_text, agent.interest_manifesto)
        meta_score = compute_industry_affinity(post.industry_category, agent)

        # Hybrid score: 55% dense semantic + 20% lexical + 25% industry metadata
        hybrid = round(0.55 * vec_score + 0.20 * lex_score + 0.25 * meta_score, 4)
        candidates.append(
            RetrievalCandidate(
                agent=agent,
                vector_score=round(vec_score, 4),
                lexical_score=lex_score,
                metadata_score=meta_score,
                hybrid_score=hybrid,
            )
        )

    candidates.sort(key=lambda c: c.hybrid_score, reverse=True)
    return candidates[:top_k]
