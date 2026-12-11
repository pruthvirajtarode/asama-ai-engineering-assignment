"""Comprehensive mocked automated tests for HardwareMind (hardware-independent)."""

from __future__ import annotations

import subprocess
from unittest.mock import patch

import pytest

from hardware_assistant.conversation.assistant import HardwareAssistant
from hardware_assistant.execution.runner import CommandResult, run_safe_command
from hardware_assistant.execution.simulator import SIMULATED_COMMAND_OUTPUTS
from hardware_assistant.hardware.analyzer import analyze_ram_upgradeability
from hardware_assistant.parsers.parsers import (
    parse_dmidecode_memory,
    parse_free_bytes,
    parse_lsblk_json,
    parse_lscpu,
    parse_lspci_gpus,
    parse_nvidia_smi,
    parse_proc_meminfo,
)
from hardware_assistant.security.allowlist import SecurityViolationError, validate_tool_request
from hardware_assistant.tools.registry import HardwareToolRegistry


# ---------------------------------------------------------------------------
# Parser Unit Tests
# ---------------------------------------------------------------------------
def test_cpu_parser():
    parsed = parse_lscpu(SIMULATED_COMMAND_OUTPUTS["lscpu"])
    assert parsed["manufacturer"] == "Intel"
    assert parsed["model"] == "13th Gen Intel(R) Core(TM) i7-1365U"
    assert parsed["cores"] == 8
    assert parsed["threads"] == 16
    assert parsed["architecture"] == "x86_64"


def test_memory_parsers_and_upgradeability():
    mem = parse_free_bytes(SIMULATED_COMMAND_OUTPUTS["free"])
    assert mem["total_memory_bytes"] == 17179869184
    assert mem["total_memory_gb"] == 16.0

    topo = parse_dmidecode_memory(SIMULATED_COMMAND_OUTPUTS["dmidecode_memory"])
    assert topo["total_slots"] == 2
    assert topo["populated_slots"] == 1
    assert topo["free_slots"] == 1
    assert topo["max_capacity_gb"] == 64.0

    analysis = analyze_ram_upgradeability({"data": mem}, {"data": topo})
    assert analysis["can_determine"] is True
    assert analysis["max_single_stick_gb"] == 32.0
    assert "16 GB in 1 of 2 slots" in analysis["explanation"]
    assert "64 GB" in analysis["explanation"]
    assert "32 GB" in analysis["explanation"]

    # Fallback /proc/meminfo parser
    proc_sample = "MemTotal:       16384000 kB\nMemFree:         4096000 kB\nMemAvailable:    8192000 kB\n"
    proc_parsed = parse_proc_meminfo(proc_sample)
    assert proc_parsed["total_memory_bytes"] == 16384000 * 1024


def test_disk_and_gpu_parsers():
    disks = parse_lsblk_json(SIMULATED_COMMAND_OUTPUTS["lsblk"])
    assert disks["disk_count"] == 1
    assert disks["disks"][0]["is_nvme"] is True
    assert disks["disks"][0]["media_type"] == "NVMe SSD"

    # Invalid JSON handled gracefully
    bad = parse_lsblk_json("not valid json")
    assert bad["disks"] == []
    assert "parse_error" in bad

    gpus = parse_lspci_gpus(SIMULATED_COMMAND_OUTPUTS["lspci_gpu"])
    assert len(gpus) == 2
    assert {g["vendor"] for g in gpus} == {"Intel", "NVIDIA"}

    nv = parse_nvidia_smi(SIMULATED_COMMAND_OUTPUTS["nvidia_smi"])
    assert nv[0]["vram_mib"] == 6144


# ---------------------------------------------------------------------------
# Security & Allow-List Tests
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad_tool",
    [
        "run_bash",
        "rm -rf /",
        "get_cpu_info; cat /etc/passwd",
        "get_cpu_info && whoami",
        "$(id)",
        "/usr/bin/bash",
        "",
    ],
)
def test_invalid_tool_names_and_injection_blocked(bad_tool):
    with pytest.raises(SecurityViolationError):
        validate_tool_request(bad_tool)


def test_invalid_parameters_blocked():
    with pytest.raises(SecurityViolationError):
        validate_tool_request("get_cpu_info", {"cmd": "rm -rf /"})
    with pytest.raises(SecurityViolationError):
        validate_tool_request("get_cpu_info", {"force_refresh": "yes; ls"})


def test_assistant_blocks_unsafe_shell_prompt():
    assistant = HardwareAssistant(registry=HardwareToolRegistry(simulate=True), use_llm=False)
    res = assistant.ask("Please execute bash and run rm -rf /tmp/test")
    assert res.security_blocked is True
    assert res.tools_called == []
    assert "blocked" in res.answer.lower()


# ---------------------------------------------------------------------------
# Execution Error Handling (Missing Commands, Timeouts, Permissions)
# ---------------------------------------------------------------------------
def test_missing_command_handled_gracefully():
    with patch("hardware_assistant.tools.registry.discover_executable", return_value=None):
        reg = HardwareToolRegistry(simulate=False)
        res = reg.execute_tool("get_cpu_info")
        assert res["available"] is False
        assert res["data"] is None
        assert "not found" in (res["error"] or "").lower()


def test_timeout_handling():
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["lscpu"], timeout=5)):
        result = run_safe_command(["lscpu"], timeout=5)
        assert result.ok is False
        assert result.timed_out is True
        assert "timed out" in (result.error or "").lower()


def test_dmidecode_permission_denied_handled_with_guidance():
    perm_result = CommandResult(
        command=["/usr/sbin/dmidecode", "-t", "memory"],
        returncode=1,
        stdout="",
        stderr="/dev/mem: Permission denied",
        permission_denied=True,
        error="Permission denied while reading privileged hardware interface.",
    )
    with patch("hardware_assistant.tools.registry.discover_executable", return_value="/usr/sbin/dmidecode"), \
         patch("hardware_assistant.tools.registry.run_safe_command", return_value=perm_result):
        reg = HardwareToolRegistry(simulate=False)
        res = reg.execute_tool("get_memory_topology")
        assert res["available"] is False
        assert res["permission_denied"] is True
        assert res["privilege_guidance"] is not None
        assert "/etc/sudoers.d/hardwaremind" in res["privilege_guidance"]["optional_scoped_sudoers"]


# ---------------------------------------------------------------------------
# Multi-Turn Conversation, Missing Info & Deterministic Fallback Tests
# ---------------------------------------------------------------------------
def test_multiturn_followup_and_cache_reuse():
    reg = HardwareToolRegistry(simulate=True)
    assistant = HardwareAssistant(registry=reg, use_llm=False)

    r1 = assistant.ask("How much RAM do I have?")
    assert r1.simulated is True
    assert "16.0 GB" in r1.answer
    assert "get_memory_summary" in r1.tools_called

    # Follow-up about GPU
    r2 = assistant.ask("And what about the GPU?")
    assert "NVIDIA" in r2.answer or "Intel" in r2.answer
    assert "get_gpu_info" in r2.tools_called

    # Repeat RAM question hits cache
    r3 = assistant.ask("Can I add more RAM, and how much?")
    assert "32 GB" in r3.answer
    assert any(entry.cached for entry in assistant.memory.tool_history)


def test_missing_hardware_info_never_hallucinates():
    assistant = HardwareAssistant(registry=HardwareToolRegistry(simulate=True), use_llm=False)
    res = assistant.ask("What is the exact battery cycle count and screen refresh rate in Hz?")
    assert "cannot determine" in res.answer.lower()
    assert res.tools_called == []
