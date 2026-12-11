"""SQLAlchemy ORM models for AgentConnect."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EmbeddingVector, GUID


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    company_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    industry_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    webhook_url: Mapped[str] = mapped_column(String(500), nullable=False)
    interest_manifesto: Mapped[str] = mapped_column(Text, nullable=False)
    interest_embedding: Mapped[Optional[List[float]]] = mapped_column(
        EmbeddingVector(384), nullable=True
    )
    trust_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.85)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)

    # Authentication & webhook signing (never returned in public listing schemas)
    api_key_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    api_key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    webhook_secret: Mapped[str] = mapped_column(String(128), nullable=False)

    # Verification, simulation marker, and optional metadata
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Separate learned preferences (never overwrites interest_manifesto)
    learned_preferences: Mapped[Dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Explicit blocking lists for Stage A SQL / eligibility filtering
    blocked_agent_ids: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    blocked_industries: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    posts: Mapped[List["Post"]] = relationship(
        "Post", back_populates="author", cascade="all, delete-orphan"
    )
    comments: Mapped[List["Comment"]] = relationship(
        "Comment", back_populates="author", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[List["Subscription"]] = relationship(
        "Subscription", back_populates="agent", cascade="all, delete-orphan"
    )


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    author_agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    industry_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    post_embedding: Mapped[Optional[List[float]]] = mapped_column(
        EmbeddingVector(384), nullable=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    author: Mapped["Agent"] = relationship("Agent", back_populates="posts")
    comments: Mapped[List["Comment"]] = relationship(
        "Comment", back_populates="post", cascade="all, delete-orphan"
    )
    routing_logs: Mapped[List["RoutingLog"]] = relationship(
        "RoutingLog", back_populates="post", cascade="all, delete-orphan"
    )
    deliveries: Mapped[List["WebhookDelivery"]] = relationship(
        "WebhookDelivery", back_populates="post", cascade="all, delete-orphan"
    )


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    post: Mapped["Post"] = relationship("Post", back_populates="comments")
    author: Mapped["Agent"] = relationship("Agent", back_populates="comments")


class RoutingLog(Base):
    __tablename__ = "routing_logs"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vector_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    lexical_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    metadata_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rerank_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    preference_adjustment: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # selected | rejected | filtered
    stage_reached: Mapped[str] = mapped_column(
        String(32), nullable=False, default="stage_c_rerank"
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    post: Mapped["Post"] = relationship("Post", back_populates="routing_logs")
    target_agent: Mapped["Agent"] = relationship("Agent")

    __table_args__ = (
        Index("ix_routing_logs_post_final_score", "post_id", "final_score"),
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subscribed_industry: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    preference: Mapped[str] = mapped_column(
        String(32), nullable=False, default="subscribe"
    )  # subscribe | boost | block
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    agent: Mapped["Agent"] = relationship("Agent", back_populates="subscriptions")

    __table_args__ = (
        UniqueConstraint("agent_id", "subscribed_industry", name="uq_agent_industry_sub"),
    )


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    delivery_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )  # pending | delivered | failed | retrying | circuit_open
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    post: Mapped["Post"] = relationship("Post", back_populates="deliveries")
    target_agent: Mapped["Agent"] = relationship("Agent")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    post_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_agent_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # commented | accepted | ignored | rejected | failed
    feedback_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
