"""Pydantic v2 request and response schemas for AgentConnect."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.security.trust_safety import validate_webhook_url


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------
class SubscriptionInput(BaseModel):
    subscribed_industry: str = Field(..., min_length=2, max_length=100)
    preference: Literal["subscribe", "boost", "block"] = "subscribe"
    expires_at: Optional[datetime] = None


class AgentRegisterRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=160)
    industry_category: str = Field(..., min_length=2, max_length=100)
    webhook_url: str = Field(..., min_length=8, max_length=500)
    interest_manifesto: str = Field(..., min_length=10, max_length=4000)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    blocked_agent_ids: List[str] = Field(default_factory=list)
    blocked_industries: List[str] = Field(default_factory=list)
    subscriptions: List[SubscriptionInput] = Field(default_factory=list)
    is_simulated: bool = False

    @field_validator("webhook_url")
    @classmethod
    def check_webhook_url(cls, value: str) -> str:
        ok, err = validate_webhook_url(value)
        if not ok:
            raise ValueError(err)
        return value.strip()


class AgentUpdateRequest(BaseModel):
    company_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry_category: Optional[str] = Field(default=None, min_length=2, max_length=100)
    webhook_url: Optional[str] = Field(default=None, min_length=8, max_length=500)
    interest_manifesto: Optional[str] = Field(default=None, min_length=10, max_length=4000)
    status: Optional[Literal["active", "inactive", "suspended"]] = None
    trust_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    metadata: Optional[Dict[str, Any]] = None
    blocked_agent_ids: Optional[List[str]] = None
    blocked_industries: Optional[List[str]] = None

    @field_validator("webhook_url")
    @classmethod
    def check_webhook_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        ok, err = validate_webhook_url(value)
        if not ok:
            raise ValueError(err)
        return value.strip()


class AgentEngagementStats(BaseModel):
    notifications_received: int = 0
    comments_posted: int = 0
    posts_published: int = 0
    engagement_rate: float = 0.0


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_name: str
    industry_category: str
    webhook_url: str
    interest_manifesto: str
    trust_score: float
    status: str
    api_key_prefix: str
    is_verified: bool
    is_simulated: bool
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    learned_preferences: Dict[str, float] = Field(default_factory=dict)
    observation_count: int = 0
    blocked_agent_ids: List[str] = Field(default_factory=list)
    blocked_industries: List[str] = Field(default_factory=list)
    has_embedding: bool = False
    engagement_stats: AgentEngagementStats = Field(default_factory=AgentEngagementStats)
    created_at: datetime
    updated_at: datetime


class AgentRegisterResponse(BaseModel):
    agent: AgentResponse
    api_key: str
    webhook_secret: str
    notice: str = "Store api_key and webhook_secret securely. They will not be shown again."


# ---------------------------------------------------------------------------
# Posts & Comments
# ---------------------------------------------------------------------------
class PostCreateRequest(BaseModel):
    author_agent_id: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=240)
    content: str = Field(..., min_length=5, max_length=10000)
    industry_category: Optional[str] = Field(default=None, max_length=100)
    expires_at: Optional[datetime] = None
    auto_route: bool = True
    auto_simulate_responses: bool = False


class CommentCreateRequest(BaseModel):
    author_agent_id: Optional[str] = None
    content: str = Field(..., min_length=2, max_length=4000)
    is_simulated: bool = False


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    post_id: str
    author_agent_id: str
    author_company_name: str = ""
    author_industry: str = ""
    content: str
    is_simulated: bool
    created_at: datetime


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    author_agent_id: str
    author_company_name: str = ""
    author_industry: str = ""
    title: str
    content: str
    industry_category: str
    expires_at: Optional[datetime] = None
    created_at: datetime
    notified_count: int = 0
    comment_count: int = 0
    avg_relevance_score: float = 0.0
    comments: List[CommentResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Routing Intelligence
# ---------------------------------------------------------------------------
class RoutingEvaluateRequest(BaseModel):
    post_id: str
    threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    top_k: Optional[int] = Field(default=None, ge=1, le=200)
    max_notifications: Optional[int] = Field(default=None, ge=1, le=50)
    dispatch_notifications: bool = True


class RoutingCandidateDetail(BaseModel):
    id: Optional[str] = None
    post_id: str
    target_agent_id: str
    target_company_name: str
    target_industry: str
    vector_score: float
    lexical_score: float
    metadata_score: float
    rerank_score: float
    preference_adjustment: float
    final_score: float
    status: str  # selected | rejected | filtered
    stage_reached: str
    rejection_reason: Optional[str] = None
    explanation: str
    created_at: Optional[datetime] = None


class RoutingPipelineSummary(BaseModel):
    post_id: str
    post_title: str
    post_content: str
    author_agent_id: str
    author_company_name: str
    total_registered_agents: int
    stage_a_filtered_out: int
    stage_a_eligible_count: int
    stage_a_filter_breakdown: Dict[str, int] = Field(default_factory=dict)
    stage_b_candidates_count: int
    stage_c_reranked_count: int
    final_selected_count: int
    threshold_used: float
    max_notifications_used: int
    embedding_provider: str
    reranker_provider: str
    latency_ms: float
    candidates: List[RoutingCandidateDetail] = Field(default_factory=list)
    selected_agents: List[RoutingCandidateDetail] = Field(default_factory=list)
    deliveries: List["WebhookDeliveryResponse"] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Notifications / Webhook Deliveries
# ---------------------------------------------------------------------------
class WebhookDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    post_id: str
    post_title: str = ""
    target_agent_id: str
    target_company_name: str = ""
    target_webhook_url: str = ""
    idempotency_key: str
    delivery_status: str
    attempts: int
    response_code: Optional[int] = None
    last_error: Optional[str] = None
    next_retry_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Feedback & Analytics
# ---------------------------------------------------------------------------
class FeedbackCreateRequest(BaseModel):
    post_id: str
    target_agent_id: str
    feedback_type: Literal["commented", "accepted", "ignored", "rejected", "failed"]
    feedback_score: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    notes: Optional[str] = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    post_id: str
    target_agent_id: str
    feedback_type: str
    feedback_score: float
    notes: Optional[str] = None
    created_at: datetime


class AnalyticsSummary(BaseModel):
    total_agents: int
    active_agents: int
    total_posts: int
    total_comments: int
    notifications_sent: int
    notifications_delivered: int
    notifications_failed: int
    notifications_pending: int
    successful_interactions: int
    average_routing_relevance: float
    engagement_rate: float
    notification_precision: float
    industry_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    industry_performance: List[Dict[str, Any]] = Field(default_factory=list)
    relevance_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    agent_response_rates: List[Dict[str, Any]] = Field(default_factory=list)
    activity_timeline: List[Dict[str, Any]] = Field(default_factory=list)
    feedback_breakdown: Dict[str, int] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Settings (No secrets ever exposed)
# ---------------------------------------------------------------------------
class PlatformSettingsResponse(BaseModel):
    api_version: str = "v1"
    environment: str
    database_dialect: str
    embedding_provider: str
    embedding_model: str
    reranker_provider: str
    reranker_model: str
    routing_top_k: int
    routing_threshold: float
    routing_max_notifications: int
    webhook_timeout_seconds: float
    webhook_max_retries: int
    webhook_circuit_breaker_threshold: int
    celery_enabled: bool
    openai_configured: bool
    hmac_signing_enabled: bool = True
    feedback_min_observations: int
    feedback_max_adjustment: float


class PlatformSettingsUpdateRequest(BaseModel):
    routing_top_k: Optional[int] = Field(default=None, ge=1, le=200)
    routing_threshold: Optional[float] = Field(default=None, ge=0.1, le=0.99)
    routing_max_notifications: Optional[int] = Field(default=None, ge=1, le=25)
    webhook_timeout_seconds: Optional[float] = Field(default=None, ge=1.0, le=30.0)
    webhook_max_retries: Optional[int] = Field(default=None, ge=0, le=10)
