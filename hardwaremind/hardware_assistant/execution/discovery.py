"""Dynamic discovery of read-only Linux hardware utilities from trusted system locations."""

from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path
from typing import Dict, Optional

TRUSTED_UNIX_DIRS = ("/usr/bin", "/bin", "/usr/sbin", "/sbin", "/usr/local/bin")

KNOWN_BINARIES = (
    "lscpu",
    "lsblk",
    "free",
    "lspci",
    "dmidecode",
    "nvidia-smi",
    "ip",
    "uname",
)

KNOWN_SYS_PATHS = {
    "proc_meminfo": "/proc/meminfo",
    "proc_cpuinfo": "/proc/cpuinfo",
    "dmi_dir": "/sys/class/dmi/id",
    "os_release": "/etc/os-release",
}


def discover_executable(binary_name: str) -> Optional[str]:
    """Discover binary via shutil.which and verify it resides in a trusted path on Linux."""
    if "/" in binary_name or "\\" in binary_name or binary_name not in KNOWN_BINARIES:
        return None
    found = shutil.which(binary_name)
    if not found:
        return None
    if platform.system().lower() == "linux":
        resolved = str(Path(found).resolve())
        if not any(resolved.startswith(prefix + "/") for prefix in TRUSTED_UNIX_DIRS):
            # Allow symlinked /usr/bin etc. if original path is in trusted dirs
            if not any(found.startswith(prefix + "/") for prefix in TRUSTED_UNIX_DIRS):
                return None
    return found


def discover_system_capabilities() -> Dict[str, Dict[str, object]]:
    """Inspect which utilities and sysfs/procfs interfaces are available on this host."""
    binaries: Dict[str, Optional[str]] = {
        name: discover_executable(name) for name in KNOWN_BINARIES
    }
    sys_files: Dict[str, bool] = {
        key: os.path.exists(path) for key, path in KNOWN_SYS_PATHS.items()
    }
    return {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "binaries": binaries,
        "sys_paths": sys_files,
    }
