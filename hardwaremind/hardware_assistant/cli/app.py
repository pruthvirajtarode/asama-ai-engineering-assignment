"""Rich + Typer CLI for HardwareMind — Local Linux Hardware Q&A Assistant."""

from __future__ import annotations

import json
import os
import platform
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from hardware_assistant.conversation.assistant import HardwareAssistant
from hardware_assistant.llm.client import LocalLLMClient
from hardware_assistant.tools.registry import HardwareToolRegistry

app = typer.Typer(
    name="hardwaremind",
    help="HardwareMind — Local, privacy-preserving Linux Hardware Q&A Assistant.",
    add_completion=False,
)
info_app = typer.Typer(help="Inspect a specific hardware subsystem directly.")
app.add_typer(info_app, name="info")

console = Console()


def _resolve_simulation(simulate: bool) -> bool:
    if simulate or os.getenv("HARDWAREMIND_SIMULATE", "false").lower() == "true":
        return True
    return False


def _make_assistant(simulate: bool, no_llm: bool = False) -> HardwareAssistant:
    sim = _resolve_simulation(simulate)
    registry = HardwareToolRegistry(simulate=sim)
    llm = LocalLLMClient()
    return HardwareAssistant(registry=registry, llm_client=llm, use_llm=not no_llm)


def _print_banner(assistant: HardwareAssistant) -> None:
    llm_status = assistant.llm_client.check_status()
    mode_label = (
        "[bold yellow]SIMULATION MODE (Linux Laptop Fixtures — NOT Live Host Hardware)[/bold yellow]"
        if assistant.registry.simulate
        else f"[bold green]LIVE SYSTEM INSPECTION ({platform.system()})[/bold green]"
    )
    llm_label = (
        f"[green]Ollama ({llm_status['configured_model']})[/green]"
        if llm_status["available"]
        else "[yellow]Deterministic Grounded Fallback (Ollama not running)[/yellow]"
    )
    console.print(
        Panel.fit(
            f"[bold cyan]HardwareMind[/bold cyan] — Local Linux Hardware Assistant\n"
            f"Mode:    {mode_label}\n"
            f"LLM:     {llm_label}\n"
            f"Privacy: [green]{llm_status['privacy']}[/green]\n"
            f"Policy:  Read-only allow-listed tools only (shell=False, no arbitrary execution)",
            border_style="cyan",
        )
    )


@app.command()
def chat(
    simulate: bool = typer.Option(
        False, "--simulate", help="Run in clearly labelled Windows/demo simulation mode."
    ),
    no_llm: bool = typer.Option(
        False, "--no-llm", help="Force deterministic grounded answers without querying Ollama."
    ),
    question: Optional[str] = typer.Option(
        None, "-q", "--question", help="Ask a single question non-interactively and exit."
    ),
):
    """Start an interactive multi-turn hardware Q&A session."""
    if not simulate and platform.system().lower() != "linux":
        console.print(
            "[yellow]Notice:[/yellow] You are running on "
            f"{platform.system()}. Linux utilities (lscpu, lsblk, dmidecode) are unavailable here. "
            "Pass [bold]--simulate[/bold] for the clearly labelled Linux laptop demo mode."
        )

    assistant = _make_assistant(simulate=simulate, no_llm=no_llm)
    _print_banner(assistant)

    if question:
        res = assistant.ask(question)
        console.print(Panel(res.answer, title="HardwareMind", border_style="blue"))
        if res.tools_called:
            console.print(f"[dim]Tools executed: {', '.join(res.tools_called)}[/dim]")
        return

    console.print("[dim]Type a question, 'history' to inspect tool audit log, or 'exit' to quit.[/dim]\n")
    while True:
        try:
            user_input = console.input("[bold cyan]You > [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nGoodbye!")
            break
        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit", "q"):
            console.print("Goodbye!")
            break
        if user_input.lower() == "history":
            _print_tool_history(assistant)
            continue

        res = assistant.ask(user_input)
        border = "red" if res.security_blocked else ("yellow" if res.simulated else "green")
        console.print(Panel(res.answer, title="HardwareMind", border_style=border))
        if res.tools_called:
            console.print(
                f"[dim]Tools: {', '.join(res.tools_called)} | "
                f"Engine: {'Ollama LLM' if res.used_llm else 'Deterministic Grounded'}[/dim]\n"
            )


def _print_tool_history(assistant: HardwareAssistant) -> None:
    table = Table(title="Tool Execution History")
    table.add_column("Tool", style="cyan")
    table.add_column("Source")
    table.add_column("Cached")
    table.add_column("Available")
    table.add_column("Simulated")
    table.add_column("Timestamp")
    for entry in assistant.memory.tool_history:
        table.add_row(
            entry.tool_name,
            entry.source,
            "Yes" if entry.cached else "No",
            "Yes" if entry.available else "No",
            "Yes" if entry.simulated else "No",
            entry.timestamp,
        )
    console.print(table)


@app.command()
def scan(
    simulate: bool = typer.Option(False, "--simulate", help="Use clearly labelled Linux fixture data."),
    as_json: bool = typer.Option(False, "--json", help="Print normalized hardware JSON."),
):
    """Run a full read-only hardware scan across all allow-listed subsystems."""
    registry = HardwareToolRegistry(simulate=_resolve_simulation(simulate))
    summary = registry.execute_tool("get_system_summary")
    if as_json:
        console.print_json(json.dumps(summary, default=str))
        return

    if summary.get("simulated"):
        console.print("[bold yellow]SIMULATION MODE: Displaying Linux laptop fixture data.[/bold yellow]")

    data = summary.get("data") or {}
    table = Table(title="HardwareMind System Scan")
    table.add_column("Subsystem", style="cyan", no_wrap=True)
    table.add_column("Available")
    table.add_column("Source")
    table.add_column("Summary")

    for key, envelope in data.items():
        avail = "[green]Yes[/green]" if envelope.get("available") else "[red]No[/red]"
        if envelope.get("permission_denied"):
            avail = "[yellow]Permission Denied[/yellow]"
        src = str(envelope.get("source") or "—")
        detail = envelope.get("error") or json.dumps(envelope.get("data"), default=str)[:110]
        table.add_row(key.upper(), avail, src, detail)

    console.print(table)


@app.command()
def doctor(
    simulate: bool = typer.Option(False, "--simulate", help="Inspect diagnostics with simulation flag."),
):
    """Check command availability, privilege status, privacy posture, and local LLM status."""
    registry = HardwareToolRegistry(simulate=_resolve_simulation(simulate))
    llm = LocalLLMClient()
    caps = registry.get_capabilities()
    llm_status = llm.check_status()

    console.print(
        Panel.fit(
            f"[bold cyan]HardwareMind Doctor[/bold cyan]\n"
            f"OS:           {caps['platform']['system']} {caps['platform']['release']} ({caps['platform']['machine']})\n"
            f"Running Root: {caps['running_as_root']} (recommended: False)\n"
            f"Simulate:     {caps['simulate_mode']}\n"
            f"LLM Status:   {llm_status['provider']} (Ollama reachable: {llm_status['available']})\n"
            f"Privacy:      {llm_status['privacy']}",
            border_style="cyan",
        )
    )

    table = Table(title="Read-Only Linux Utility Discovery (shutil.which)")
    table.add_column("Utility", style="cyan")
    table.add_column("Status")
    table.add_column("Resolved Path")
    for name, path in caps["binaries"].items():
        table.add_row(name, "[green]Available[/green]" if path else "[yellow]Missing[/yellow]", path or "—")
    console.print(table)


def _run_info_tool(tool_name: str, simulate: bool, as_json: bool) -> None:
    registry = HardwareToolRegistry(simulate=_resolve_simulation(simulate))
    res = registry.execute_tool(tool_name)
    if as_json:
        console.print_json(json.dumps(res, default=str))
        return
    if res.get("simulated"):
        console.print("[bold yellow]SIMULATION MODE (Fixture Data)[/bold yellow]")
    console.print_json(json.dumps(res, default=str))


@info_app.command("cpu")
def info_cpu(
    simulate: bool = typer.Option(False, "--simulate"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
):
    """Inspect CPU specifications."""
    _run_info_tool("get_cpu_info", simulate, as_json)


@info_app.command("memory")
def info_memory(
    simulate: bool = typer.Option(False, "--simulate"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
):
    """Inspect RAM capacity and slot topology."""
    registry = HardwareToolRegistry(simulate=_resolve_simulation(simulate))
    out = {
        "summary": registry.execute_tool("get_memory_summary"),
        "topology": registry.execute_tool("get_memory_topology"),
    }
    if as_json:
        console.print_json(json.dumps(out, default=str))


@info_app.command("storage")
def info_storage(
    simulate: bool = typer.Option(False, "--simulate"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
):
    """Inspect block storage devices (NVMe/SSD/HDD)."""
    _run_info_tool("get_block_devices", simulate, as_json)


@info_app.command("gpu")
def info_gpu(
    simulate: bool = typer.Option(False, "--simulate"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
):
    """Inspect GPU devices."""
    _run_info_tool("get_gpu_info", simulate, as_json)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
