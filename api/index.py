"""Vercel Serverless entrypoint exporting the AgentConnect FastAPI app."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("VERCEL", "1")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "agentconnect" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import _bootstrap_db, app  # noqa: E402

# Ensure DB tables & demo seed are initialized on serverless cold start
_bootstrap_db()
