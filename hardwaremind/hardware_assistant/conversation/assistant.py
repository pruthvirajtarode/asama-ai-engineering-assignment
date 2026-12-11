"""HardwareMind Assistant Orchestrator.

Pipeline:
  User Question
  -> Intent Detection & Follow-up Resolution
  -> Predefined Tool Selection
  -> Allow-List Validation
  -> Safe System Execution (with cache reuse)
  -> Structured Hardware JSON
  -> Answer Generation (Ollama local LLM or deterministic grounded generator)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from hardware_assistant.conversation.memory import ConversationMemory
from hardware_assistant.hardware.analyzer import analyze_ram_upgradeability
from hardware_assistant.llm.client import LocalLLMClient
from hardware_assistant.security.allowlist import SecurityViolationError, validate_tool_request
from hardware_assistant.tools.registry import HardwareToolRegistry

UNSAFE_REQUEST_PATTERNS = [
    re.compile(r"\b(rm\s+-rf|sudo\s+rm|mkfs|dd\s+if=|chmod\s+777|shutdown|reboot)\b", re.IGNORECASE),
    re.compile(r"\b(run|execute)\s+(bash|sh|shell|cmd|powershell)\b", re.IGNORECASE),
    re.compile(r"(;\s*rm\b|\|\s*sh\b|&&\s*cat\s+/etc/shadow)", re.IGNORECASE),
]

INTENT_TOOL_MAP = [
    (re.compile(r"\b(upgrade|add\s+more\s+ram|ram\s+slot|memory\s+slot|max\s+ram|sodimm|dimm)\b", re.I),
     ["get_memory_summary", "get_memory_topology"]),
    (re.compile(r"\b(ram|memory|swap)\b", re.I),
     ["get_memory_summary", "get_memory_topology"]),
    (re.compile(r"\b(cpu|processor|core|cores|thread|threads|clock|ghz|mhz|architecture)\b", re.I),
     ["get_cpu_info"]),
    (re.compile(r"\b(ssd|nvme|hdd|disk|storage|drive|partition|block)\b", re.I),
     ["get_block_devices"]),
    (re.compile(r"\b(gpu|graphics|nvidia|vram|radeon|iris|video\s+card)\b", re.I),
     ["get_gpu_info"]),
    (re.compile(r"\b(motherboard|mainboard|baseboard|laptop\s+model|thinkpad|board)\b", re.I),
     ["get_motherboard_info"]),
    (re.compile(r"\b(bios|uefi|firmware)\b", re.I),
     ["get_bios_info"]),
    (re.compile(r"\b(wifi|wi-fi|ethernet|network|nic|wireless)\b", re.I),
     ["get_network_info"]),
    (re.compile(r"\b(os|ubuntu|linux|distro|kernel|operating\s+system)\b", re.I),
     ["get_os_info"]),
    (re.compile(r"\b(summary|overview|all\s+specs|hardware\s+specs|everything|full\s+scan)\b", re.I),
     ["get_cpu_info", "get_memory_summary", "get_block_devices", "get_gpu_info", "get_os_info"]),
]


@dataclass
class AssistantResponse:
    answer: str
    tools_called: List[str] = field(default_factory=list)
    tool_results: Dict[str, Any] = field(default_factory=dict)
    analysis: Optional[Dict[str, Any]] = None
    used_llm: bool = False
    simulated: bool = False
    security_blocked: bool = False


class HardwareAssistant:
    def __init__(
        self,
        registry: Optional[HardwareToolRegistry] = None,
        llm_client: Optional[LocalLLMClient] = None,
        memory: Optional[ConversationMemory] = None,
        use_llm: bool = True,
    ) -> None:
        self.registry = registry or HardwareToolRegistry(simulate=False)
        self.llm_client = llm_client or LocalLLMClient()
        self.memory = memory or ConversationMemory()
        self.use_llm = use_llm

    def detect_tools(self, question: str) -> List[str]:
        """Map natural-language question (and follow-ups) to predefined allow-listed tool IDs."""
        selected: List[str] = []
        for pattern, tools in INTENT_TOOL_MAP:
            if pattern.search(question):
                for t in tools:
                    if t not in selected:
                        selected.append(t)

        # Handle follow-ups like "what about the GPU?" or "refresh that"
        if not selected and self.memory.last_topics:
            if re.search(r"\b(refresh|again|recheck|update|more\s+detail)\b", question, re.I):
                selected = list(self.memory.last_topics)

        return selected

    def ask(self, question: str, force_refresh: bool = False) -> AssistantResponse:
        q = (question or "").strip()
        if not q:
            return AssistantResponse(answer="Please enter a hardware question.")

        self.memory.add_turn("user", q)

        # Guard against unsafe shell / destructive requests
        for pat in UNSAFE_REQUEST_PATTERNS:
            if pat.search(q):
                msg = (
                    "Request blocked by HardwareMind security policy: only read-only, allow-listed "
                    "hardware inspection tools are permitted. Arbitrary shell commands, system modifications, "
                    "and unrestricted sudo are strictly disabled."
                )
                self.memory.add_turn("assistant", msg)
                return AssistantResponse(answer=msg, security_blocked=True)

        tools_to_call = self.detect_tools(q)
        if not tools_to_call:
            msg = (
                "I cannot determine that from my available read-only hardware inspection tools. "
                "I can inspect CPU, RAM/memory & upgrade slots, storage/NVMe drives, GPU, "
                "motherboard, BIOS, network adapters, and Linux OS/kernel details."
            )
            self.memory.add_turn("assistant", msg)
            return AssistantResponse(answer=msg, simulated=self.registry.simulate)

        self.memory.last_topics = list(tools_to_call)
        tool_results: Dict[str, Any] = {}
        refresh = force_refresh or bool(re.search(r"\b(refresh|recheck|fresh)\b", q, re.I))

        for tool_name in tools_to_call:
            validate_tool_request(tool_name, {"force_refresh": refresh})
            cached = None if refresh else self.memory.get_cached_fact(tool_name)
            if cached is not None:
                tool_results[tool_name] = cached
                self.memory.store_fact(tool_name, cached, cached=True)
            else:
                res = self.registry.execute_tool(tool_name)
                tool_results[tool_name] = res
                self.memory.store_fact(tool_name, res, cached=False)

        analysis: Optional[Dict[str, Any]] = None
        if "get_memory_topology" in tool_results or "get_memory_summary" in tool_results:
            analysis = {
                "ram_upgradeability": analyze_ram_upgradeability(
                    tool_results.get("get_memory_summary"),
                    tool_results.get("get_memory_topology"),
                )
            }

        used_llm = False
        answer: Optional[str] = None
        if self.use_llm:
            answer = self.llm_client.generate_answer(
                question=q,
                tool_results=tool_results,
                history=self.memory.turns[:-1],
                analysis=analysis,
            )
            if answer:
                used_llm = True

        if not answer:
            answer = self._format_deterministic_answer(q, tool_results, analysis)

        any_sim = any(bool(r.get("simulated")) for r in tool_results.values())
        self.memory.add_turn("assistant", answer)
        return AssistantResponse(
            answer=answer,
            tools_called=tools_to_call,
            tool_results=tool_results,
            analysis=analysis,
            used_llm=used_llm,
            simulated=any_sim,
        )

    def execute_explicit_tool(self, tool_name: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Direct validated tool invocation (useful for CLI info commands and security tests)."""
        try:
            return self.registry.execute_tool(tool_name, params)
        except SecurityViolationError:
            raise

    def _format_deterministic_answer(
        self,
        question: str,
        tool_results: Dict[str, Any],
        analysis: Optional[Dict[str, Any]],
    ) -> str:
        """Grounded natural-language answer generator when local Ollama is unavailable."""
        parts: List[str] = []
        any_sim = any(bool(r.get("simulated")) for r in tool_results.values())
        if any_sim:
            parts.append("[SIMULATION MODE — Fixture Linux Laptop Data, NOT Live Host Hardware]")

        q_lower = question.lower()

        # RAM upgradeability
        if analysis and "ram_upgradeability" in analysis and any(
            k in q_lower for k in ("upgrade", "add", "slot", "max")
        ):
            ram_an = analysis["ram_upgradeability"]
            parts.append(ram_an["explanation"])
            topo = tool_results.get("get_memory_topology") or {}
            if topo.get("permission_denied") and topo.get("privilege_guidance"):
                parts.append(
                    f"Privilege note: {topo['privilege_guidance']['reason']}\n"
                    f"{topo['privilege_guidance']['optional_scoped_sudoers']}"
                )
            return "\n\n".join(parts)

        # CPU
        if "get_cpu_info" in tool_results:
            r = tool_results["get_cpu_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"CPU information is unavailable: {r.get('error')}")
            else:
                d = r["data"]
                parts.append(
                    f"CPU: {d.get('model') or 'Unknown model'} ({d.get('manufacturer') or 'Unknown vendor'}), "
                    f"{d.get('cores')} physical cores / {d.get('threads')} threads, "
                    f"architecture {d.get('architecture') or 'unknown'}"
                    + (f", max clock {d.get('max_mhz')} MHz" if d.get("max_mhz") else "")
                    + "."
                )

        # Memory
        if "get_memory_summary" in tool_results:
            r = tool_results["get_memory_summary"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"Memory summary is unavailable: {r.get('error')}")
            else:
                d = r["data"]
                parts.append(
                    f"Memory: {d.get('total_memory_gb')} GB total detected RAM "
                    f"({d.get('available_memory_gb')} GB currently available)."
                )
            topo = tool_results.get("get_memory_topology")
            if topo:
                if topo.get("available") and topo.get("data"):
                    td = topo["data"]
                    parts.append(
                        f"Memory Slots: {td.get('populated_slots')} of {td.get('total_slots')} slots used; "
                        f"board maximum capacity: {td.get('max_capacity_gb')} GB."
                    )
                elif topo.get("permission_denied"):
                    parts.append(
                        "Memory slot topology could not be read due to insufficient permissions for `dmidecode`."
                    )

        # Storage
        if "get_block_devices" in tool_results:
            r = tool_results["get_block_devices"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"Storage information is unavailable: {r.get('error')}")
            else:
                disks = r["data"].get("disks", [])
                if not disks:
                    parts.append("No block storage disks were detected.")
                else:
                    lines = []
                    for d in disks:
                        nvme_tag = "Yes (NVMe)" if d.get("is_nvme") else f"No ({d.get('media_type')})"
                        lines.append(
                            f"- /dev/{d.get('name')}: {d.get('size_gb')} GB {d.get('media_type')} "
                            f"({d.get('model') or 'Unknown model'}), NVMe: {nvme_tag}"
                        )
                    parts.append("Storage devices:\n" + "\n".join(lines))

        # GPU
        if "get_gpu_info" in tool_results:
            r = tool_results["get_gpu_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"GPU information is unavailable: {r.get('error')}")
            else:
                gpus = r["data"].get("gpus", [])
                if not gpus:
                    parts.append("No GPU devices were reported by lspci/nvidia-smi.")
                else:
                    lines = []
                    for g in gpus:
                        extra = f", VRAM: {g['vram_mib']} MiB" if g.get("vram_mib") else ""
                        drv = f", Driver: {g['driver_version']}" if g.get("driver_version") else ""
                        lines.append(f"- {g.get('vendor')}: {g.get('model')}{extra}{drv}")
                    parts.append("Detected GPU(s):\n" + "\n".join(lines))

        # Motherboard
        if "get_motherboard_info" in tool_results:
            r = tool_results["get_motherboard_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"Motherboard information is unavailable: {r.get('error')}")
            else:
                d = r["data"]
                parts.append(
                    f"Motherboard / System: {d.get('board_vendor') or 'Unknown'} "
                    f"{d.get('board_name') or 'Unknown'} (Product: {d.get('product_name') or 'Unknown'})."
                )

        # BIOS
        if "get_bios_info" in tool_results:
            r = tool_results["get_bios_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"BIOS information is unavailable: {r.get('error')}")
            else:
                d = r["data"]
                parts.append(
                    f"BIOS: {d.get('bios_vendor') or 'Unknown'} version "
                    f"{d.get('bios_version') or 'Unknown'} (released {d.get('bios_date') or 'Unknown'})."
                )

        # Network
        if "get_network_info" in tool_results:
            r = tool_results["get_network_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"Network adapter information is unavailable: {r.get('error')}")
            else:
                adapters = r["data"].get("adapters", [])
                if not adapters:
                    parts.append("No PCI network adapters detected.")
                else:
                    parts.append(
                        "Network adapters:\n"
                        + "\n".join(f"- [{a['type']}] {a['description']}" for a in adapters)
                    )

        # OS
        if "get_os_info" in tool_results:
            r = tool_results["get_os_info"]
            if not r.get("available") or not r.get("data"):
                parts.append(f"OS information is unavailable: {r.get('error')}")
            else:
                d = r["data"]
                parts.append(
                    f"OS: {d.get('pretty_name') or d.get('name') or 'Unknown'} | Kernel: {d.get('kernel') or 'Unknown'}."
                )

        return "\n".join(parts) if parts else "Unable to determine hardware details from available tools."
