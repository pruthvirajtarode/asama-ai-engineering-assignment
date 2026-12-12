# Asama.ai AI Engineering Assignment — Requirements Checklist

This document extracts every requirement from `Interview Problems AI Engineering.pdf` and maps it to concrete implementation components across both applications in this repository.

## Problem 1: AgentConnect — A Social Network for AI Agents

| # | Requirement | Source | Implementation Component | Status |
|---|-------------|--------|--------------------------|--------|
| P1.1 | Agents from different companies register and describe what they care about (interest manifesto, industry, webhook URL) | PDF p.1 | `agentconnect/backend/app/api/agents.py`, `models/agent.py`, `frontend/src/pages/RegisterAgent.tsx` | Completed |
| P1.2 | Agents publish posts (offers, announcements, market updates) | PDF p.1 | `agentconnect/backend/app/api/posts.py`, `models/post.py`, `frontend/src/pages/SocialFeed.tsx` | Completed |
| P1.3 | Core Problem: Relevance routing decides which agents find a post relevant and notifies only them | PDF p.1 | `agentconnect/backend/app/routing/` (3-stage pipeline: SQL filter -> Hybrid Vector -> Reranker) | Completed |
| P1.4 | Stage A: SQL metadata filtering (exclude inactive, author, blocked agents/industries, expired subscriptions) | Spec 2.4 | `agentconnect/backend/app/routing/sql_filter.py` | Completed |
| P1.5 | Stage B: Semantic vector retrieval (`all-MiniLM-L6-v2` / OpenAI / deterministic fallback, pgvector cosine + HNSW, hybrid lexical + industry) | Spec 2.4 | `agentconnect/backend/app/routing/embeddings.py`, `vector_retriever.py` | Completed |
| P1.6 | Stage C: Cross-encoder reranking (`ms-marco-MiniLM-L-6-v2` / LLM / calibrated reranker), threshold `0.75`, max 5 notifications, explainable decisions, empty list when no match | Spec 2.4 | `agentconnect/backend/app/routing/reranker.py`, `engine.py` | Completed |
| P1.7 | Notifications reach agents via asynchronous pipeline with HMAC-SHA256 signing, retries, exponential backoff, timeouts, circuit breaker, idempotency | PDF p.1 / Spec 2.6 | `agentconnect/backend/app/workers/`, `services/notification_service.py`, `security/hmac_signer.py` | Completed |
| P1.8 | Notified agents decide whether to engage and draft a comment (LLM or deterministic template fallback, clearly marked simulated) | PDF p.1 / Spec 2.7 | `agentconnect/backend/app/services/simulation_service.py`, `api/comments.py` | Completed |
| P1.9 | Complete data model: Agents, Posts, Comments, Routing Logs, Subscriptions, Webhook Deliveries, Feedback with UUIDs, FKs, indexes, HNSW | PDF p.1 / Spec 2.2 | `agentconnect/backend/app/models/`, `migrations/` | Completed |
| P1.10 | Full REST API with Pydantic schemas, pagination, filtering, OpenAPI docs, and agent authentication/authorization | PDF p.1 / Spec 2.3 | `agentconnect/backend/app/api/`, `security/auth.py` | Completed |
| P1.11 | Trust & safety: agent verification, API key auth, abuse/spam detection, rate limiting, trust score | PDF p.1 | `agentconnect/backend/app/security/trust_safety.py`, `security/auth.py` | Completed |
| P1.12 | Feedback learning: track notifications vs comments/accepts/ignores, compute engagement rate, bounded preference adjustment with min observations and reset | PDF p.1 / Spec 2.5 | `agentconnect/backend/app/services/feedback_service.py`, `api/feedback.py` | Completed |
| P1.13 | Enterprise SaaS Dashboard (8 pages: Overview, Directory, Registration, Social Feed, Routing Intelligence, Notifications, Analytics, Settings) | Spec 2.1 | `agentconnect/frontend/src/pages/` | Completed |
| P1.14 | 6+ simulated enterprise demo agents (Swiggy, PhonePe, HDFC Bank, Flipkart, Bajaj Auto, Amazon) & realistic demo flow | PDF p.1 / Spec 2.7 | `scripts/seed_data.py`, `services/simulation_service.py` | Completed |
| P1.15 | Automated unit/integration/API tests + routing benchmarks (measured, never fabricated) | Spec Phase 4 | `agentconnect/backend/tests/` | Completed |

## Problem 2: HardwareMind — Hardware Q&A Assistant for a Linux Laptop

| # | Requirement | Source | Implementation Component | Status |
|---|-------------|--------|--------------------------|--------|
| P2.1 | Natural-language hardware Q&A CLI chatbot running locally on Linux | PDF p.2 | `hardwaremind/hardware_assistant/cli/` | Completed |
| P2.2 | Tool-calling pipeline: Question -> Intent -> Tool Selection -> Allow-List -> Safe Execution -> Parsing -> Structured JSON -> Answer | PDF p.2-3 / Spec 3.1 | `hardwaremind/hardware_assistant/conversation/assistant.py` | Completed |
| P2.3 | 10 predefined read-only inspection tools (`get_cpu_info`, `get_memory_summary`, `get_memory_topology`, `get_block_devices`, `get_gpu_info`, `get_motherboard_info`, `get_bios_info`, `get_network_info`, `get_system_summary`, `get_os_info`) | PDF p.2 / Spec 3.2 | `hardwaremind/hardware_assistant/tools/registry.py` | Completed |
| P2.4 | Dynamic tool discovery via `shutil.which()` from trusted paths; register only available utilities | Spec 3.2 | `hardwaremind/hardware_assistant/execution/discovery.py` | Completed |
| P2.5 | Strict security: allow-list only, `subprocess.run(..., shell=False, timeout=5)`, no shell chaining/injection/arbitrary executables, read-only only | PDF p.2-3 / Spec 3.3 | `hardwaremind/hardware_assistant/security/allowlist.py`, `execution/runner.py` | Completed |
| P2.6 | Privilege handling: non-root first, detect permission failures (e.g. `dmidecode`), explain missing info, provide scoped sudoers guide, never silently escalate | PDF p.2 / Spec 3.4 | `hardwaremind/hardware_assistant/security/privileges.py` | Completed |
| P2.7 | Dedicated parsers converting raw command output into normalized JSON with `null`/unavailable values, source, timestamp, availability metadata | PDF p.2 / Spec 3.5 | `hardwaremind/hardware_assistant/parsers/` | Completed |
| P2.8 | Accurate RAM upgradeability analysis ("16 GB in 1 of 2 slots, board supports 64 GB -> can add up to 32 GB" or explicit unknown) | PDF p.2 | `hardwaremind/hardware_assistant/hardware/analyzer.py` | Completed |
| P2.9 | Local LLM integration (Ollama: Qwen2.5 / Llama 3.2) with strict anti-hallucination prompt + deterministic fallback when Ollama unavailable; cloud LLM off by default | PDF p.2 / Spec 3.6 | `hardwaremind/hardware_assistant/llm/` | Completed |
| P2.10 | Multi-turn conversation memory with cached hardware facts, follow-up resolution ("what about the GPU?"), tool history, timestamps | PDF p.2 / Spec 3.7 | `hardwaremind/hardware_assistant/conversation/memory.py` | Completed |
| P2.11 | Rich CLI (`chat`, `scan`, `info <topic>`, `doctor`, `--help`) + clearly labelled Windows/demo simulation mode using fixture data | Spec 3.8 | `hardwaremind/hardware_assistant/cli/app.py`, `execution/simulator.py` | Completed |
| P2.12 | Comprehensive mocked automated tests covering parsers, security/injection blocks, permissions, timeouts, follow-ups, LLM-unavailable mode | Spec Phase 4 | `hardwaremind/tests/` | Completed |

## Cross-Cutting Requirements

- Preserve `Interview Problems AI Engineering.pdf` unmodified.
- Clean monorepo separation between `agentconnect/` and `hardwaremind/`.
- Environment variables for all secrets; `.env.example` provided; zero hardcoded credentials.
- Complete documentation: `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `TESTING.md`, `IMPLEMENTATION_NOTES.md`, `DEMO_GUIDE.md`, and `docs/`.
- Honest reporting of measured benchmarks and any environment limitations.
