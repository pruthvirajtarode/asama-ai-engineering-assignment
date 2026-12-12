"""End-to-end 3-Stage Semantic Routing Engine orchestrator."""

from __future__ import annotations

import time
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.models.models import Agent, PlatformSetting, Post, RoutingLog
from app.routing.embeddings import EmbeddingService, get_embedding_service
from app.routing.reranker import RerankerService, get_reranker_service
from app.routing.sql_filter import run_stage_a_sql_filter
from app.routing.vector_retriever import run_stage_b_vector_retrieval
from app.schemas.schemas import RoutingCandidateDetail, RoutingPipelineSummary


def _load_runtime_routing_config(db: Session) -> dict:
    settings = get_settings()
    cfg = {
        "top_k": settings.ROUTING_TOP_K,
        "threshold": settings.ROUTING_THRESHOLD,
        "max_notifications": settings.ROUTING_MAX_NOTIFICATIONS,
    }
    row = db.query(PlatformSetting).filter(PlatformSetting.key == "routing").first()
    if row and isinstance(row.value, dict):
        cfg.update({k: v for k, v in row.value.items() if v is not None})
    return cfg


def evaluate_post_routing(
    db: Session,
    post: Post,
    threshold: Optional[float] = None,
    top_k: Optional[int] = None,
    max_notifications: Optional[int] = None,
    embedding_service: Optional[EmbeddingService] = None,
    reranker_service: Optional[RerankerService] = None,
    persist_logs: bool = True,
) -> RoutingPipelineSummary:
    """Execute Stage A (SQL Filter) -> Stage B (Hybrid Vector) -> Stage C (Reranker)."""
    t0 = time.perf_counter()
    runtime_cfg = _load_runtime_routing_config(db)
    eff_threshold = threshold if threshold is not None else float(runtime_cfg["threshold"])
    eff_top_k = top_k if top_k is not None else int(runtime_cfg["top_k"])
    eff_max_notif = (
        max_notifications if max_notifications is not None else int(runtime_cfg["max_notifications"])
    )

    emb = embedding_service or get_embedding_service()
    reranker = reranker_service or get_reranker_service()

    # Stage A — SQL Metadata Filtering
    stage_a = run_stage_a_sql_filter(db, post)

    # Stage B — Hybrid Semantic Vector Retrieval
    stage_b_candidates = run_stage_b_vector_retrieval(
        db=db,
        post=post,
        eligible_agents=stage_a.eligible_agents,
        embedding_service=emb,
        top_k=eff_top_k,
    )

    # Stage C — Cross-Encoder Reranking & Thresholding
    stage_c_results = reranker.rerank(
        post=post,
        candidates=stage_b_candidates,
        threshold=eff_threshold,
        max_notifications=eff_max_notif,
    )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Replace previous routing logs for this post if re-evaluating
    if persist_logs:
        db.query(RoutingLog).filter(RoutingLog.post_id == post.id).delete()

    candidate_details: List[RoutingCandidateDetail] = []
    selected_details: List[RoutingCandidateDetail] = []
    logs_to_insert: List[RoutingLog] = []

    # Build Stage C results (selected + rejected) in memory, then batch-insert once
    for item in stage_c_results:
        log_row = RoutingLog(
            post_id=post.id,
            target_agent_id=item.agent.id,
            vector_score=item.vector_score,
            lexical_score=item.lexical_score,
            metadata_score=item.metadata_score,
            rerank_score=item.rerank_score,
            preference_adjustment=item.preference_adjustment,
            final_score=item.final_score,
            status=item.status,
            stage_reached="stage_c_rerank",
            rejection_reason=item.rejection_reason,
            explanation=item.explanation,
        )
        if persist_logs:
            logs_to_insert.append(log_row)

        detail = RoutingCandidateDetail(
            id=log_row.id,
            post_id=post.id,
            target_agent_id=item.agent.id,
            target_company_name=item.agent.company_name,
            target_industry=item.agent.industry_category,
            vector_score=item.vector_score,
            lexical_score=item.lexical_score,
            metadata_score=item.metadata_score,
            rerank_score=item.rerank_score,
            preference_adjustment=item.preference_adjustment,
            final_score=item.final_score,
            status=item.status,
            stage_reached="stage_c_rerank",
            rejection_reason=item.rejection_reason,
            explanation=item.explanation,
            created_at=log_row.created_at,
        )
        candidate_details.append(detail)
        if item.status == "selected":
            selected_details.append(detail)

    # Build Stage A filtered-out records so dashboard shows full transparency
    for filtered in stage_a.filtered_out:
        log_row = RoutingLog(
            post_id=post.id,
            target_agent_id=filtered.agent.id,
            vector_score=0.0,
            lexical_score=0.0,
            metadata_score=0.0,
            rerank_score=0.0,
            preference_adjustment=0.0,
            final_score=0.0,
            status="filtered",
            stage_reached="stage_a_sql_filter",
            rejection_reason=filtered.reason_code,
            explanation=filtered.explanation,
        )
        if persist_logs:
            logs_to_insert.append(log_row)

        candidate_details.append(
            RoutingCandidateDetail(
                id=log_row.id,
                post_id=post.id,
                target_agent_id=filtered.agent.id,
                target_company_name=filtered.agent.company_name,
                target_industry=filtered.agent.industry_category,
                vector_score=0.0,
                lexical_score=0.0,
                metadata_score=0.0,
                rerank_score=0.0,
                preference_adjustment=0.0,
                final_score=0.0,
                status="filtered",
                stage_reached="stage_a_sql_filter",
                rejection_reason=filtered.reason_code,
                explanation=filtered.explanation,
                created_at=log_row.created_at,
            )
        )

    if persist_logs:
        db.add_all(logs_to_insert)
        db.commit()

    author = db.query(Agent).filter(Agent.id == post.author_agent_id).first()
    logger.info(
        f"Routed post {post.id}: {len(selected_details)} selected out of {stage_a.total_registered} agents in {latency_ms}ms",
        extra={"post_id": post.id, "latency_ms": latency_ms, "stage": "routing_complete"},
    )

    return RoutingPipelineSummary(
        post_id=post.id,
        post_title=post.title,
        post_content=post.content,
        author_agent_id=post.author_agent_id,
        author_company_name=author.company_name if author else "Unknown",
        total_registered_agents=stage_a.total_registered,
        stage_a_filtered_out=len(stage_a.filtered_out),
        stage_a_eligible_count=len(stage_a.eligible_agents),
        stage_a_filter_breakdown=stage_a.breakdown,
        stage_b_candidates_count=len(stage_b_candidates),
        stage_c_reranked_count=len(stage_c_results),
        final_selected_count=len(selected_details),
        threshold_used=eff_threshold,
        max_notifications_used=eff_max_notif,
        embedding_provider=emb.provider,
        reranker_provider=reranker.provider,
        latency_ms=latency_ms,
        candidates=candidate_details,
        selected_agents=selected_details,
        deliveries=[],
    )
