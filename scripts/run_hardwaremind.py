"""Convenience launcher for HardwareMind CLI."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HM_DIR = Path(__file__).resolve().parent.parent / "hardwaremind"


def main() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(HM_DIR)
    args = sys.argv[1:] or ["chat", "--simulate"]
    subprocess.run(
        [sys.executable, "-m", "hardware_assistant.main", *args],
        cwd=str(HM_DIR),
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()
