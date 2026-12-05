from core.retriever import Retriever
from core.tools import calculator_tool

print("=== RETRIEVER ===")
ret = Retriever()
print(f"Loaded {len(ret.chunks)} chunks from {len({c['doc'] for c in ret.chunks})} documents\n")

# (question, expected doc, expected section keyword)
CASES = [
    ("What is the procedure for reporting a security incident as per the policy?", "it_security_policy", "incident"),
    ("According to the company handbook, how many days of comp-off are employees entitled to?", "employee_handbook", "comp-off"),
    ("How many days of paternity leave are employees entitled to?", "leave_policy", "paternity"),
    ("What is the maximum claim amount in the travel policy?", "travel_policy", "claim"),
    ("What is the procedure for returning a defective product as per the policy?", "refund_policy", "defective"),
    ("Does the code of conduct say anything about gifts from clients?", "code_of_conduct", "gifts"),
    ("What is the procedure for onboarding a new vendor as per the policy?", "procurement_guideline", "vendor"),
    ("What is the procedure for updating bank details in payroll as per the policy?", "employee_handbook", "bank"),
    ("According to the code of conduct, who must approve a client refund?", "code_of_conduct", "approvals"),
    ("What does the employee handbook say about the deadline for submitting expenses?", "employee_handbook", "expense"),
]
hits_ok = 0
for q, doc, kw in CASES:
    top = ret.search(q, k=3)
    ok = any(h["doc"] == doc and kw in h["section"].lower() for h in top[:1])
    in3 = any(h["doc"] == doc and kw in h["section"].lower() for h in top)
    hits_ok += ok
    print(f"[{'TOP1' if ok else ('TOP3' if in3 else 'MISS')}] score={top[0]['score']:<5} -> "
          f"{top[0]['doc']} > {top[0]['section']} | {q[:60]}")
print(f"\nTop-1 correct: {hits_ok}/{len(CASES)}")

print("\nOut-of-handbook questions (scores should be LOW):")
for q in ["Who discovered penicillin?", "Explain how a neural network learns.",
          "What is the capital of Japan?", "Does the leave policy say anything about dress code?"]:
    top = ret.search(q, k=1)[0]
    print(f"score={top['score']:<5} -> {top['doc']} > {top['section']} | {q}")

print("\n=== CALCULATOR (rule path only) ===")
for q in ["What is 17 * 23?", "What is 256 * 4?", "Calculate 35% of 5406 and then add 88.",
          "What is 100 divided by 4?", "What is half of 840?", "What is 45 + 78?",
          "What is the square root of 144?", "Convert 5 kilometers to meters."]:
    r = calculator_tool(q, use_llm=False)
    print(f"{r['ok']!s:5} {str(r['expression']):28} = {r['result']} | {q}")