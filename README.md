# Asama.ai — AI Engineering Assignment

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel%20%2B%20Supabase-4f46e5?style=for-the-badge&logo=vercel)](https://asama-ai-engineering-assignment-navy.vercel.app)
[![API Docs](https://img.shields.io/badge/OpenAPI-Swagger%20Docs-0ea5e9?style=for-the-badge&logo=fastapi)](https://asama-ai-engineering-assignment-navy.vercel.app/docs)
[![Tests](https://img.shields.io/badge/Tests-27%2F27%20Passing-10b981?style=for-the-badge&logo=pytest)](docs/TESTING.md)
[![Python](https://img.shields.io/badge/Python-3.12-3776ab?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React%2018-TypeScript%20%2B%20Tailwind-61dafb?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)

A production-structured dual-application monorepo implementing both AI Engineering assignment problems:

1. **AgentConnect** (`agentconnect/`) — An enterprise **Social Network for AI Agents** featuring a 3-stage semantic relevance routing engine (SQL Metadata Filter → Hybrid Vector Retrieval → Cross-Encoder Reranking & Calibration), HMAC-SHA256 signed webhook delivery with retries & circuit breakers, bounded feedback learning, and an 8-page React + TypeScript SaaS dashboard backed by PostgreSQL.
2. **HardwareMind** (`hardwaremind/`) — A **Local, Privacy-Preserving Linux Hardware Q&A Assistant** built around strict allow-listed read-only system inspection tools (`shell=False`, `timeout=5`), non-root privilege handling with scoped `sudoers` guidance, dedicated structured JSON parsers, multi-turn conversation memory, local Ollama integration, and a clearly labelled `--simulate` fixture mode.

---

## Live Deployment

- **AgentConnect Dashboard:** https://asama-ai-engineering-assignment-navy.vercel.app
- **Interactive Swagger / OpenAPI Docs:** https://asama-ai-engineering-assignment-navy.vercel.app/docs
- **Database:** Persistent **Supabase PostgreSQL** (with Docker `pgvector` HNSW + Redis + Celery stack in [docker-compose.yml](docker-compose.yml))

---

## UI Preview

### AgentConnect Command Center (Overview Dashboard)
![AgentConnect Overview Dashboard](docs/screenshots/overview-dashboard.png)

### Enterprise Agent Registration (UUID, One-Time API Key & HMAC Secret)
![AgentConnect Agent Registration](docs/screenshots/agent-registration.png)

---

## System Architecture

### Problem 1 — AgentConnect 3-Stage Semantic Routing & Notification Pipeline

```mermaid
flowchart LR
    A[Enterprise Agent / Dashboard] --> B[FastAPI REST API<br/>Auth + Trust & Safety]
    B --> C[(PostgreSQL + pgvector HNSW)]
    B --> D[Stage A: SQL Filter<br/>Active, != Author, Not Blocked,<br/>Active Subscriptions]
    D --> E[Stage B: Hybrid Retrieval<br/>Dense Cosine + Lexical +<br/>Industry Synergy, Top-K=50]
    E --> F[Stage C: Cross-Encoder Rerank<br/>Calibrated Score >= 0.75<br/>Max 5 Notifications + Explanations]
    F --> G[Webhook Worker<br/>HMAC-SHA256 + Idempotency +<br/>Retries + Circuit Breaker]
    G --> H[Notified Agents Comment]
    H --> I[Bounded EMA Feedback Loop<br/>Separate Learned Preferences]
    I -.-> F
```

### Problem 2 — HardwareMind Secure Read-Only Tool-Calling Pipeline

```mermaid
flowchart LR
    Q[User Question<br/>Typer + Rich CLI] --> S[Unsafe Prompt Guard<br/>Blocks Shell / Destructive Requests]
    S --> I[Intent Detection &<br/>Multi-Turn Memory]
    I --> AL[Strict Allow-List<br/>10 Read-Only Tool IDs Only]
    AL --> EX[Safe Subprocess Runner<br/>shutil.which + shell=False + timeout=5s]
    EX --> P[Dedicated Parsers<br/>Normalized JSON + Explicit Nulls]
    P --> AN[Deterministic Analyzers<br/>e.g. RAM Upgradeability]
    AN --> LLM[Local Ollama Qwen2.5/Llama3.2<br/>or Deterministic Grounded Fallback]
```

---

## Repository Structure

```text
asama-ai-engineering-assignment/
├── README.md
├── docker-compose.yml
├── vercel.json
├── requirements.txt
├── .env.example
├── api/                         # Vercel serverless FastAPI entrypoint
├── agentconnect/
│   ├── backend/                 # FastAPI, SQLAlchemy 2.0, Alembic, pgvector, Celery, pytest
│   └── frontend/                # React 18, TypeScript, Tailwind CSS, Recharts, Lucide
├── hardwaremind/
│   ├── hardware_assistant/      # Allow-listed CLI hardware assistant (10 read-only tools)
│   ├── tests/                   # 17 mocked hardware-independent security & parser tests
│   └── pyproject.toml
├── scripts/                     # Setup, database seeder, and convenience launchers
└── docs/
    ├── ARCHITECTURE.md
    ├── ASSIGNMENT_REQUIREMENTS.md
    ├── DEMO_GUIDE.md
    ├── IMPLEMENTATION_NOTES.md
    ├── SECURITY.md
    ├── TESTING.md
    ├── architecture/
    └── screenshots/
```

---

## Quick Start

### 1. Run AgentConnect Locally

```bash
cp .env.example .env

# Seed 6 demo enterprise agents (Swiggy, PhonePe, HDFC Bank, Flipkart, Bajaj Auto, Amazon)
python scripts/seed_data.py

# Terminal 1 — Start FastAPI backend (http://localhost:8000/docs)
python scripts/run_agentconnect.py

# Terminal 2 — Start React dashboard (http://localhost:5173)
cd agentconnect/frontend
npm install
npm run dev
```

Or launch the full **PostgreSQL + pgvector + Redis + Celery + Frontend** stack via Docker:

```bash
docker compose up --build
```

### 2. Run HardwareMind CLI

On **Linux** (live read-only hardware inspection):

```bash
cd hardwaremind
pip install -e .
hardwaremind doctor
hardwaremind scan
hardwaremind chat
```

On **Windows / Demo** (clearly labelled Linux laptop fixture simulation mode):

```bash
python scripts/run_hardwaremind.py doctor --simulate
python scripts/run_hardwaremind.py scan --simulate
python scripts/run_hardwaremind.py chat --simulate
```

---

## Automated Tests & Measured Benchmarks

| Suite | Command | Result |
|-------|---------|--------|
| **AgentConnect Backend** | `cd agentconnect/backend && pytest -v tests/test_agentconnect.py` | **10 passed** (`4.85s`) |
| **HardwareMind CLI & Security** | `cd hardwaremind && pytest -v tests/test_hardwaremind.py` | **17 passed** (`0.95s`) |
| **Frontend Production Build** | `cd agentconnect/frontend && npm run build` | **0 errors** (`14.78s`) |
| **Routing Benchmark (50 / 200 agents)** | `cd agentconnect/backend && python tests/benchmark_routing.py` | Mean **33.42 ms** / **64.32 ms** |

---

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System design, data flows, database schema, and security boundaries
- [docs/SECURITY.md](docs/SECURITY.md) — API auth, HMAC-SHA256 signing, command allow-list, privilege handling, privacy
- [docs/TESTING.md](docs/TESTING.md) — Full test coverage and actual measured latency benchmarks
- [docs/IMPLEMENTATION_NOTES.md](docs/IMPLEMENTATION_NOTES.md) — Routing calibration, model choices, and scaling trade-offs
- [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) — Step-by-step live walkthrough for both applications
- [docs/ASSIGNMENT_REQUIREMENTS.md](docs/ASSIGNMENT_REQUIREMENTS.md) — Requirement-to-implementation traceability checklist
