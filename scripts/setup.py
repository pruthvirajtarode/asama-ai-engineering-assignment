"""One-step setup script for AgentConnect & HardwareMind."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path) -> None:
    print(f"-> Running {' '.join(cmd)} in {cwd}")
    subprocess.run(cmd, cwd=str(cwd), check=True)


def main() -> None:
    run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], ROOT / "agentconnect" / "backend")
    run([sys.executable, "-m", "pip", "install", "-e", "."], ROOT / "hardwaremind")
    run(["npm", "install"], ROOT / "agentconnect" / "frontend")
    run([sys.executable, str(ROOT / "scripts" / "seed_data.py")], ROOT)
    print("Setup complete!")


if __name__ == "__main__":
    main()
