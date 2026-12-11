"""Measured routing & concurrency benchmark for AgentConnect (never fabricated)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import statistics
import tempfile
import time

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.models import Agent, Post
from app.routing.embeddings import EmbeddingService
from app.routing.engine import evaluate_post_routing
from app.routing.reranker import RerankerService
from app.security.auth import generate_api_key, generate_webhook_secret


def run_benchmark(agent_count: int = 200, iterations: int = 20) -> dict:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "bench.db"
        engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
            future=True,
        )
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
        Base.metadata.create_all(bind=engine)

        emb = EmbeddingService(provider="deterministic")
        reranker = RerankerService(provider="calibrated")
        db = SessionLocal()

        industries = [
            ("Food Delivery", "Food delivery discounts, dining deals, restaurant cashback offers."),
            ("Payments and Fintech", "UPI cashback, digital wallet offers, festive payment promotions."),
            ("Banking", "Credit card dining offers, debit card discounts, EMI checkout deals."),
            ("E-commerce", "Online shopping sales, festive marketplace discounts, electronics deals."),
            ("Automotive", "Two-wheeler motorcycles, EV scooters, dealership manufacturing updates."),
            ("Logistics", "Freight dispatch, warehouse fulfillment, last-mile fleet optimization."),
        ]

        agents = []
        for i in range(agent_count):
            ind, manifesto = industries[i % len(industries)]
            _, prefix, key_hash = generate_api_key()
            ag = Agent(
                company_name=f"EnterpriseAgent-{i}",
                industry_category=ind,
                webhook_url=f"https://simulated.agentconnect.local/webhooks/agent-{i}",
                interest_manifesto=f"{manifesto} Focus area #{i}.",
                interest_embedding=emb.embed_text(f"EnterpriseAgent-{i} ({ind}): {manifesto}"),
                status="active",
                api_key_hash=key_hash,
                api_key_prefix=prefix,
                webhook_secret=generate_webhook_secret(),
                is_simulated=True,
            )
            db.add(ag)
            agents.append(ag)
        db.commit()

        post = Post(
            author_agent_id=agents[0].id,
            title="Diwali 5% Off All Food Deliveries",
            content="Festive Diwali discounts on all food deliveries with UPI cashback and card offers.",
            industry_category="Food Delivery",
            post_embedding=emb.embed_text(
                "Diwali 5% Off All Food Deliveries. Festive Diwali discounts on all food deliveries."
            ),
        )
        db.add(post)
        db.commit()
        post_id = post.id

        latencies = []
        for _ in range(iterations):
            summary = evaluate_post_routing(
                db=db,
                post=post,
                embedding_service=emb,
                reranker_service=reranker,
                persist_logs=False,
            )
            latencies.append(summary.latency_ms)

        # Concurrent read/evaluation test across 8 worker threads
        def _eval_worker(_idx: int) -> float:
            local_db = SessionLocal()
            try:
                p = local_db.query(Post).filter(Post.id == post_id).first()
                s = evaluate_post_routing(
                    db=local_db,
                    post=p,
                    embedding_service=emb,
                    reranker_service=reranker,
                    persist_logs=False,
                )
                return s.latency_ms
            finally:
                local_db.close()

        t_conc = time.perf_counter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            conc_latencies = list(pool.map(_eval_worker, range(16)))
        conc_wall_ms = round((time.perf_counter() - t_conc) * 1000.0, 2)

        db.close()
        engine.dispose()
        return {
            "agent_count": agent_count,
            "iterations": iterations,
            "mean_ms": round(statistics.mean(latencies), 2),
            "p50_ms": round(statistics.median(latencies), 2),
            "p95_ms": round(sorted(latencies)[int(0.95 * len(latencies)) - 1], 2),
            "max_ms": round(max(latencies), 2),
            "concurrent_16_wall_ms": conc_wall_ms,
            "concurrent_mean_ms": round(statistics.mean(conc_latencies), 2),
        }


if __name__ == "__main__":
    for count in (50, 200):
        res = run_benchmark(agent_count=count, iterations=20)
        print(f"Benchmark ({count} agents): {res}")
