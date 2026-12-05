"""Reads results/bench_*.jsonl and prints + saves a comparison summary."""
import json
import os
from collections import Counter, defaultdict

import numpy as np

NAMES = {"neuroroute": "NeuroRoute (adaptive)", "small": "Fixed small (tier1 always)",
         "big": "Fixed big (tier3 always)", "heavy": "Fixed heavy (RAG + tier3 + verifier always)"}
ORDER = ["neuroroute", "small", "big", "heavy"]


def saved(a, b):
    """percent of b that a saves (positive = a is cheaper/faster); n/a if b is zero"""
    return f"{100 * (1 - a / b):+.1f}%" if b else "n/a"


def load(system):
    path = f"results/bench_{system}.jsonl"
    if not os.path.exists(path):
        return {}
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return {r["id"]: r for r in rows}


data = {s: load(s) for s in ORDER}
data = {s: d for s, d in data.items() if d}
if not data:
    raise SystemExit("No results found. Run run_benchmark.py first.")

common = set.intersection(*[set(d) for d in data.values()])
print(f"Systems found: {list(data)} | questions completed by ALL systems: {len(common)}")
if len(common) < 10:
    print("(Too few common questions for a fair comparison; run the missing systems again.)")
ids = sorted(common)

summary = {}
for s, d in data.items():
    rows = [d[i] for i in ids]
    lat = np.array([r["latency_ms"] for r in rows], dtype=float)
    cost = np.array([r["cost_usd"] for r in rows], dtype=float)
    correct = sum(r["correct"] for r in rows)
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r["correct"])
    summary[s] = {
        "n": len(rows),
        "accuracy": correct / len(rows),
        "accuracy_by_type": {t: float(np.mean(v)) for t, v in by_type.items()},
        "avg_latency_ms": float(lat.mean()),
        "median_latency_ms": float(np.median(lat)),
        "p95_latency_ms": float(np.percentile(lat, 95)),
        "total_cost_usd": float(cost.sum()),
        "avg_cost_usd": float(cost.mean()),
        "cost_per_correct_usd": float(cost.sum() / correct) if correct else None,
        "avg_tokens": float(np.mean([r["tokens"] for r in rows])),
        "avg_llm_calls": float(np.mean([r["n_llm_calls"] for r in rows])),
    }

print("\n================ OVERALL (same questions for every system) ================")
for s in data:
    m = summary[s]
    print(f"\n{NAMES[s]}")
    print(f"  accuracy        : {m['accuracy']*100:.1f}%  ({int(round(m['accuracy']*m['n']))}/{m['n']})")
    print(f"  latency         : avg {m['avg_latency_ms']:.0f} ms | median {m['median_latency_ms']:.0f} ms | p95 {m['p95_latency_ms']:.0f} ms")
    print(f"  est. cost       : total ${m['total_cost_usd']:.5f} | avg ${m['avg_cost_usd']:.6f} | per correct answer "
          f"${m['cost_per_correct_usd'] if m['cost_per_correct_usd'] is None else round(m['cost_per_correct_usd'], 6)}")
    print(f"  avg tokens/query: {m['avg_tokens']:.0f} | avg LLM calls/query: {m['avg_llm_calls']:.2f}")

print("\n================ ACCURACY BY QUESTION TYPE ================")
types = sorted({t for s in data for t in summary[s]["accuracy_by_type"]})
for t in types:
    parts = [f"{s}: {summary[s]['accuracy_by_type'].get(t, float('nan'))*100:.0f}%" for s in data]
    print(f"  {t:12} " + " | ".join(parts))

if "neuroroute" in data:
    nr = summary["neuroroute"]
    print("\n================ NEUROROUTE vs FIXED PIPELINES ================")
    for base in ("big", "heavy", "small"):
        if base not in data:
            continue
        b = summary[base]
        print(f"vs {NAMES[base]}:")
        print(f"  accuracy {100*(nr['accuracy']-b['accuracy']):+.1f} points | "
              f"cost {saved(nr['total_cost_usd'], b['total_cost_usd'])} saved | "
              f"avg latency {saved(nr['avg_latency_ms'], b['avg_latency_ms'])} faster | "
              f"tokens {saved(nr['avg_tokens'], b['avg_tokens'])} fewer")

    rows = [data["neuroroute"][i] for i in ids]
    print("\n================ NEUROROUTE BEHAVIOUR ================")
    print("  router levels      :", dict(Counter(r["level"] for r in rows)))
    print("  routes used        :", dict(Counter(" > ".join(r["route"]) for r in rows).most_common(8)))
    print("  stop reasons       :", dict(Counter(r["terminated"] for r in rows)))
    print(f"  escalations        : {sum(r['escalations'] for r in rows)} in {sum(1 for r in rows if r['escalations'])} queries")
    print(f"  flagged for review : {sum(r['needs_human_review'] for r in rows)}")
    c_ok = [r["confidence"] for r in rows if r["correct"] and r["confidence"] is not None]
    c_bad = [r["confidence"] for r in rows if not r["correct"] and r["confidence"] is not None]
    if c_ok:
        print(f"  mean confidence    : correct answers {np.mean(c_ok):.3f} | wrong answers "
              f"{(np.mean(c_bad) if c_bad else float('nan')):.3f}  (n wrong = {len(c_bad)})")
    print("  wrong answers      :")
    for r in rows:
        if not r["correct"]:
            print(f"    {r['id']} [{r['type']}] level={r['level']} conf={r['confidence']} :: {r['answer'][:110]!r}")

os.makedirs("results", exist_ok=True)
with open("results/summary.json", "w", encoding="utf-8") as f:
    json.dump({"common_questions": len(ids), "systems": summary}, f, indent=1)
print("\nSaved results/summary.json")