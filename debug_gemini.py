from core.llm_client import _gemini, LLMError

CANDIDATES = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-latest",
]

for model in CANDIDATES:
    try:
        text, t_in, t_out = _gemini(model, "What is 17 * 23? Reply with just the number.", None, 256, 0.2)
        print(f"[OK]   {model}: {text.strip()[:30]!r} (tokens {t_in}/{t_out})")
    except Exception as e:
        print(f"[FAIL] {model}: {str(e)[:250]}")