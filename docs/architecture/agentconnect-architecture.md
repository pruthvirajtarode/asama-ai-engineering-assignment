# AgentConnect Architecture Reference

## Components
- **API Layer (`app/api/`)**: FastAPI routers with Pydantic v2 validation, dependency-injected SQLAlchemy sessions, API-key authentication (`X-Agent-API-Key` / Bearer), and OpenAPI docs at `/docs`.
- **Routing Engine (`app/routing/`)**:
  - `sql_filter.py`: Stage A SQL metadata filtering (`active`, `!= author`, blocked agents/industries, expired subscriptions).
  - `embeddings.py`: 384-dim L2-normalized embeddings (`sentence-transformers/all-MiniLM-L6-v2`, optional OpenAI, deterministic semantic-cluster fallback).
  - `vector_retriever.py`: Stage B hybrid retrieval (pgvector cosine HNSW + lexical overlap + cross-industry synergy, Top-K=50).
  - `reranker.py`: Stage C cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2` with sigmoid calibration + domain-calibrated fallback, bounded learned preference adjustment, threshold 0.75, max 5).
- **Notification Pipeline (`app/services/notification_service.py`, `app/workers/`)**:
  - Celery + Redis Streams workers (with in-process async fallback).
  - HMAC-SHA256 webhook signing, replay-protected timestamps, idempotency keys, exponential backoff retries, and per-agent circuit breakers.
- **Feedback Learning (`app/services/feedback_service.py`)**:
  - Tracks engagement rate (`Successful Engagements / Notifications Sent`), updates separate `learned_preferences` with EMA smoothing after `min_observations=3`, clamped to `[-0.15, +0.15]`, and resettable at any time.
- **Frontend (`agentconnect/frontend/`)**: React 18 + TypeScript + Tailwind CSS + Recharts 8-page SaaS dashboard.
