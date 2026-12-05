import time
import requests

from core.config import KEYS, BASE_URLS, MODELS, FALLBACKS, PRICES


class LLMError(Exception):
    pass


def _openai_style(provider, model, prompt, system, max_tokens, temperature, extra):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    payload.update(extra or {})
    r = requests.post(
        f"{BASE_URLS[provider]}/chat/completions",
        headers={"Authorization": f"Bearer {KEYS[provider]}"},
        json=payload,
        timeout=90,
    )
    if r.status_code != 200:
        raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
    d = r.json()
    text = d["choices"][0]["message"].get("content") or ""
    usage = d.get("usage", {})
    return text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def _gemini(model, prompt, system, max_tokens, temperature):
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max(max_tokens, 2048),  # thinking tokens count too
            "temperature": temperature,
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    r = requests.post(
        f"{BASE_URLS['gemini']}/models/{model}:generateContent",
        headers={"x-goog-api-key": KEYS["gemini"] or ""},
        json=payload,
        timeout=120,
    )
    if r.status_code != 200:
        raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
    d = r.json()
    parts = (d.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts)
    usage = d.get("usageMetadata", {})
    tokens_out = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    return text, usage.get("promptTokenCount", 0), tokens_out


def call_llm(role, prompt, system=None, max_tokens=1024, temperature=0.2):
    """Call a model by role. Retries once, then falls back down the chain."""
    errors = []
    for used_role in FALLBACKS[role]:
        spec = MODELS[used_role]
        for attempt in range(2):
            start = time.perf_counter()
            try:
                if spec["provider"] == "gemini":
                    text, t_in, t_out = _gemini(
                        spec["model"], prompt, system, max_tokens, temperature
                    )
                else:
                    text, t_in, t_out = _openai_style(
                        spec["provider"], spec["model"], prompt, system,
                        max_tokens, temperature, spec.get("extra"),
                    )
                if not text.strip():
                    raise LLMError("empty response")
                latency_ms = (time.perf_counter() - start) * 1000
                p_in, p_out = PRICES[used_role]
                cost = (t_in * p_in + t_out * p_out) / 1_000_000
                return {
                    "text": text.strip(),
                    "role": used_role,
                    "model": spec["model"],
                    "provider": spec["provider"],
                    "latency_ms": round(latency_ms),
                    "tokens_in": t_in,
                    "tokens_out": t_out,
                    "cost_usd": cost,
                    "fell_back": used_role != role,
                }
            except Exception as e:
                errors.append(f"{used_role}(try {attempt + 1}): {str(e)[:120]}")
                time.sleep(1.5 * (attempt + 1))
    raise LLMError(" || ".join(errors))