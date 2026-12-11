"""Privilege detection and least-privilege guidance (never silently escalates)."""

from __future__ import annotations

import os
from typing import Dict

PERMISSION_MARKERS = (
    "permission denied",
    "/dev/mem: permission denied",
    "operation not permitted",
    "you must be root",
    "no smbios nor dmi entry point found",
)


def is_running_as_root() -> bool:
    if hasattr(os, "geteuid"):
        return os.geteuid() == 0  # type: ignore[attr-defined]
    return False


def is_permission_error(stderr: str, returncode: int) -> bool:
    if returncode == 0:
        return False
    lower = (stderr or "").lower()
    return any(marker in lower for marker in PERMISSION_MARKERS)


def build_dmidecode_privilege_guidance() -> Dict[str, str]:
    """Provide safe, scoped sudoers guidance for read-only dmidecode inspection."""
    return {
        "reason": (
            "Detailed SMBIOS/DMI memory slot topology and motherboard maximum RAM capacity "
            "require read access to /sys/firmware/dmi/tables or /dev/mem via dmidecode."
        ),
        "policy": "HardwareMind runs non-root by default and never silently escalates privileges.",
        "optional_scoped_sudoers": (
            "Create /etc/sudoers.d/hardwaremind (via `sudo visudo -f /etc/sudoers.d/hardwaremind`) with:\n"
            "  <your-username> ALL=(root) NOPASSWD: /usr/sbin/dmidecode -t memory, "
            "/usr/sbin/dmidecode -t baseboard, /usr/sbin/dmidecode -t bios"
        ),
    }
