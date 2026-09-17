"""
Configuration & Environment Loader for Toto Agent.
Loads settings from environment variables or .env with hardcoded production fallbacks.
"""

import os
from pathlib import Path

# Paths
AGENT_DIR = Path(__file__).resolve().parent
ROOT_DIR = AGENT_DIR.parent
ENV_PATH = AGENT_DIR / ".env"

def load_env_file(filepath: Path):
    """Simple, dependency-free .env file parser."""
    if not filepath.exists():
        return
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    # Strip inline comments
                    if "#" in val:
                        val = val.split("#", 1)[0]
                    val = val.strip().strip("'\"")
                    if key and key not in os.environ:
                        os.environ[key] = val
    except Exception:
        pass

load_env_file(ENV_PATH)
load_env_file(ROOT_DIR / ".env")

# Hardcoded fallback key for universal Vercel deployment
DEFAULT_API_KEY = "8de79679c98d4f2c8174510df6d7c1cd.yYY3Z_-Ky8EWXAVuORctsq35"

BASE_URL = os.environ.get("OLLAMA_BASE_URL") or os.environ.get("TOTO_BASE_URL") or "https://ollama.com/v1"
MODEL_NAME = os.environ.get("OLLAMA_MODEL") or os.environ.get("TOTO_MODEL") or "nemotron-3-super:cloud"
API_KEY = (
    os.environ.get("OLLAMA_API_KEY") or 
    os.environ.get("TOTO_API_KEY") or 
    os.environ.get("TOTO_API") or 
    DEFAULT_API_KEY
)

# Potential dataset locations for serverless and local execution
DATA_JSONL_CANDIDATES = [
    AGENT_DIR / "data" / "toto_english_2col.jsonl",
    ROOT_DIR / "data" / "toto_english_2col.jsonl",
    Path("data/toto_english_2col.jsonl"),
    Path("toto_agent/data/toto_english_2col.jsonl"),
]

DATA_JSONL = next((p for p in DATA_JSONL_CANDIDATES if p.exists()), AGENT_DIR / "data" / "toto_english_2col.jsonl")
