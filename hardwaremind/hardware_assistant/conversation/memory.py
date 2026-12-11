"""Multi-turn conversation memory and verified hardware fact cache."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class CachedFact:
    tool_name: str
    result: Dict[str, Any]
    cached_at: float
    timestamp_iso: str


@dataclass
class ToolAuditEntry:
    tool_name: str
    cached: bool
    available: bool
    simulated: bool
    permission_denied: bool
    timestamp: str
    source: str


class ConversationMemory:
    """Maintains multi-turn dialogue history, cached tool facts, and execution audit log."""

    def __init__(self, cache_ttl_seconds: int = 120) -> None:
        self.cache_ttl_seconds = cache_ttl_seconds
        self.turns: List[Dict[str, str]] = []
        self.fact_cache: Dict[str, CachedFact] = {}
        self.tool_history: List[ToolAuditEntry] = []
        self.last_topics: List[str] = []

    def add_turn(self, role: str, content: str) -> None:
        self.turns.append({"role": role, "content": content})

    def get_cached_fact(self, tool_name: str) -> Optional[Dict[str, Any]]:
        entry = self.fact_cache.get(tool_name)
        if not entry:
            return None
        if (time.monotonic() - entry.cached_at) > self.cache_ttl_seconds:
            return None
        return entry.result

    def store_fact(self, tool_name: str, result: Dict[str, Any], cached: bool = False) -> None:
        now_iso = result.get("timestamp") or datetime.now(timezone.utc).isoformat()
        if not cached:
            self.fact_cache[tool_name] = CachedFact(
                tool_name=tool_name,
                result=result,
                cached_at=time.monotonic(),
                timestamp_iso=now_iso,
            )
        self.tool_history.append(
            ToolAuditEntry(
                tool_name=tool_name,
                cached=cached,
                available=bool(result.get("available")),
                simulated=bool(result.get("simulated")),
                permission_denied=bool(result.get("permission_denied")),
                timestamp=now_iso,
                source=str(result.get("source") or "unknown"),
            )
        )

    def clear_cache(self) -> None:
        self.fact_cache.clear()
