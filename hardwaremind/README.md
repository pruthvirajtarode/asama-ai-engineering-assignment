# HardwareMind — Local Linux Hardware Q&A Assistant

A privacy-preserving, security-hardened CLI assistant that inspects Linux laptop hardware using strictly allow-listed read-only system utilities and answers natural-language questions without hallucinating specifications.

## Features
- **10 Predefined Read-Only Tools**: `get_cpu_info`, `get_memory_summary`, `get_memory_topology`, `get_block_devices`, `get_gpu_info`, `get_motherboard_info`, `get_bios_info`, `get_network_info`, `get_system_summary`, `get_os_info`.
- **Zero Arbitrary Shell Execution**: `subprocess.run(argv, shell=False, timeout=5)` with trusted binary discovery (`shutil.which`) and strict allow-list validation.
- **Least-Privilege Handling**: Attempts non-root paths first, detects `dmidecode` permission errors gracefully, and prints scoped `/etc/sudoers.d/hardwaremind` guidance without ever escalating privileges.
- **Local-First AI**: Integrates with local Ollama (`qwen2.5:7b` / `llama3.2`) with an automatic deterministic grounded fallback when Ollama is offline. Cloud LLMs are disabled by default.
- **Multi-Turn Memory & Cache**: Resolves follow-up questions and reuses fresh cached hardware facts.

## Commands

```bash
hardwaremind chat [--simulate] [--no-llm] [-q "How much RAM do I have?"]
hardwaremind scan [--simulate] [--json]
hardwaremind info cpu [--simulate]
hardwaremind info memory [--simulate]
hardwaremind info storage [--simulate]
hardwaremind info gpu [--simulate]
hardwaremind doctor [--simulate]
hardwaremind --help
```

## Running Tests

```bash
pytest -v tests/test_hardwaremind.py
```
