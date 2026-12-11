"""Strict read-only tool allow-list and injection defense for HardwareMind."""

from __future__ import annotations

import re
from typing import Any, Dict, FrozenSet, Optional

ALLOWED_TOOLS: FrozenSet[str] = frozenset(
    {
        "get_cpu_info",
        "get_memory_summary",
        "get_memory_topology",
        "get_block_devices",
        "get_gpu_info",
        "get_motherboard_info",
        "get_bios_info",
        "get_network_info",
        "get_system_summary",
        "get_os_info",
    }
)

# Allowed optional parameters per tool (all tools are read-only with minimal/no args)
ALLOWED_TOOL_PARAMS: Dict[str, FrozenSet[str]] = {
    tool: frozenset({"force_refresh"}) for tool in ALLOWED_TOOLS
}

SHELL_INJECTION_RE = re.compile(r"[;&|`$><\n\r\\]")


class SecurityViolationError(Exception):
    """Raised when an unsafe tool identifier, parameter, or command is requested."""


def validate_tool_request(tool_name: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Validate that a tool request is strictly on the allow-list with safe parameters."""
    if not isinstance(tool_name, str) or not tool_name.strip():
        raise SecurityViolationError("Tool name must be a non-empty string.")

    cleaned_name = tool_name.strip()
    if SHELL_INJECTION_RE.search(cleaned_name):
        raise SecurityViolationError(
            f"Blocked unsafe tool identifier containing shell metacharacters: '{cleaned_name}'."
        )

    if cleaned_name not in ALLOWED_TOOLS:
        raise SecurityViolationError(
            f"Tool '{cleaned_name}' is not on the read-only allow-list. "
            f"Allowed tools: {', '.join(sorted(ALLOWED_TOOLS))}."
        )

    validated: Dict[str, Any] = {}
    if params is None:
        return validated

    if not isinstance(params, dict):
        raise SecurityViolationError("Tool parameters must be a JSON object/dictionary.")

    allowed_keys = ALLOWED_TOOL_PARAMS[cleaned_name]
    for key, value in params.items():
        if not isinstance(key, str) or SHELL_INJECTION_RE.search(key):
            raise SecurityViolationError(f"Blocked unsafe parameter key: '{key}'.")
        if key not in allowed_keys:
            raise SecurityViolationError(
                f"Parameter '{key}' is not permitted for tool '{cleaned_name}'."
            )
        if key == "force_refresh":
            if not isinstance(value, bool):
                raise SecurityViolationError("Parameter 'force_refresh' must be a boolean.")
            validated[key] = value
        elif isinstance(value, str) and SHELL_INJECTION_RE.search(value):
            raise SecurityViolationError(f"Blocked unsafe parameter value for '{key}'.")

    return validated
