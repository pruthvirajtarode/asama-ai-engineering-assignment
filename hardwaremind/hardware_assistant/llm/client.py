"""Local-first LLM client (Ollama) with strict anti-hallucination prompt and deterministic fallback."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx

SYSTEM_PROMPT = (
    "Answer exclusively from the verified hardware information provided by the system tools.\n"
    "Never invent specifications.\n"
    "If information is missing, explicitly state that it cannot be determined from the available system data.\n"
    "Distinguish confirmed information from estimates.\n"
    "Never execute arbitrary commands.\n"
    "If data is marked simulated=true, explicitly mention that it comes from simulation mode."
)


class LocalLLMClient:
    """Privacy-preserving local Ollama client. Cloud LLMs are disabled by default."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        allow_cloud: bool = False,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        self.allow_cloud = allow_cloud or (
            os.getenv("HARDWAREMIND_ALLOW_CLOUD_LLM", "false").lower() == "true"
        )
        self.timeout = timeout

    def check_status(self) -> Dict[str, Any]:
        """Check whether local Ollama server is reachable and has models."""
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", [])]
                    return {
                        "provider": "ollama",
                        "available": True,
                        "base_url": self.base_url,
                        "configured_model": self.model,
                        "installed_models": models,
                        "privacy": "100% Local (no hardware data leaves this machine)",
                        "cloud_llm_enabled": self.allow_cloud,
                    }
        except Exception:
            pass

        return {
            "provider": "deterministic_fallback",
            "available": False,
            "base_url": self.base_url,
            "configured_model": self.model,
            "installed_models": [],
            "privacy": "100% Local (deterministic mode; zero network calls)",
            "cloud_llm_enabled": self.allow_cloud,
        }

    def generate_answer(
        self,
        question: str,
        tool_results: Dict[str, Any],
        history: List[Dict[str, str]],
        analysis: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Generate natural-language answer via local Ollama; returns None if unavailable."""
        context_payload = {
            "verified_tool_results": tool_results,
            "derived_analysis": analysis,
        }
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in history[-6:]:
            messages.append({"role": turn["role"], "content": turn["content"]})

        messages.append(
            {
                "role": "user",
                "content": (
                    f"User question: {question}\n\n"
                    f"Verified hardware tool JSON:\n{json.dumps(context_payload, indent=2)}\n\n"
                    "Provide a concise, accurate answer grounded strictly in the JSON above."
                ),
            }
        )

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={"model": self.model, "messages": messages, "stream": False},
                )
                if resp.status_code == 200:
                    content = resp.json().get("message", {}).get("content", "").strip()
                    if content:
                        return content
        except Exception:
            return None
        return None
