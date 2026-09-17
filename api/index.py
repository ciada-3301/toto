"""
Vercel Serverless WSGI Entrypoint for Toto Agentic AI Translation Application.
"""

import sys
import os
from pathlib import Path

# Set up paths so that toto_agent and root are on sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

TOTO_AGENT_DIR = BASE_DIR / "toto_agent"
if str(TOTO_AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(TOTO_AGENT_DIR))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from toto_agent.app import app

if __name__ == "__main__":
    app.run(debug=True)
