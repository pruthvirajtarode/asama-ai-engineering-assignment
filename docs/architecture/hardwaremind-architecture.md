# HardwareMind Architecture Reference

## Pipeline
1. **Prompt Safety Guard**: Blocks destructive/arbitrary shell requests immediately.
2. **Intent Detection & Memory**: Maps natural-language queries and follow-ups (`"and what about the GPU?"`) to predefined allow-listed tool IDs and checks the TTL fact cache.
3. **Allow-List Validator (`security/allowlist.py`)**: Verifies tool IDs against `ALLOWED_TOOLS`, rejects shell metacharacters and unapproved parameters.
4. **Safe Execution (`execution/discovery.py`, `execution/runner.py`)**: Resolves binaries via `shutil.which` in trusted directories and runs `subprocess.run(argv, shell=False, timeout=5)`.
5. **Structured Parsers (`parsers/parsers.py`)**: Normalizes raw outputs from `lscpu`, `free`, `/proc/meminfo`, `dmidecode`, `lsblk`, `lspci`, `nvidia-smi`, `/sys/class/dmi/id`, and `/etc/os-release` into JSON envelopes with `source`, `timestamp`, `available`, `permission_denied`, `simulated`, and explicit `null` values.
6. **Deterministic Analyzers (`hardware/analyzer.py`)**: Calculates verified RAM upgradeability from slot topology and board max capacity.
7. **Grounded Answer Generation (`llm/client.py`, `conversation/assistant.py`)**: Queries local Ollama with a strict anti-hallucination system prompt or falls back to a deterministic grounded formatter.
