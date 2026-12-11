"""Dedicated parsers converting raw Linux utility outputs into normalized structured JSON."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional


def _parse_size_to_gb(raw: str) -> Optional[float]:
    if not raw:
        return None
    m = re.search(r"([\d.]+)\s*(TB|GB|MB|KB|GiB|MiB)", raw, re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).upper()
    if unit == "TB":
        return round(val * 1024.0, 2)
    if unit in ("GB", "GIB"):
        return round(val, 2)
    if unit in ("MB", "MIB"):
        return round(val / 1024.0, 2)
    if unit == "KB":
        return round(val / (1024.0 * 1024.0), 4)
    return None


def parse_lscpu(output: str) -> Dict[str, Any]:
    """Parse `lscpu` text output into normalized CPU dictionary."""
    kv: Dict[str, str] = {}
    for line in (output or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            kv[k.strip().lower()] = v.strip()

    vendor = kv.get("vendor id")
    manufacturer = None
    if vendor:
        if "intel" in vendor.lower():
            manufacturer = "Intel"
        elif "amd" in vendor.lower():
            manufacturer = "AMD"
        elif "arm" in vendor.lower() or "apple" in vendor.lower():
            manufacturer = vendor
        else:
            manufacturer = vendor

    def _int_val(key: str) -> Optional[int]:
        raw = kv.get(key)
        if not raw:
            return None
        m = re.search(r"\d+", raw)
        return int(m.group(0)) if m else None

    def _float_val(key: str) -> Optional[float]:
        raw = kv.get(key)
        if not raw:
            return None
        try:
            return round(float(raw.replace(",", ".")), 2)
        except ValueError:
            return None

    cores_per_socket = _int_val("core(s) per socket")
    sockets = _int_val("socket(s)") or 1
    total_cores = cores_per_socket * sockets if cores_per_socket is not None else None
    threads = _int_val("cpu(s)")

    return {
        "manufacturer": manufacturer,
        "vendor_id": vendor,
        "model": kv.get("model name"),
        "architecture": kv.get("architecture"),
        "cores": total_cores,
        "threads": threads,
        "sockets": _int_val("socket(s)"),
        "max_mhz": _float_val("cpu max mhz"),
        "min_mhz": _float_val("cpu min mhz"),
        "virtualization": kv.get("virtualization"),
        "l3_cache": kv.get("l3 cache"),
    }


def parse_free_bytes(output: str) -> Dict[str, Any]:
    """Parse `free -b` output into normalized byte counts."""
    mem_total = mem_used = mem_free = mem_available = None
    swap_total = swap_used = None

    for line in (output or "").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0].lower().startswith("mem:"):
            if len(parts) >= 4:
                mem_total = int(parts[1]) if parts[1].isdigit() else None
                mem_used = int(parts[2]) if parts[2].isdigit() else None
                mem_free = int(parts[3]) if parts[3].isdigit() else None
            if len(parts) >= 7:
                mem_available = int(parts[6]) if parts[6].isdigit() else None
        elif parts[0].lower().startswith("swap:"):
            if len(parts) >= 3:
                swap_total = int(parts[1]) if parts[1].isdigit() else None
                swap_used = int(parts[2]) if parts[2].isdigit() else None

    return {
        "total_memory_bytes": mem_total,
        "used_memory_bytes": mem_used,
        "free_memory_bytes": mem_free,
        "available_memory_bytes": mem_available,
        "total_memory_gb": round(mem_total / (1024**3), 2) if mem_total is not None else None,
        "available_memory_gb": round(mem_available / (1024**3), 2) if mem_available is not None else None,
        "swap_total_bytes": swap_total,
        "swap_used_bytes": swap_used,
    }


def parse_proc_meminfo(output: str) -> Dict[str, Any]:
    """Fallback parser for /proc/meminfo when `free` is unavailable."""
    vals: Dict[str, int] = {}
    for line in (output or "").splitlines():
        m = re.match(r"^(\w+):\s+(\d+)\s*kB", line)
        if m:
            vals[m.group(1)] = int(m.group(2)) * 1024

    total = vals.get("MemTotal")
    free = vals.get("MemFree")
    avail = vals.get("MemAvailable")
    used = (total - avail) if (total is not None and avail is not None) else None
    return {
        "total_memory_bytes": total,
        "used_memory_bytes": used,
        "free_memory_bytes": free,
        "available_memory_bytes": avail,
        "total_memory_gb": round(total / (1024**3), 2) if total is not None else None,
        "available_memory_gb": round(avail / (1024**3), 2) if avail is not None else None,
        "swap_total_bytes": vals.get("SwapTotal"),
        "swap_used_bytes": (
            vals["SwapTotal"] - vals["SwapFree"]
            if "SwapTotal" in vals and "SwapFree" in vals
            else None
        ),
    }


def parse_dmidecode_memory(output: str) -> Dict[str, Any]:
    """Parse `dmidecode -t memory` into slot topology and board max capacity."""
    max_capacity_gb: Optional[float] = None
    total_slots: Optional[int] = None
    slots: List[Dict[str, Any]] = []

    blocks = re.split(r"\nHandle\s+0x[0-9a-fA-F]+,", "\n" + (output or ""))
    for block in blocks[1:]:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        kv: Dict[str, str] = {}
        for ln in lines:
            if ":" in ln:
                k, v = ln.split(":", 1)
                kv[k.strip().lower()] = v.strip()

        if "physical memory array" in block.lower():
            if "maximum capacity" in kv:
                max_capacity_gb = _parse_size_to_gb(kv["maximum capacity"])
            if "number of devices" in kv and kv["number of devices"].isdigit():
                total_slots = int(kv["number of devices"])
        elif "memory device" in block.lower():
            size_raw = kv.get("size", "")
            installed = bool(size_raw) and "no module" not in size_raw.lower() and "unknown" not in size_raw.lower()
            size_gb = _parse_size_to_gb(size_raw) if installed else 0.0
            slots.append(
                {
                    "locator": kv.get("locator"),
                    "installed": installed,
                    "size_gb": size_gb if installed else None,
                    "type": kv.get("type") if installed else None,
                    "speed": kv.get("speed") if installed else None,
                    "form_factor": kv.get("form factor"),
                    "manufacturer": kv.get("manufacturer") if installed else None,
                }
            )

    if total_slots is None and slots:
        total_slots = len(slots)

    populated_slots = sum(1 for s in slots if s["installed"])
    free_slots = (total_slots - populated_slots) if total_slots is not None else None
    installed_total_gb = round(sum(float(s["size_gb"] or 0.0) for s in slots), 2) if slots else None

    return {
        "max_capacity_gb": max_capacity_gb,
        "total_slots": total_slots,
        "populated_slots": populated_slots if slots else None,
        "free_slots": free_slots,
        "installed_total_gb": installed_total_gb,
        "slots": slots,
    }


def parse_lsblk_json(output: str) -> Dict[str, Any]:
    """Parse `lsblk -J -b -o NAME,SIZE,TYPE,TRAN,ROTA,MODEL,MOUNTPOINT` JSON output."""
    try:
        parsed = json.loads(output or "{}")
    except json.JSONDecodeError:
        return {"disks": [], "parse_error": "Invalid JSON returned by lsblk."}

    disks: List[Dict[str, Any]] = []
    for dev in parsed.get("blockdevices", []):
        if dev.get("type") not in ("disk", "nvme"):
            continue
        size_bytes = dev.get("size")
        if isinstance(size_bytes, str) and size_bytes.isdigit():
            size_bytes = int(size_bytes)
        tran = (dev.get("tran") or "").lower() or None
        name = dev.get("name") or ""
        rota = dev.get("rota")
        if isinstance(rota, str):
            rota = rota in ("1", "true", "True")
        is_nvme = (tran == "nvme") or name.startswith("nvme")
        media_type = "NVMe SSD" if is_nvme else ("HDD" if rota else "SSD")
        disks.append(
            {
                "name": name,
                "model": (dev.get("model") or "").strip() or None,
                "size_bytes": size_bytes if isinstance(size_bytes, int) else None,
                "size_gb": round(size_bytes / (1024**3), 2) if isinstance(size_bytes, int) else None,
                "transport": tran,
                "is_nvme": is_nvme,
                "rotational": rota,
                "media_type": media_type,
                "mountpoints": [
                    c.get("mountpoint")
                    for c in (dev.get("children") or [])
                    if c.get("mountpoint")
                ],
            }
        )

    return {"disks": disks, "disk_count": len(disks)}


def parse_lspci_gpus(output: str) -> List[Dict[str, Any]]:
    """Parse `lspci -nn` lines matching VGA/3D/Display controllers."""
    gpus: List[Dict[str, Any]] = []
    for line in (output or "").splitlines():
        if any(tag in line for tag in ("VGA compatible controller", "3D controller", "Display controller")):
            parts = line.split(": ", 1)
            bus_and_type = parts[0] if parts else ""
            desc = parts[1].strip() if len(parts) > 1 else line.strip()
            vendor = "Unknown"
            lower = desc.lower()
            if "nvidia" in lower:
                vendor = "NVIDIA"
            elif re.search(r"\b(amd|ati|radeon)\b", lower):
                vendor = "AMD"
            elif "intel" in lower:
                vendor = "Intel"
            gpus.append(
                {
                    "pci_slot": bus_and_type.split(" ", 1)[0] if bus_and_type else None,
                    "vendor": vendor,
                    "model": desc,
                    "vram_mib": None,
                    "driver_version": None,
                }
            )
    return gpus


def parse_nvidia_smi(output: str) -> List[Dict[str, Any]]:
    """Parse `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader`."""
    devices: List[Dict[str, Any]] = []
    for line in (output or "").splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 3:
            vram_match = re.search(r"(\d+)", parts[1])
            devices.append(
                {
                    "vendor": "NVIDIA",
                    "model": parts[0],
                    "vram_mib": int(vram_match.group(1)) if vram_match else None,
                    "driver_version": parts[2],
                }
            )
    return devices


def parse_lspci_network(output: str) -> List[Dict[str, Any]]:
    adapters: List[Dict[str, Any]] = []
    for line in (output or "").splitlines():
        if any(tag in line for tag in ("Network controller", "Ethernet controller")):
            parts = line.split(": ", 1)
            kind = "Wi-Fi / Wireless" if "Network controller" in line else "Ethernet"
            adapters.append(
                {
                    "type": kind,
                    "description": parts[1].strip() if len(parts) > 1 else line.strip(),
                }
            )
    return adapters


def parse_os_release(output: str) -> Dict[str, Optional[str]]:
    kv: Dict[str, str] = {}
    for line in (output or "").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip().strip('"')
    return {
        "pretty_name": kv.get("PRETTY_NAME"),
        "name": kv.get("NAME"),
        "version_id": kv.get("VERSION_ID"),
        "id": kv.get("ID"),
    }
