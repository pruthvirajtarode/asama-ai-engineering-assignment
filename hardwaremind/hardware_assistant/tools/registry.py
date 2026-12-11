"""Registry of the 10 predefined, allow-listed read-only Linux hardware inspection tools."""

from __future__ import annotations

import platform
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from hardware_assistant.execution.discovery import discover_executable, discover_system_capabilities
from hardware_assistant.execution.runner import read_safe_sysfile, run_safe_command
from hardware_assistant.execution.simulator import SIMULATED_COMMAND_OUTPUTS
from hardware_assistant.parsers.parsers import (
    parse_dmidecode_memory,
    parse_free_bytes,
    parse_lsblk_json,
    parse_lscpu,
    parse_lspci_gpus,
    parse_lspci_network,
    parse_nvidia_smi,
    parse_os_release,
    parse_proc_meminfo,
)
from hardware_assistant.security.allowlist import validate_tool_request
from hardware_assistant.security.privileges import (
    build_dmidecode_privilege_guidance,
    is_running_as_root,
)


def _envelope(
    tool: str,
    source: str,
    data: Optional[Dict[str, Any]],
    available: bool = True,
    simulated: bool = False,
    permission_denied: bool = False,
    error: Optional[str] = None,
    privilege_guidance: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return {
        "tool": tool,
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "available": available,
        "simulated": simulated,
        "permission_denied": permission_denied,
        "error": error,
        "privilege_guidance": privilege_guidance,
        "data": data,
    }


class HardwareToolRegistry:
    """Executes only predefined read-only tools with strict allow-list enforcement."""

    def __init__(self, simulate: bool = False, timeout: int = 5) -> None:
        self.simulate = simulate
        self.timeout = timeout
        self._handlers: Dict[str, Callable[[], Dict[str, Any]]] = {
            "get_cpu_info": self._get_cpu_info,
            "get_memory_summary": self._get_memory_summary,
            "get_memory_topology": self._get_memory_topology,
            "get_block_devices": self._get_block_devices,
            "get_gpu_info": self._get_gpu_info,
            "get_motherboard_info": self._get_motherboard_info,
            "get_bios_info": self._get_bios_info,
            "get_network_info": self._get_network_info,
            "get_os_info": self._get_os_info,
            "get_system_summary": self._get_system_summary,
        }

    def execute_tool(self, tool_name: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        validate_tool_request(tool_name, params)
        handler = self._handlers[tool_name]
        return handler()

    def get_capabilities(self) -> Dict[str, Any]:
        caps = discover_system_capabilities()
        caps["simulate_mode"] = self.simulate
        caps["running_as_root"] = is_running_as_root()
        return caps

    # ------------------------------------------------------------------
    # Individual Read-Only Inspection Tools
    # ------------------------------------------------------------------
    def _get_cpu_info(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_cpu_info",
                "lscpu (simulated fixture)",
                parse_lscpu(SIMULATED_COMMAND_OUTPUTS["lscpu"]),
                simulated=True,
            )

        exe = discover_executable("lscpu")
        if not exe:
            return _envelope(
                "get_cpu_info",
                "lscpu",
                None,
                available=False,
                error="lscpu utility not found on this system.",
            )
        res = run_safe_command([exe], timeout=self.timeout)
        if not res.ok:
            return _envelope(
                "get_cpu_info",
                "lscpu",
                None,
                available=False,
                permission_denied=res.permission_denied,
                error=res.error,
            )
        return _envelope("get_cpu_info", "lscpu", parse_lscpu(res.stdout))

    def _get_memory_summary(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_memory_summary",
                "free -b (simulated fixture)",
                parse_free_bytes(SIMULATED_COMMAND_OUTPUTS["free"]),
                simulated=True,
            )

        exe = discover_executable("free")
        if exe:
            res = run_safe_command([exe, "-b"], timeout=self.timeout)
            if res.ok:
                return _envelope("get_memory_summary", "free -b", parse_free_bytes(res.stdout))

        meminfo = read_safe_sysfile("/proc/meminfo")
        if meminfo:
            return _envelope("get_memory_summary", "/proc/meminfo", parse_proc_meminfo(meminfo))

        return _envelope(
            "get_memory_summary",
            "free / /proc/meminfo",
            None,
            available=False,
            error="Neither `free` nor `/proc/meminfo` is available on this system.",
        )

    def _get_memory_topology(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_memory_topology",
                "dmidecode -t memory (simulated fixture)",
                parse_dmidecode_memory(SIMULATED_COMMAND_OUTPUTS["dmidecode_memory"]),
                simulated=True,
            )

        exe = discover_executable("dmidecode")
        if not exe:
            return _envelope(
                "get_memory_topology",
                "dmidecode -t memory",
                None,
                available=False,
                error="dmidecode is not installed on this system.",
            )

        # Always attempt non-root execution first; never silently escalate privileges
        res = run_safe_command([exe, "-t", "memory"], timeout=self.timeout)
        if res.permission_denied:
            return _envelope(
                "get_memory_topology",
                "dmidecode -t memory",
                None,
                available=False,
                permission_denied=True,
                error=(
                    "Permission denied running `dmidecode -t memory` without root privileges. "
                    "Memory slot count and board max capacity cannot be verified."
                ),
                privilege_guidance=build_dmidecode_privilege_guidance(),
            )
        if not res.ok:
            return _envelope(
                "get_memory_topology",
                "dmidecode -t memory",
                None,
                available=False,
                error=res.error,
            )
        return _envelope(
            "get_memory_topology",
            "dmidecode -t memory",
            parse_dmidecode_memory(res.stdout),
        )

    def _get_block_devices(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_block_devices",
                "lsblk -J -b (simulated fixture)",
                parse_lsblk_json(SIMULATED_COMMAND_OUTPUTS["lsblk"]),
                simulated=True,
            )

        exe = discover_executable("lsblk")
        if not exe:
            return _envelope(
                "get_block_devices",
                "lsblk",
                None,
                available=False,
                error="lsblk utility not found on this system.",
            )
        res = run_safe_command(
            [exe, "-J", "-b", "-o", "NAME,SIZE,TYPE,TRAN,ROTA,MODEL,MOUNTPOINT"],
            timeout=self.timeout,
        )
        if not res.ok:
            return _envelope(
                "get_block_devices",
                "lsblk",
                None,
                available=False,
                permission_denied=res.permission_denied,
                error=res.error,
            )
        return _envelope("get_block_devices", "lsblk -J -b", parse_lsblk_json(res.stdout))

    def _get_gpu_info(self) -> Dict[str, Any]:
        if self.simulate:
            gpus = parse_lspci_gpus(SIMULATED_COMMAND_OUTPUTS["lspci_gpu"])
            nv = parse_nvidia_smi(SIMULATED_COMMAND_OUTPUTS["nvidia_smi"])
            if nv:
                for g in gpus:
                    if g["vendor"] == "NVIDIA":
                        g["vram_mib"] = nv[0]["vram_mib"]
                        g["driver_version"] = nv[0]["driver_version"]
            return _envelope(
                "get_gpu_info",
                "lspci + nvidia-smi (simulated fixture)",
                {"gpus": gpus, "gpu_count": len(gpus)},
                simulated=True,
            )

        lspci_exe = discover_executable("lspci")
        nvidia_exe = discover_executable("nvidia-smi")
        gpus = []
        sources = []

        if lspci_exe:
            res = run_safe_command([lspci_exe, "-nn"], timeout=self.timeout)
            if res.ok:
                gpus = parse_lspci_gpus(res.stdout)
                sources.append("lspci")

        if nvidia_exe:
            nv_res = run_safe_command(
                [nvidia_exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                timeout=self.timeout,
            )
            if nv_res.ok:
                nv_gpus = parse_nvidia_smi(nv_res.stdout)
                sources.append("nvidia-smi")
                if not gpus:
                    gpus = nv_gpus
                elif nv_gpus:
                    for g in gpus:
                        if g.get("vendor") == "NVIDIA":
                            g["vram_mib"] = nv_gpus[0]["vram_mib"]
                            g["driver_version"] = nv_gpus[0]["driver_version"]

        if not sources:
            return _envelope(
                "get_gpu_info",
                "lspci / nvidia-smi",
                None,
                available=False,
                error="Neither `lspci` nor `nvidia-smi` is available on this system.",
            )

        return _envelope(
            "get_gpu_info",
            " + ".join(sources),
            {"gpus": gpus, "gpu_count": len(gpus)},
        )

    def _get_motherboard_info(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_motherboard_info",
                "/sys/class/dmi/id (simulated fixture)",
                dict(SIMULATED_COMMAND_OUTPUTS["dmi_motherboard"]),
                simulated=True,
            )

        # Non-root first: read /sys/class/dmi/id/*
        data = {
            "board_vendor": read_safe_sysfile("/sys/class/dmi/id/board_vendor"),
            "board_name": read_safe_sysfile("/sys/class/dmi/id/board_name"),
            "board_version": read_safe_sysfile("/sys/class/dmi/id/board_version"),
            "product_name": read_safe_sysfile("/sys/class/dmi/id/product_name"),
        }
        if any(v is not None for v in data.values()):
            return _envelope("get_motherboard_info", "/sys/class/dmi/id", data)

        return _envelope(
            "get_motherboard_info",
            "/sys/class/dmi/id",
            None,
            available=False,
            error="Motherboard DMI information is unavailable via /sys/class/dmi/id.",
        )

    def _get_bios_info(self) -> Dict[str, Any]:
        if self.simulate:
            return _envelope(
                "get_bios_info",
                "/sys/class/dmi/id (simulated fixture)",
                dict(SIMULATED_COMMAND_OUTPUTS["dmi_bios"]),
                simulated=True,
            )

        data = {
            "bios_vendor": read_safe_sysfile("/sys/class/dmi/id/bios_vendor"),
            "bios_version": read_safe_sysfile("/sys/class/dmi/id/bios_version"),
            "bios_date": read_safe_sysfile("/sys/class/dmi/id/bios_date"),
        }
        if any(v is not None for v in data.values()):
            return _envelope("get_bios_info", "/sys/class/dmi/id", data)

        return _envelope(
            "get_bios_info",
            "/sys/class/dmi/id",
            None,
            available=False,
            error="BIOS information is unavailable via /sys/class/dmi/id.",
        )

    def _get_network_info(self) -> Dict[str, Any]:
        if self.simulate:
            adapters = parse_lspci_network(SIMULATED_COMMAND_OUTPUTS["lspci_network"])
            return _envelope(
                "get_network_info",
                "lspci (simulated fixture)",
                {"adapters": adapters, "adapter_count": len(adapters)},
                simulated=True,
            )

        lspci_exe = discover_executable("lspci")
        if not lspci_exe:
            return _envelope(
                "get_network_info",
                "lspci",
                None,
                available=False,
                error="lspci utility not found on this system.",
            )
        res = run_safe_command([lspci_exe, "-nn"], timeout=self.timeout)
        if not res.ok:
            return _envelope("get_network_info", "lspci", None, available=False, error=res.error)
        adapters = parse_lspci_network(res.stdout)
        return _envelope(
            "get_network_info",
            "lspci",
            {"adapters": adapters, "adapter_count": len(adapters)},
        )

    def _get_os_info(self) -> Dict[str, Any]:
        if self.simulate:
            os_rel = parse_os_release(SIMULATED_COMMAND_OUTPUTS["os_release"])
            return _envelope(
                "get_os_info",
                "/etc/os-release + uname (simulated fixture)",
                {**os_rel, "kernel": SIMULATED_COMMAND_OUTPUTS["uname"]},
                simulated=True,
            )

        os_rel_text = read_safe_sysfile("/etc/os-release")
        os_rel = parse_os_release(os_rel_text) if os_rel_text else {}
        kernel = f"{platform.system()} {platform.release()} ({platform.machine()})"
        return _envelope(
            "get_os_info",
            "/etc/os-release + platform",
            {
                "pretty_name": os_rel.get("pretty_name") or platform.platform(),
                "name": os_rel.get("name") or platform.system(),
                "version_id": os_rel.get("version_id") or platform.version(),
                "id": os_rel.get("id"),
                "kernel": kernel,
            },
        )

    def _get_system_summary(self) -> Dict[str, Any]:
        return _envelope(
            "get_system_summary",
            "composite_read_only_scan",
            {
                "cpu": self._get_cpu_info(),
                "memory": self._get_memory_summary(),
                "memory_topology": self._get_memory_topology(),
                "storage": self._get_block_devices(),
                "gpu": self._get_gpu_info(),
                "motherboard": self._get_motherboard_info(),
                "bios": self._get_bios_info(),
                "network": self._get_network_info(),
                "os": self._get_os_info(),
            },
            simulated=self.simulate,
        )
