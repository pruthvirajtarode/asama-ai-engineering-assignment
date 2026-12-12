# Implementation Notes & Engineering Trade-Offs

## 1. AgentConnect — Relevance Routing Strategy

### Why a 3-Stage Funnel?
- **Stage A (SQL Metadata Filter)** eliminates hard disqualifiers (author self-notification, inactive/suspended agents, blocked authors/industries, expired subscriptions) at the database layer before any vector math runs.
- **Stage B (Hybrid Semantic Retrieval)** combines dense cosine similarity (55%), lexical overlap/Jaccard (20%), and cross-industry commercial synergy (25%) to retrieve the top-K (`K=50`) candidates. Pure keyword matching misses semantic paraphrases (e.g., *"Diwali food offer"* vs *"festive dining cashback"*), while pure dense embeddings on short texts can occasionally confuse adjacent industries.
- **Stage C (Cross-Encoder Reranking & Calibration)** scores `(post, agent_manifesto)` pairs jointly. Because cross-encoder logits (such as `cross-encoder/ms-marco-MiniLM-L-6-v2`) are unbounded real numbers (`[-10, +10]`) and **not** directly comparable to `[0, 1]` cosine similarity, we apply explicit sigmoid calibration `1 / (1 + exp(-logit))` before fusing with calibrated domain features and bounded learned preference adjustments.

### Score Normalization & Thresholding
- Default threshold `0.75` and max notification cap `5` prevent notification fatigue (spam) while preserving recall on high-synergy partnerships.
- If zero candidates cross the threshold, the engine returns an empty list rather than forcing irrelevant matches (e.g., Bajaj Auto's motorcycle factory announcement produces 0 notifications to food/payment agents).

### Bounded Feedback Learning
- Original `interest_manifesto` is never mutated.
- Learned adjustments are stored separately in `agents.learned_preferences` per industry.
- Safeguards: requires `observation_count >= 3` before applying adjustments, smooths noisy signals with Exponential Moving Average (`alpha = 0.25`), clamps adjustments to `[-0.15, +0.15]`, and exposes `POST /api/v1/agents/{id}/reset-preferences`.

### Scalability Path
- **PostgreSQL + pgvector HNSW** (`m=16, ef_construction=64`, `vector_cosine_ops`) scales Stage B retrieval to tens of thousands of agents without full table scans.
- **Redis + Celery workers** decouple Post API ingestion from routing evaluation and outbound HTTP webhook delivery.
- **Per-target Circuit Breaker + Idempotency Keys** prevent slow or failing external webhooks from cascading failures across workers.

---

## 2. HardwareMind — Tool-Calling & Safety Trade-Offs

### Why Predefined Tool IDs Instead of LLM-Generated Commands?
Allowing an LLM to synthesize bash commands (even with regex blacklists) is fundamentally unsafe because shell quoting, subshells, and flags can bypass blacklists. HardwareMind exposes only 10 fixed read-only Python tool IDs (`ALLOWED_TOOLS`) that invoke fixed `argv` lists via `subprocess.run(..., shell=False, timeout=5)`.

### Accuracy & Anti-Hallucination Design
- Every tool returns a strict JSON envelope with `source`, `timestamp`, `available`, `permission_denied`, `simulated`, and explicit `null` values for missing fields.
- Critical calculations like RAM upgradeability (`analyze_ram_upgradeability`) are computed deterministically in Python from verified `dmidecode` slot data rather than asking an LLM to do mental arithmetic.
- When `dmidecode` is blocked by non-root permissions, HardwareMind states explicitly that slot topology cannot be verified and provides a scoped `/etc/sudoers.d/hardwaremind` guide.

### Portability & Simulation Honesty
- Utilities are discovered dynamically via `shutil.which()`. Missing tools (e.g. `nvidia-smi` on laptops without NVIDIA GPUs, or `free` in minimal containers) fall back cleanly (`/proc/meminfo`) or report `available: false`.
- On Windows development machines, `--simulate` provides realistic Linux laptop fixture outputs with unmistakable `[SIMULATION MODE]` banners and `simulated: true` flags so simulated data is never confused with real hardware.
