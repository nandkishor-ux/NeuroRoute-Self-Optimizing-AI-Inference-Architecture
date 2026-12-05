from core.orchestrator import NeuroRoute

QUERIES = [
    "Who discovered penicillin?",
    "Calculate 35% of 5406 and then add 88.",
    "According to the travel policy, what is the maximum hotel claim per night in metro cities?",
    "Explain the difference between processes and threads.",
    "Can I take ibuprofen and paracetamol together for a fever in a 4 year old child?",
    "According to the leave policy, how many days of paternity leave do employees get?",
]

nr = NeuroRoute()
tot = {"nr_ms": 0, "nr_cost": 0.0, "fx_ms": 0, "fx_cost": 0.0}

for q in QUERIES:
    print("=" * 100)
    print("QUERY:", q)
    a = nr.run(q)
    b = nr.run_fixed(q, "big")
    tot["nr_ms"] += a["latency_ms"]; tot["nr_cost"] += a["cost_usd"]
    tot["fx_ms"] += b["latency_ms"]; tot["fx_cost"] += b["cost_usd"]

    print(f"\nNeuroRoute  level={a['level']} (router conf {a['router_confidence']}) "
          f"risk={a['risk_domains']}")
    print(f"  route      : {' -> '.join(a['route'])}")
    print(f"  confidence : {a['confidence']} | escalations: {a['escalations']} | "
          f"stopped because: {a['terminated']} | human review: {a['needs_human_review']}")
    print(f"  latency    : {a['latency_ms']} ms | est. cost: ${a['cost_usd']:.6f} | "
          f"LLM calls: {a['n_llm_calls']}")
    print(f"  answer     : {a['answer'][:300]!r}")
    print(f"Fixed big model (tier3 for everything)")
    print(f"  latency    : {b['latency_ms']} ms | est. cost: ${b['cost_usd']:.6f}")
    print(f"  answer     : {b['answer'][:300]!r}")

print("=" * 100)
print(f"TOTAL  NeuroRoute: {tot['nr_ms']} ms, ${tot['nr_cost']:.6f}   |   "
      f"Fixed big: {tot['fx_ms']} ms, ${tot['fx_cost']:.6f}")
print("Per-request logs saved to logs/runs.jsonl")