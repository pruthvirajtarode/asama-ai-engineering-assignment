"""Non-secret platform settings endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine, get_db
from app.models.models import PlatformSetting
from app.schemas.schemas import PlatformSettingsResponse, PlatformSettingsUpdateRequest

router = APIRouter(prefix="/settings", tags=["Settings"])


def _get_persisted_overrides(db: Session) -> dict:
    row = db.query(PlatformSetting).filter(PlatformSetting.key == "routing").first()
    return dict(row.value) if row and isinstance(row.value, dict) else {}


@router.get("", response_model=PlatformSettingsResponse)
def get_platform_settings(db: Session = Depends(get_db)):
    """Return safe, non-secret runtime configuration."""
    settings = get_settings()
    overrides = _get_persisted_overrides(db)

    return PlatformSettingsResponse(
        api_version="v1",
        environment=settings.APP_ENV,
        database_dialect=engine.dialect.name,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        embedding_model=settings.EMBEDDING_MODEL,
        reranker_provider=settings.RERANKER_PROVIDER,
        reranker_model=settings.RERANKER_MODEL,
        routing_top_k=int(overrides.get("top_k", settings.ROUTING_TOP_K)),
        routing_threshold=float(overrides.get("threshold", settings.ROUTING_THRESHOLD)),
        routing_max_notifications=int(
            overrides.get("max_notifications", settings.ROUTING_MAX_NOTIFICATIONS)
        ),
        webhook_timeout_seconds=float(
            overrides.get("webhook_timeout_seconds", settings.WEBHOOK_TIMEOUT_SECONDS)
        ),
        webhook_max_retries=int(overrides.get("webhook_max_retries", settings.WEBHOOK_MAX_RETRIES)),
        webhook_circuit_breaker_threshold=settings.WEBHOOK_CIRCUIT_BREAKER_THRESHOLD,
        celery_enabled=settings.USE_CELERY,
        openai_configured=bool(settings.OPENAI_API_KEY),
        hmac_signing_enabled=True,
        feedback_min_observations=settings.FEEDBACK_MIN_OBSERVATIONS,
        feedback_max_adjustment=settings.FEEDBACK_MAX_ADJUSTMENT,
    )


@router.patch("", response_model=PlatformSettingsResponse)
def update_platform_settings(
    payload: PlatformSettingsUpdateRequest,
    db: Session = Depends(get_db),
):
    row = db.query(PlatformSetting).filter(PlatformSetting.key == "routing").first()
    data = dict(row.value) if row and isinstance(row.value, dict) else {}

    if payload.routing_top_k is not None:
        data["top_k"] = payload.routing_top_k
    if payload.routing_threshold is not None:
        data["threshold"] = payload.routing_threshold
    if payload.routing_max_notifications is not None:
        data["max_notifications"] = payload.routing_max_notifications
    if payload.webhook_timeout_seconds is not None:
        data["webhook_timeout_seconds"] = payload.webhook_timeout_seconds
    if payload.webhook_max_retries is not None:
        data["webhook_max_retries"] = payload.webhook_max_retries

    if row is None:
        row = PlatformSetting(key="routing", value=data)
        db.add(row)
    else:
        row.value = data
    db.commit()
    return get_platform_settings(db)
