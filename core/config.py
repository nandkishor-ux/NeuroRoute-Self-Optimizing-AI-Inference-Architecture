import os
from dotenv import load_dotenv

load_dotenv()

KEYS = {
    "groq": os.getenv("GROQ_API_KEY"),
    "gemini": os.getenv("GEMINI_API_KEY"),
    "openrouter": os.getenv("OPENROUTER_API_KEY"),
}

BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}

# role -> which provider/model runs it
MODELS = {
    "tier1": {"provider": "groq", "model": "openai/gpt-oss-20b",
              "extra": {"reasoning_effort": "low"}},
    "tier2": {"provider": "groq", "model": "qwen/qwen3.8-27b"},
    "tier3": {"provider": "groq", "model": "openai/gpt-oss-120b",
              "extra": {"reasoning_effort": "high"}},
    "verifier": {"provider": "gemini", "model": "gemini-3.5-flash-lite"},
    "backup": {"provider": "openrouter", "model": "google/gemma-4-31b-it:free"},
}

FALLBACKS = {
    "tier1": ["tier1", "tier3", "backup"],
    "tier2": ["tier2", "tier3", "backup"],
    "tier3": ["tier3", "tier2", "backup"],
    "verifier": ["verifier", "tier2", "backup"],
    "backup": ["backup", "tier3"],
}

# NOTIONAL prices in USD per 1M tokens (input, output), for cost tracking.
PRICES = {
    "tier1": (0.10, 0.50),
    "tier2": (0.30, 0.90),
    "tier3": (0.15, 0.60),
    "verifier": (0.10, 0.40),
    "backup": (0.10, 0.40),
}