"""Feedback learning and platform analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Agent, Post
from app.schemas.schemas import AnalyticsSummary, FeedbackCreateRequest, FeedbackResponse
from app.services.feedback_service import compute_analytics, record_feedback

router = APIRouter(tags=["Feedback & Analytics"])


@router.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackCreateRequest, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.id == payload.post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    agent = db.query(Agent).filter(Agent.id == payload.target_agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target agent not found.")

    fb = record_feedback(
        db=db,
        post_id=payload.post_id,
        target_agent_id=payload.target_agent_id,
        feedback_type=payload.feedback_type,
        feedback_score=payload.feedback_score,
        notes=payload.notes,
    )
    return FeedbackResponse.model_validate(fb)


@router.get("/analytics", response_model=AnalyticsSummary)
def get_analytics(db: Session = Depends(get_db)):
    return compute_analytics(db)
