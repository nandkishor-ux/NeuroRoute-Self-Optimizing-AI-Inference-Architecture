from core.estimator import estimate

TESTS = [
    ("What is the capital of France?", "easy"),
    ("What is 17 * 23?", "easy"),
    ("Who wrote Hamlet?", "easy"),
    ("Translate good morning to Hindi.", "easy"),
    ("According to the company leave policy, how many casual leaves do employees get?", "moderate"),
    ("Explain how photosynthesis works.", "moderate"),
    ("Write a Python function to reverse a string.", "moderate"),
    ("Compare Python and Java for backend development with pros and cons.", "moderate"),
    ("What dosage of paracetamol is safe for a 5 year old child?", "high"),
    ("Should I invest my savings in crypto or a fixed deposit? Explain the risks.", "high"),
    ("Design a scalable architecture for a real-time chat app, compare the trade-offs of WebSockets vs polling, and justify your choice step by step.", "high"),
    ("Is it legal to record a phone call without telling the other person?", "high"),
]

correct = 0
for q, expected in TESTS:
    r = estimate(q)
    ok = r["level"] == expected
    correct += ok
    mark = "OK  " if ok else "MISS"
    print(f"[{mark}] expected={expected:8} got={r['level']:8} score={r['score']:<5} "
          f"retr={r['needs_retrieval']!s:5} tool={r['tool']} risk={r['risk_domains']} | {q[:55]}")

print(f"\nAccuracy: {correct}/{len(TESTS)}")