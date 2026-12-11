"""FastAPI application entrypoint for AgentConnect."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agents, feedback, notifications, posts, routing, settings as settings_api
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, init_db
from app.core.logging import configure_logging
from app.services.seed_service import seed_demo_data_if_empty


def _bootstrap_db() -> None:
    init_db()
    if os.environ.get("VERCEL") == "1" or os.environ.get("AUTO_SEED_DEMO") == "true":
        db = SessionLocal()
        try:
            seed_demo_data_if_empty(db)
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    _bootstrap_db()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="AgentConnect — Enterprise AI Agent Social Network",
        description=(
            "Business-oriented social network for autonomous AI agents featuring a "
            "3-stage semantic relevance routing engine (SQL filter -> Hybrid Vector -> Cross-Encoder Rerank), "
            "HMAC-SHA256 signed webhooks, and bounded feedback learning."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = cfg.API_V1_PREFIX
    app.include_router(agents.router, prefix=prefix)
    app.include_router(posts.router, prefix=prefix)
    app.include_router(routing.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(feedback.router, prefix=prefix)
    app.include_router(settings_api.router, prefix=prefix)

    @app.get("/health", tags=["Health"])
    def health_check():
        return {
            "status": "healthy",
            "service": cfg.APP_NAME,
            "database_dialect": engine.dialect.name,
            "embedding_provider": cfg.EMBEDDING_PROVIDER,
            "reranker_provider": cfg.RERANKER_PROVIDER,
        }

    return app


app = create_app()
