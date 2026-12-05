import time
from core.llm_client import _gemini

CANDIDATES = [
    "gemini-3.1-pro-preview",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemma-4-31b-it",
]

for model in CANDIDATES:
    start = time.perf_counter()
    try:
        text, t_in, t_out = _gemini(model, "What is 17 * 23? Reply with just the number.", None, 256, 0.2)
        ms = round((time.perf_counter() - start) * 1000)
        print(f"[OK]   {model}: {text.strip()[:30]!r} | {ms} ms | tokens {t_in}/{t_out}")
    except Exception as e:
        ms = round((time.perf_counter() - start) * 1000)
        print(f"[FAIL] {model} | {ms} ms | {str(e)[:300]}")