from core.llm_client import call_llm, LLMError

PROMPT = "What is 17 * 23? Reply with just the number."

for role in ["tier1", "tier2", "tier3", "verifier", "backup"]:
    try:
        r = call_llm(role, PROMPT)
        print(f"[OK]   {role:9} -> {r['model']} | answer: {r['text'][:40]!r} | "
              f"{r['latency_ms']} ms | tokens {r['tokens_in']}/{r['tokens_out']} | "
              f"fallback: {r['fell_back']}")
    except LLMError as e:
        print(f"[FAIL] {role:9} -> {e}")