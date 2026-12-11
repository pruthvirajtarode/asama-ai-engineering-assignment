# Testing & Measured Benchmarks

All automated tests and benchmarks below were executed directly against the implemented codebase.

---

## 1. Test Commands & Actual Results

### AgentConnect Backend (`pytest`)
```bash
cd agentconnect/backend
pytest -v tests/test_agentconnect.py
```
**Result:** `10 passed in 10.89s`

Covered scenarios:
- `test_agent_registration_and_invalid_inputs` — UUID, API key, webhook secret, embedding generation, URL & manifesto validation
- `test_agent_authentication_and_authorization` — valid/invalid API keys (401), cross-agent edit protection (403)
- `test_content_safety_blocks_prompt_injection` — prompt-injection post rejected (400)
- `test_three_stage_routing_swiggy_diwali_example` — Swiggy Diwali offer selects PhonePe & HDFC Bank, rejects Bajaj Auto, filters author & inactive agents in Stage A
- `test_empty_notification_list_when_no_agent_qualifies` — returns empty list without forcing matches
- `test_max_five_notifications_cap_enforced` — caps notifications at 5 even with 8 qualifying agents
- `test_sql_filter_blocked_industry_and_expired_subscription` — verifies Stage A SQL/subscription blocking
- `test_hmac_webhook_signing_and_verification` — valid signature, tampered payload rejection, replay window check
- `test_failed_webhook_retry_idempotency_and_circuit_breaker` — idempotency key deduplication, failure tracking, manual retry increment
- `test_comments_feedback_learning_and_analytics` — comment creation, bounded learned preference update after min observations, preference reset preserving original manifesto, real analytics aggregation

### HardwareMind (`pytest` — 100% Mocked, Hardware-Independent)
```bash
cd hardwaremind
pytest -v tests/test_hardwaremind.py
```
**Result:** `17 passed in 0.95s`

Covered scenarios:
- CPU (`lscpu`), Memory (`free -b`, `/proc/meminfo`, `dmidecode -t memory`), RAM upgradeability (`16 GB in 1 of 2 slots, board max 64 GB -> add up to 32 GB`), Disk (`lsblk` NVMe + malformed JSON), GPU (`lspci` + `nvidia-smi`)
- 7 parametrized invalid tool / shell injection attempts blocked by `SecurityViolationError`
- Invalid parameter blocking & unsafe chat prompt blocking
- Missing command (`FileNotFoundError` / `shutil.which -> None`)
- Subprocess timeout (`subprocess.TimeoutExpired`)
- `dmidecode` permission denied with scoped `/etc/sudoers.d/hardwaremind` guidance
- Multi-turn follow-up conversation ("How much RAM?" → "And what about the GPU?" → "Can I add more RAM?") with cache reuse
- Missing hardware info returns explicit "cannot determine" without hallucinating

### AgentConnect Frontend (`tsc` + `vite build`)
```bash
cd agentconnect/frontend
npm run build
```
**Result:** `✓ built in 24.68s` (0 TypeScript errors, 2182 modules transformed)

---

## 2. Measured AgentConnect Routing Benchmarks

Command:
```bash
cd agentconnect/backend
python tests/benchmark_routing.py
```

Environment: Windows 11, Python 3.12.3, SQLite file DB, `EMBEDDING_PROVIDER=deterministic` (384-dim), `RERANKER_PROVIDER=calibrated`, 20 sequential iterations + 16 concurrent evaluations across 8 threads.

| Registered Agents | Sequential Mean | Sequential p50 | Sequential p95 | Sequential Max | 16 Concurrent Wall Time | Concurrent Mean / Eval |
|------------------:|----------------:|---------------:|---------------:|---------------:|------------------------:|-----------------------:|
| 50 | 33.42 ms | 33.14 ms | 43.46 ms | 67.15 ms | 787.21 ms | 313.61 ms |
| 200 | 64.32 ms | 63.64 ms | 90.98 ms | 97.25 ms | 1514.44 ms | 657.86 ms |

*Note:* When running with neural `sentence-transformers/all-MiniLM-L6-v2` + `cross-encoder/ms-marco-MiniLM-L-6-v2` on CPU, Stage B embedding and Stage C cross-encoder inference will add neural forward-pass latency (typically ~30–150 ms depending on CPU/GPU and candidate batch size), while PostgreSQL `pgvector` HNSW indexing keeps Stage B candidate retrieval sub-linear as agent count scales into the thousands.
