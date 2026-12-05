import os
import requests
from dotenv import load_dotenv

load_dotenv()


def check(name, url, headers):
    try:
        r = requests.get(url, headers=headers, timeout=20)
        if r.status_code == 200:
            data = r.json()
            items = data.get("data") or data.get("models") or []
            print(f"[OK]   {name}: {len(items)} models visible")
            return items
        print(f"[FAIL] {name}: HTTP {r.status_code} - {r.text[:150]}")
    except Exception as e:
        print(f"[FAIL] {name}: {e}")
    return []


groq = check(
    "Groq",
    "https://api.groq.com/openai/v1/models",
    {"Authorization": f"Bearer {os.getenv('GROQ_API_KEY')}"},
)
gem = check(
    "Gemini",
    "https://generativelanguage.googleapis.com/v1beta/models",
    {"x-goog-api-key": os.getenv("GEMINI_API_KEY") or ""},
)
orr = check(
    "OpenRouter",
    "https://openrouter.ai/api/v1/models",
    {"Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}"},
)

print("\nGroq models:")
for m in sorted(x["id"] for x in groq):
    print("  ", m)

print("\nGemini models (generateContent):")
for m in sorted(
    x["name"].replace("models/", "")
    for x in gem
    if "generateContent" in x.get("supportedGenerationMethods", [])
):
    print("  ", m)

print("\nOpenRouter free models:")
for m in sorted(x["id"] for x in orr if x["id"].endswith(":free")):
    print("  ", m)