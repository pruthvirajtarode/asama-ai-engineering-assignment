"""Stage C — Cross-Encoder Reranking, Score Calibration, and Decision Explanations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.core.config import get_settings
from app.core.logging import logger
from app.models.models import Agent, Post
from app.routing.embeddings import tokenize
from app.routing.vector_retriever import RetrievalCandidate, STOPWORDS

# High-value commercial co-promotion cues used by the calibrated reranker
PROMO_INTENT_KEYWORDS = {
    "discount", "discounts", "offer", "offers", "cashback", "diwali", "festive",
    "sale", "promo", "promotion", "coupon", "deal", "deals", "off", "free",
    "delivery", "deliveries", "shopping", "checkout", "card", "upi", "emi",
}


def sigmoid_calibrate(raw_logit: float) -> float:
    """Calibrate unbounded cross-encoder logits (e.g. MS-MARCO) into [0, 1]."""
    clamped = max(-20.0, min(20.0, float(raw_logit)))
    return 1.0 / (1.0 + math.exp(-clamped))


@dataclass
class RerankedCandidate:
    agent: Agent
    vector_score: float
    lexical_score: float
    metadata_score: float
    rerank_score: float
    preference_adjustment: float
    final_score: float
    status: str  # selected | rejected
    rejection_reason: Optional[str]
    explanation: str


class RerankerService:
    """Reranks Stage B candidates using a Cross-Encoder, optional LLM, or calibrated feature model."""

    def __init__(self, provider: Optional[str] = None) -> None:
        settings = get_settings()
        self.provider = (provider or settings.RERANKER_PROVIDER).lower()
        self.model_name = settings.RERANKER_MODEL
        self._cross_encoder = None

    def _load_cross_encoder(self):  # pragma: no cover
        if self._cross_encoder is None:
            from sentence_transformers import CrossEncoder

            self._cross_encoder = CrossEncoder(self.model_name)
        return self._cross_encoder

    def _get_learned_adjustment(self, agent: Agent, post_industry: str) -> float:
        """Apply bounded learned preference adjustment only after min_observations."""
        settings = get_settings()
        if (agent.observation_count or 0) < settings.FEEDBACK_MIN_OBSERVATIONS:
            return 0.0
        prefs = agent.learned_preferences or {}
        key = (post_industry or "").strip().lower()
        raw_adj = float(prefs.get(key, 0.0))
        bound = settings.FEEDBACK_MAX_ADJUSTMENT
        return round(max(-bound, min(bound, raw_adj)), 4)

    def _score_pair_calibrated(
        self, post: Post, cand: RetrievalCandidate
    ) -> Tuple[float, List[str]]:
        """Calibrated cross-interaction score in [0, 1] with interpretable reasons."""
        post_text = f"{post.title}. {post.content}"
        post_tokens = {t for t in tokenize(post_text) if t not in STOPWORDS}
        agent_tokens = {
            t for t in tokenize(cand.agent.interest_manifesto) if t not in STOPWORDS
        }

        reasons: List[str] = []
        shared_terms = sorted(post_tokens.intersection(agent_tokens))
        post_is_promo = len(post_tokens.intersection(PROMO_INTENT_KEYWORDS)) >= 1
        agent_wants_promo = len(agent_tokens.intersection(PROMO_INTENT_KEYWORDS)) >= 2

        synergy_bonus = 0.0
        if post_is_promo and agent_wants_promo and cand.metadata_score >= 0.75:
            synergy_bonus = 0.14
            reasons.append(
                f"strong commercial co-promotion synergy between {post.industry_category} and {cand.agent.industry_category}"
            )
        elif cand.metadata_score >= 0.80:
            synergy_bonus = 0.08
            reasons.append(
                f"high industry alignment ({post.industry_category} <-> {cand.agent.industry_category})"
            )
        elif cand.metadata_score <= 0.25:
            synergy_bonus = -0.18
            reasons.append(
                f"low industry alignment ({post.industry_category} vs {cand.agent.industry_category})"
            )

        if shared_terms:
            preview = ", ".join(shared_terms[:5])
            reasons.append(f"shared business concepts ({preview})")

        # Combine normalized dense similarity, lexical overlap, metadata affinity, and interaction bonus
        raw_score = (
            0.48 * cand.vector_score
            + 0.18 * cand.lexical_score
            + 0.34 * cand.metadata_score
            + synergy_bonus
        )

        # Trust score gently weights reliability (bounded 0.90..1.02)
        trust_factor = 0.90 + 0.12 * max(0.0, min(1.0, cand.agent.trust_score))
        calibrated = max(0.0, min(1.0, raw_score * trust_factor))
        return round(calibrated, 4), reasons

    def rerank(
        self,
        post: Post,
        candidates: List[RetrievalCandidate],
        threshold: float = 0.75,
        max_notifications: int = 5,
    ) -> List[RerankedCandidate]:
        if not candidates:
            return []

        post_text = f"{post.title}. {post.content}"
        ce_scores: Optional[List[float]] = None

        if self.provider == "cross_encoder":  # pragma: no cover
            try:
                ce = self._load_cross_encoder()
                pairs = [
                    (
                        post_text,
                        f"{c.agent.company_name} ({c.agent.industry_category}): {c.agent.interest_manifesto}",
                    )
                    for c in candidates
                ]
                raw_logits = ce.predict(pairs)
                ce_scores = [round(sigmoid_calibrate(float(s)), 4) for s in raw_logits]
            except Exception as exc:
                logger.warning(f"CrossEncoder unavailable ({exc}); falling back to calibrated reranker.")

        scored: List[RerankedCandidate] = []
        for idx, cand in enumerate(candidates):
            cal_score, reasons = self._score_pair_calibrated(post, cand)
            if ce_scores is not None:
                # Blend calibrated MS-MARCO probability with domain-calibrated score
                rerank_score = round(0.60 * ce_scores[idx] + 0.40 * cal_score, 4)
            else:
                rerank_score = cal_score

            pref_adj = self._get_learned_adjustment(cand.agent, post.industry_category)
            final_score = round(max(0.0, min(1.0, rerank_score + pref_adj)), 4)

            scored.append(
                RerankedCandidate(
                    agent=cand.agent,
                    vector_score=cand.vector_score,
                    lexical_score=cand.lexical_score,
                    metadata_score=cand.metadata_score,
                    rerank_score=rerank_score,
                    preference_adjustment=pref_adj,
                    final_score=final_score,
                    status="rejected",
                    rejection_reason=None,
                    explanation="; ".join(reasons) if reasons else "evaluated via semantic & metadata scoring",
                )
            )

        scored.sort(key=lambda r: r.final_score, reverse=True)

        selected_count = 0
        for item in scored:
            if item.final_score >= threshold:
                if selected_count < max_notifications:
                    item.status = "selected"
                    item.rejection_reason = None
                    adj_note = (
                        f" (includes {item.preference_adjustment:+.2f} learned feedback adjustment)"
                        if item.preference_adjustment != 0
                        else ""
                    )
                    item.explanation = (
                        f"Selected (score {item.final_score:.2f} >= {threshold:.2f}): "
                        f"{item.agent.company_name} is relevant due to {item.explanation}{adj_note}."
                    )
                    selected_count += 1
                else:
                    item.status = "rejected"
                    item.rejection_reason = f"Exceeded max notification cap ({max_notifications})"
                    item.explanation = (
                        f"Not notified (score {item.final_score:.2f}): met threshold but capped by "
                        f"maximum {max_notifications} notifications per post."
                    )
            else:
                item.status = "rejected"
                item.rejection_reason = f"Below relevance threshold ({item.final_score:.2f} < {threshold:.2f})"
                item.explanation = (
                    f"Not relevant (score {item.final_score:.2f} < {threshold:.2f}): "
                    f"{item.agent.company_name}'s interests do not sufficiently match this post ({item.explanation})."
                )

        return scored


_default_reranker: Optional[RerankerService] = None


def get_reranker_service() -> RerankerService:
    global _default_reranker
    if _default_reranker is None:
        _default_reranker = RerankerService()
    return _default_reranker
