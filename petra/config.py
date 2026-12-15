"""Settings from the environment, and project-wide constants."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
# litellm ships a price table; don't fetch the live one on every start
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

# ---- constants ----------------------------------------------------------
NULL_ANSWER = "Insufficient information."  # confirmed against the dataset in Phase 2
EVAL_SEED = int(os.getenv("EVAL_SEED", "42"))
CONTEXT_TOKEN_CAP = 1024  # = 4 baseline chunks of 256 tokens; same cap for every system

# ---- HydraDB / SelfGraph ----------------------------------------------------
HYDRADB_URI = os.getenv("HYDRADB_URI", "bolt://127.0.0.1:7687")
HYDRADB_TOKEN_FILE = ROOT / os.getenv("HYDRADB_TOKEN_FILE", ".hydradb/auth-token")
SELFGRAPH_NAMESPACE = os.getenv("SELFGRAPH_NAMESPACE") or "default"

# ---- models ------------------------------------------------------------------
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_REASONING = os.getenv("LLM_REASONING", "low")
LLM_RPM = float(os.getenv("LLM_RPM") or 0) or None
LLM_TPM = float(os.getenv("LLM_TPM") or 0) or None

# List prices per million tokens (input, output), for the cost column in results.md.
# Source: litellm's bundled price table (litellm 1.113.4), read Dec 14, 2026; not re-checked on the
# provider pages. The runs themselves used free tiers and cost $0.
PRICE_PER_M = {
    "groq/openai/gpt-oss-120b": (0.15, 0.60),
    "cerebras/gpt-oss-120b": (0.35, 0.75),
}
PRICE_READ = "litellm 1.113.4 price table, read 2026-12-14"

# ---- paths ------------------------------------------------------------------
DATA_RAW = ROOT / "data" / "raw"
SPLITS_DIR = ROOT / "data" / "splits"
CACHE_DIR = ROOT / "cache"
RESULTS_DIR = ROOT / "results"


def hydradb_token() -> str:
    """Read the HydraDB auth token from its file (never logged)."""
    return HYDRADB_TOKEN_FILE.read_text(encoding="utf-8").strip()
