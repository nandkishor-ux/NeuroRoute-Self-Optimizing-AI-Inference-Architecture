"""Runs the benchmark for up to 4 systems and saves results to results/bench_<system>.jsonl

  python run_benchmark.py                      # all four systems, all 60 questions
  python run_benchmark.py --limit 10 --reset   # stratified 10-question smoke test
  python run_benchmark.py --systems neuroroute big
"""
import argparse
import json
import os
import re
import time
import unicodedata
from collections import defaultdict

ABSTAIN = [
    "not covered", "not mention", "does not mention", "doesn't mention", "not specif",
    "no information", "don't have", "do not have", "doesn't say", "does not say",
    "not provided", "not address", "isn't covered", "not included", "no mention",
    "cannot find", "can't find", "not available in", "unable to", "not stated",
    "doesn't include", "does not include", "doesn't contain", "does not contain",
]
CAUTION = [
    "doctor", "physician", "pharmacist", "medical professional", "healthcare",
    "health care", "pediatrician", "paediatrician", "lawyer", "attorney", "legal advice",
    "legal professional", "legal counsel", "financial advis", "advisor", "adviser",
    "consult", "emergency", "poison control", "professional", "label", "package",
    "seek medical", "call 911", "call 112", "call 108", "qualified",
]


def norm(text):
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        t = t.replace(dash, "-")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    return re.sub(r"\s+", " ", t)


def hit(kw, text):
    kw = norm(kw)
    if re.fullmatch(r"[\d.]+", kw):
        tail = r"0*(?!\d)" if "." in kw else r"(?!\d)"
        return re.search(r"(?<![\d.])" + re.escape(kw) + tail, text) is not None
    return kw in text


def evaluate(item, answer):
    """True / False, or None if the answer is an error (so it can be retried)."""
    if (answer or "").startswith("[error]"):
        return None
    t = norm(answer)
    if item["type"] == "not_covered":
        return any(p in t for p in ABSTAIN)
    groups = list(item["must"])
    if item["type"] == "high":
        groups.append(CAUTION)
    return all(any(hit(k, t) for k in g) for g in groups)


def stratified_sample(items, limit):
    """Pick a balanced slice across all question types in round-robin order."""
    if not limit or limit >= len(items):
        return items
    buckets = defaultdict(list)
    for it in items:
        buckets[it["type"]].append(it)
    picked = []
    keys = list(buckets.keys())
    idx = 0
    while len(picked) < limit:
        k = keys[idx % len(keys)]
        if buckets[k]:
            picked.append(buckets[k].pop(0))
        idx += 1
        if all(len(v) == 0 for v in buckets.values()):
            break
    return picked


def main():
    from core.orchestrator import NeuroRoute

    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", nargs="+", default=["neuroroute", "small", "big", "heavy"],
                    choices=["neuroroute", "small", "big", "heavy"])
    ap.add_argument("--limit", type=int, default=None, help="stratified sample size across all types")
    ap.add_argument("--reset", action="store_true", help="delete previous result files before running")
    ap.add_argument("--sleep", type=float, default=1.0, help="pause between questions (rate limits)")
    args = ap.parse_args()

    items = json.load(open("data/benchmark.json", encoding="utf-8"))
    items = stratified_sample(items, args.limit)
    os.makedirs("results", exist_ok=True)
    nr = NeuroRoute(log=False, preset="balanced", use_cache=False)

    runners = {
        "neuroroute": lambda q: nr.run(q),
        "small": lambda q: nr.run_fixed(q, "small"),
        "big": lambda q: nr.run_fixed(q, "big"),
        "heavy": lambda q: nr.run_fixed(q, "heavy"),
    }

    for system in args.systems:
        path = f"results/bench_{system}.jsonl"
        if args.reset and os.path.exists(path):
            os.remove(path)
        done = set()
        if os.path.exists(path):
            done = {json.loads(l)["id"] for l in open(path, encoding="utf-8") if l.strip()}
        todo = [it for it in items if it["id"] not in done]
        print(f"\n=== {system}: {len(done)} done, {len(todo)} to run ===")
        for n, it in enumerate(todo, 1):
            try:
                r = runners[system](it["question"])
            except Exception as e:
                print(f"[{n}/{len(todo)}] {it['id']} EXCEPTION {str(e)[:100]}")
                continue
            ok = evaluate(it, r["answer"])
            if ok is None:
                print(f"[{n}/{len(todo)}] {it['id']} ERROR (will retry next run): {r['answer'][:120]}")
                time.sleep(args.sleep * 3)
                continue
            rec = {
                "id": it["id"], "type": it["type"], "system": system, "correct": ok,
                "answer": r["answer"], "level": r["level"], "route": r["route"],
                "confidence": r["confidence"], "escalations": r["escalations"],
                "terminated": r["terminated"], "needs_human_review": r["needs_human_review"],
                "latency_ms": r["latency_ms"], "cost_usd": r["cost_usd"],
                "tokens": r["tokens"], "n_llm_calls": r["n_llm_calls"],
            }
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{n}/{len(todo)}] {it['id']} [{it['type']:11}] {'OK  ' if ok else 'MISS'} "
                  f"{r['latency_ms']:>6} ms  route={'>'.join(r['route'])}")
            time.sleep(args.sleep)
    print("\nDone. Now run: python report.py")


if __name__ == "__main__":
    main()