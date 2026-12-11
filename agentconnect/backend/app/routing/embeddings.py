"""Embedding service supporting SentenceTransformers, OpenAI, and deterministic local fallback."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Dict, List, Optional

import numpy as np

from app.core.config import get_settings
from app.core.logging import logger

# Semantic concept clusters used by the deterministic local embedding projection
# so business-domain synonyms map into shared semantic subspaces even without downloading weights.
CONCEPT_CLUSTERS: Dict[str, List[str]] = {
    "payments_upi": [
        "upi", "payment", "payments", "cashback", "wallet", "fintech", "checkout",
        "merchant", "pay", "transaction", "transactions", "digital", "phonepe",
        "discount", "discounts", "offer", "offers", "festive", "diwali", "promo",
        "promotion", "promotions", "reward", "rewards", "instant", "savings",
    ],
    "banking_cards": [
        "bank", "banking", "credit", "debit", "card", "cards", "emi", "loan",
        "hdfc", "cashback", "offer", "offers", "dining", "delivery", "deliveries",
        "festive", "diwali", "partnership", "partnerships", "co-branded", "retail",
        "merchant", "discount", "discounts", "shopping", "checkout",
    ],
    "food_delivery": [
        "food", "delivery", "deliveries", "restaurant", "restaurants", "dining",
        "swiggy", "meal", "meals", "grocery", "groceries", "order", "orders",
        "festive", "diwali", "discount", "discounts", "offer", "offers", "coupon",
        "cashback", "payment", "upi", "card",
    ],
    "ecommerce_retail": [
        "ecommerce", "e-commerce", "shopping", "marketplace", "sale", "sales",
        "flipkart", "amazon", "retail", "store", "consumer", "electronics",
        "festive", "diwali", "discount", "discounts", "offer", "offers", "deal",
        "deals", "checkout", "cashback", "card", "emi", "upi", "delivery",
    ],
    "cloud_enterprise": [
        "cloud", "aws", "infrastructure", "saas", "enterprise", "compute", "gpu",
        "ai", "api", "server", "hosting", "kubernetes", "storage", "devops",
        "security", "analytics", "data", "platform",
    ],
    "automotive_mobility": [
        "auto", "automotive", "motorcycle", "motorcycles", "bike", "bikes",
        "scooter", "vehicle", "vehicles", "car", "cars", "bajaj", "engine",
        "dealership", "ev", "electric", "chassis", "manufacturing", "two-wheeler",
        "export", "factory", "plant", "mileage", "spare",
    ],
    "logistics_supply": [
        "logistics", "freight", "shipping", "warehouse", "supply", "chain",
        "fleet", "fulfillment", "courier", "dispatch", "last-mile", "cargo",
    ],
}

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-']+")


def tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(text.lower())


class EmbeddingService:
    """Produces fixed-dimension L2-normalized dense vectors for agents and posts."""

    def __init__(self, provider: Optional[str] = None, dim: Optional[int] = None) -> None:
        settings = get_settings()
        self.provider = (provider or settings.EMBEDDING_PROVIDER).lower()
        self.model_name = settings.EMBEDDING_MODEL
        self.dim = dim or settings.EMBEDDING_DIM
        self._st_model = None

    def _load_sentence_transformer(self):
        if self._st_model is None:
            from sentence_transformers import SentenceTransformer

            self._st_model = SentenceTransformer(self.model_name)
        return self._st_model

    def embed_text(self, text: str) -> List[float]:
        cleaned = (text or "").strip()
        if not cleaned:
            return [0.0] * self.dim

        if self.provider == "sentence_transformers":
            try:
                model = self._load_sentence_transformer()
                vec = model.encode(cleaned, normalize_embeddings=True)
                return [float(x) for x in vec.tolist()]
            except Exception as exc:  # pragma: no cover
                logger.warning(f"SentenceTransformer unavailable ({exc}); falling back to deterministic embeddings.")

        if self.provider == "openai":
            try:
                return self._embed_openai(cleaned)
            except Exception as exc:  # pragma: no cover
                logger.warning(f"OpenAI embeddings unavailable ({exc}); falling back to deterministic embeddings.")

        return self._embed_deterministic(cleaned)

    def _embed_openai(self, text: str) -> List[float]:  # pragma: no cover
        import httpx

        settings = get_settings()
        if not settings.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        resp = httpx.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": "text-embedding-3-small", "input": text, "dimensions": self.dim},
            timeout=10.0,
        )
        resp.raise_for_status()
        vec = np.array(resp.json()["data"][0]["embedding"], dtype=np.float32)
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return [float(x) for x in vec.tolist()]

    def _embed_deterministic(self, text: str) -> List[float]:
        """Deterministic 384-dim semantic + hashed-ngram dense embedding."""
        vec = np.zeros(self.dim, dtype=np.float32)
        tokens = tokenize(text)
        if not tokens:
            return vec.tolist()

        # First 64 dimensions encode domain-cluster activations (8 dims per concept cluster)
        cluster_names = list(CONCEPT_CLUSTERS.keys())
        token_set = set(tokens)
        for idx, cname in enumerate(cluster_names):
            keywords = CONCEPT_CLUSTERS[cname]
            overlap = sum(1 for tok in tokens if tok in keywords)
            unique_overlap = len(token_set.intersection(keywords))
            if overlap > 0:
                weight = min(1.0, (overlap * 0.45 + unique_overlap * 0.75) / 3.5)
                base = (idx * 8) % 64
                for offset in range(8):
                    vec[base + offset] += weight * (1.0 if offset % 2 == 0 else 0.85)

        # Remaining dimensions (64..dim) encode signed feature-hashed unigrams & bigrams
        hash_space = self.dim - 64
        features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % hash_space
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[64 + bucket] += sign * 0.35

        norm = float(np.linalg.norm(vec))
        if norm > 1e-12:
            vec = vec / norm
        return [float(x) for x in vec.tolist()]

    @staticmethod
    def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        a = np.asarray(vec_a, dtype=np.float32)
        b = np.asarray(vec_b, dtype=np.float32)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom <= 1e-12:
            return 0.0
        raw = float(np.dot(a, b) / denom)
        # Clamp numerical drift to [-1, 1] and map to [0, 1] for downstream fusion
        return max(0.0, min(1.0, (raw + 1.0) / 2.0 if raw < 0 else raw))


_default_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    global _default_embedding_service
    if _default_embedding_service is None:
        _default_embedding_service = EmbeddingService()
    return _default_embedding_service
