import base64
import time
import requests
from core.config import KEYS, BASE_URLS, PRICES


def transcribe_audio(file_bytes: bytes, filename: str = "audio.wav") -> dict:
    """Transcribe audio using Groq whisper-large-v3-turbo."""
    start = time.perf_counter()
    r = requests.post(
        f"{BASE_URLS['groq']}/audio/transcriptions",
        headers={"Authorization": f"Bearer {KEYS['groq']}"},
        files={"file": (filename, file_bytes)},
        data={"model": "whisper-large-v3-turbo", "response_format": "json"},
        timeout=60,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Audio transcription failed ({r.status_code}): {r.text[:200]}")
    text = r.json().get("text", "").strip()
    return {
        "step": "audio_transcribe",
        "model": "whisper-large-v3-turbo",
        "provider": "groq",
        "text": text,
        "latency_ms": round((time.perf_counter() - start) * 1000),
        "tokens_in": 0,
        "tokens_out": len(text.split()),
        "cost_usd": 0.0001,
    }


def analyze_image(file_bytes: bytes, mime_type: str, user_prompt: str) -> dict:
    """Inspect image + question using Gemini Vision (gemini-3.5-flash-lite)."""
    start = time.perf_counter()
    b64 = base64.b64encode(file_bytes).decode("utf-8")
    prompt = (
        "Analyze the attached image carefully to answer the user's request.\n"
        f"User request: {user_prompt or 'Describe and extract all key details from this image.'}\n"
        "Provide a clear, accurate response."
    )
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type or "image/png", "data": b64}},
            ],
        }],
        "generationConfig": {"maxOutputTokens": 1024, "temperature": 0.2},
    }
    model = "gemini-3.5-flash-lite"
    r = requests.post(
        f"{BASE_URLS['gemini']}/models/{model}:generateContent",
        headers={"x-goog-api-key": KEYS["gemini"] or ""},
        json=payload,
        timeout=90,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Vision analysis failed ({r.status_code}): {r.text[:200]}")
    d = r.json()
    parts = (d.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    usage = d.get("usageMetadata", {})
    t_in = usage.get("promptTokenCount", 0)
    t_out = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    p_in, p_out = PRICES["verifier"]
    cost = (t_in * p_in + t_out * p_out) / 1_000_000
    return {
        "step": "vision_encoder",
        "model": model,
        "provider": "gemini",
        "text": text,
        "latency_ms": round((time.perf_counter() - start) * 1000),
        "tokens_in": t_in,
        "tokens_out": t_out,
        "cost_usd": cost,
    }