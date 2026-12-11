"""Deterministic hardware analysis helpers (e.g. RAM upgradeability calculation)."""

from __future__ import annotations

from typing import Any, Dict, Optional


def analyze_ram_upgradeability(
    memory_summary: Optional[Dict[str, Any]],
    memory_topology: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute verified RAM upgradeability strictly from detected topology data."""
    topo_data = (memory_topology or {}).get("data") or {}
    mem_data = (memory_summary or {}).get("data") or {}

    total_slots = topo_data.get("total_slots")
    populated_slots = topo_data.get("populated_slots")
    free_slots = topo_data.get("free_slots")
    max_capacity_gb = topo_data.get("max_capacity_gb")
    installed_gb = topo_data.get("installed_total_gb") or mem_data.get("total_memory_gb")

    if total_slots is None or free_slots is None or max_capacity_gb is None:
        return {
            "can_determine": False,
            "installed_gb": installed_gb,
            "total_slots": total_slots,
            "populated_slots": populated_slots,
            "free_slots": free_slots,
            "max_capacity_gb": max_capacity_gb,
            "max_single_stick_gb": None,
            "max_additional_gb": None,
            "explanation": (
                "Cannot determine RAM upgradeability because memory slot topology or motherboard "
                "maximum capacity could not be read (often requires read access to dmidecode)."
            ),
        }

    per_slot_max = round(max_capacity_gb / total_slots, 2) if total_slots > 0 else None
    headroom_gb = round(max(0.0, max_capacity_gb - float(installed_gb or 0.0)), 2)

    if free_slots <= 0:
        explanation = (
            f"All {total_slots} memory slots are currently populated ({installed_gb} GB installed). "
            f"The board supports up to {max_capacity_gb} GB, so upgrading requires replacing existing module(s)."
        )
        addable = 0.0
    else:
        addable = min(headroom_gb, (per_slot_max or headroom_gb) * free_slots)
        stick_note = (
            f"a stick of up to {int(per_slot_max) if per_slot_max.is_integer() else per_slot_max} GB"
            if per_slot_max is not None and free_slots == 1
            else f"up to {int(addable) if addable.is_integer() else addable} GB across {free_slots} free slot(s)"
        )
        explanation = (
            f"You have {int(installed_gb) if installed_gb and float(installed_gb).is_integer() else installed_gb} GB "
            f"in {populated_slots} of {total_slots} slots. The board supports up to "
            f"{int(max_capacity_gb) if float(max_capacity_gb).is_integer() else max_capacity_gb} GB, "
            f"so you can add {stick_note}."
        )

    return {
        "can_determine": True,
        "installed_gb": installed_gb,
        "total_slots": total_slots,
        "populated_slots": populated_slots,
        "free_slots": free_slots,
        "max_capacity_gb": max_capacity_gb,
        "max_single_stick_gb": per_slot_max,
        "max_additional_gb": addable,
        "explanation": explanation,
    }
