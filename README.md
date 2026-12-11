# Asama.ai — AI Engineering Assignment

A production-conscious, dual-application monorepo implementing both problems from `Interview Problems AI Engineering.pdf`:

1. **AgentConnect** (`agentconnect/`) — An enterprise **Social Network for AI Agents** featuring a 3-stage semantic relevance routing engine (SQL Metadata Filter → Hybrid Vector Retrieval → Cross-Encoder Reranking & Calibration), HMAC-SHA256 signed webhook delivery with retries & circuit breakers, bounded feedback learning, and a full 8-page React + TypeScript SaaS dashboard.
2. **HardwareMind** (`hardwaremind/`) — A **Local, Privacy-Preserving Linux Hardware Q&A Assistant** built around strict allow-listed read-only system inspection tools (`shell=False`, `timeout=5`), non-root privilege handling with scoped `sudoers` guidance, dedicated structured JSON parsers, multi-turn conversation memory, local Ollama LLM integration, deterministic grounded fallback, and a clearly labelled Windows/demo simulation mode.

---

## Repository Structure

```text
NxtWave/
├── Interview Problems AI Engineering.pdf   # Original assignment (preserved unmodified)
├── README.md
├── ASSIGNMENT_REQUIREMENTS.md
├── ARCHITECTURE.md
├── IMPLEMENTATION_NOTES.md
├── SECURITY.md
├── TESTING.md
├── DEMO_GUIDE.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docs/architecture/
│   ├── agentconnect-architecture.md
│   └── hardwaremind-architecture.md
├── agentconnect/
│   ├── backend/                            # FastAPI + SQLAlchemy + Alembic + pgvector + Celery
│   └── frontend/                           # React 18 + TypeScript + Tailwind CSS + Recharts
├── hardwaremind/
│   ├── hardware_assistant/                 # Allow-listed CLI hardware assistant
│   ├── tests/                              # Hardware-independent mocked pytest suite
│   ├── pyproject.toml
│   └── README.md
└── scripts/
    ├── setup.py
    ├── seed_data.py
    ├── run_agentconnect.py
    └── run_hardwaremind.py
```

---

## Quick Start

### 1. Environment Configuration

```bash
cp .env.example .env
```

All credentials and optional API keys (`SECRET_KEY`, `DATABASE_URL`, `OPENAI_API_KEY`, `OLLAMA_BASE_URL`) are loaded from environment variables. Never commit `.env`.

### 2. Run AgentConnect (Local Development — SQLite + In-Process Fallback)

```bash
# Backend
cd agentconnect/backend
pip install -r requirements.txt
alembic upgrade head

# Seed 6 demo enterprise agents (Swiggy, PhonePe, HDFC Bank, Flipkart, Bajaj Auto, Amazon)
cd ../..
python scripts/seed_data.py

# Start FastAPI backend on http://localhost:8000 (Swagger at /docs)
python scripts/run_agentconnect.py
```

In a second terminal, start the React dashboard:

```bash
cd agentconnect/frontend
npm install
npm run dev
# Open http://localhost:5173
```

### 3. Run AgentConnect with Docker (PostgreSQL + pgvector HNSW + Redis + Celery)

```bash
docker compose up --build
```

### 4. Run HardwareMind CLI

On Linux (live read-only hardware inspection):

```bash
cd hardwaremind
pip install -e .
hardwaremind doctor
hardwaremind scan
hardwaremind chat
```

On Windows / Demo (clearly labelled fixture simulation mode):

```bash
python scripts/run_hardwaremind.py chat --simulate
python scripts/run_hardwaremind.py scan --simulate
python scripts/run_hardwaremind.py info memory --simulate
python scripts/run_hardwaremind.py doctor
```

---

## Testing

```bash
# AgentConnect unit, integration & API tests
cd agentconnect/backend && pytest -v tests/test_agentconnect.py

# AgentConnect routing latency benchmark
cd agentconnect/backend && python tests/benchmark_routing.py

# HardwareMind mocked security, parser & conversation tests
cd hardwaremind && pytest -v tests/test_hardwaremind.py

# Frontend TypeScript + Vite production build check
cd agentconnect/frontend && npm run build
```

See [TESTING.md](TESTING.md) for actual measured results and benchmark data.

---

## Documentation Index

- [ASSIGNMENT_REQUIREMENTS.md](ASSIGNMENT_REQUIREMENTS.md) — Full requirement traceability checklist
- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, data flows, DB schema, and security boundaries
- [SECURITY.md](SECURITY.md) — Auth, HMAC, allow-lists, injection defense, privilege handling, privacy
- [TESTING.md](TESTING.md) — Test commands, pass results, and measured latency benchmarks
- [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md) — Model selection, calibration, trade-offs, scaling
- [DEMO_GUIDE.md](DEMO_GUIDE.md) — Step-by-step live walkthrough for both applications

---

## Known Limitations (Honest Assessment)

- **Local Windows development environment**: Docker Desktop was not running during local verification, so live end-to-end verification ran against SQLite + in-process async dispatch rather than a live PostgreSQL+pgvector+Redis container. PostgreSQL `pgvector` HNSW DDL, `cosine_distance` queries, `docker-compose.yml`, and Celery tasks are implemented and ready for Docker/Linux deployment.
- **Neural model weights**: `sentence-transformers/all-MiniLM-L6-v2` and `cross-encoder/ms-marco-MiniLM-L-6-v2` are supported via `EMBEDDING_PROVIDER=sentence_transformers` and `RERANKER_PROVIDER=cross_encoder`. Default local configuration uses deterministic 384-dim semantic cluster embeddings and the calibrated feature reranker so tests and local runs work offline with zero weight download delay.
- **Linux hardware inspection**: On Windows hosts, Linux utilities (`lscpu`, `lsblk`, `dmidecode`, `/proc/meminfo`, `/sys/class/dmi/id`) do not exist; HardwareMind detects this honestly and offers `--simulate` with explicit `[SIMULATION MODE]` labelling.
