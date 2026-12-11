"""Safe read-only subprocess execution engine (shell=False, fixed argv, strict timeout)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import List, Optional

from hardware_assistant.security.privileges import is_permission_error


@dataclass
class CommandResult:
    command: List[str]
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    not_found: bool = False
    permission_denied: bool = False
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return (
            self.returncode == 0
            and not self.timed_out
            and not self.not_found
            and not self.permission_denied
        )


def run_safe_command(command_list: List[str], timeout: int = 5) -> CommandResult:
    """Execute a validated argv list with shell=False and a strict timeout."""
    if not isinstance(command_list, list) or not command_list:
        raise ValueError("command_list must be a non-empty list of strings.")
    if not all(isinstance(arg, str) for arg in command_list):
        raise ValueError("All command arguments must be strings.")

    try:
        proc = subprocess.run(
            command_list,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        perm_denied = is_permission_error(proc.stderr, proc.returncode)
        err = None
        if perm_denied:
            err = "Permission denied while reading privileged hardware interface."
        elif proc.returncode != 0:
            err = (proc.stderr or f"Command exited with code {proc.returncode}").strip()

        return CommandResult(
            command=command_list,
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
            permission_denied=perm_denied,
            error=err,
        )
    except subprocess.TimeoutExpired:
        return CommandResult(
            command=command_list,
            returncode=-1,
            stdout="",
            stderr="",
            timed_out=True,
            error=f"Command timed out after {timeout}s.",
        )
    except FileNotFoundError:
        return CommandResult(
            command=command_list,
            returncode=-1,
            stdout="",
            stderr="",
            not_found=True,
            error=f"Utility '{command_list[0]}' is not installed on this system.",
        )
    except PermissionError as exc:
        return CommandResult(
            command=command_list,
            returncode=-1,
            stdout="",
            stderr=str(exc),
            permission_denied=True,
            error="Permission denied executing inspection utility.",
        )


def read_safe_sysfile(path: str) -> Optional[str]:
    """Read a whitelisted read-only /proc or /sys file safely."""
    allowed_prefixes = ("/proc/meminfo", "/proc/cpuinfo", "/sys/class/dmi/id/", "/etc/os-release")
    if not any(path == p or path.startswith(p) for p in allowed_prefixes):
        raise ValueError(f"Path '{path}' is not an allowed read-only hardware sysfile.")
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except (OSError, PermissionError):
        return None
