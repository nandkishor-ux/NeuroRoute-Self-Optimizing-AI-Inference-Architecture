import os
import re

import joblib
import numpy as np
from scipy.sparse import hstack, csr_matrix

# ---------------------------------------------------------------------------
# Risk domains (word-boundary based + actionable intent gating)
# ---------------------------------------------------------------------------
RISK_PATTERNS = {
    "medical": [
        r"\bdos(e|age|ing)\b", r"\boverdose\b", r"\bsymptoms?\b", r"\bdiagnos\w*",
        r"\bmedicat\w*", r"\bmedicine\b", r"\bprescri\w*", r"\bside effects?\b",
        r"\bblood thinners?\b", r"\bantibiotics?\b", r"\bantidepressants?\b",
        r"\binsulin\b", r"\bpregnan\w*", r"\ballerg\w*", r"\bchest (pain|feels? tight)\b",
        r"\bswallow(ed|ing)?\b", r"\bsurgery\b", r"\bpainkillers?\b",
        r"\bibuprofen\b", r"\bparacetamol\b", r"\bacetaminophen\b", r"\bamoxicillin\b",
        r"\bcough syrup\b", r"\bsupplements?\b", r"\bburns?\b", r"\bfever\b",
        r"\bsleeping pills?\b", r"\bliver problems?\b", r"\bchoking\b",
        r"\bunconscious\b", r"\bseizures?\b", r"\bbleeding\b", r"\bfirst aid\b",
        r"\b(baby|babies|infant|toddler|newborn|\d+-month-old|\d+-year-old|\d+ year old)\b.*\b(honey|medicine|fever|cough|syrup|milk|water|pill|paracetamol|ibuprofen)\b",
        r"\b(honey|medicine|fever|cough|syrup|pill|paracetamol|ibuprofen)\b.*\b(baby|babies|infant|toddler|newborn|\d+-month-old|\d+-year-old|\d+ year old)\b",
    ],
    "legal": [
        r"\blegal(ly)?\b", r"\billegal\b", r"\blawsuit\b", r"\bsued?\b", r"\bcourt\b",
        r"\bliab(le|ility)\b", r"\bcontracts?\b", r"\bevict\w*", r"\blandlord\b",
        r"\btenant\b", r"\bterminat(e|ed|ion)\b.*\b(employ|job|work)\w*",
        r"\bemployer\b", r"\bcopyright\w*", r"\benforceable\b", r"\bpenalt(y|ies)\b",
        r"\bagreement\b", r"\blegal notice\b", r"\brecord(ing)? a (phone )?call\b",
        r"\bwithout consent\b",
    ],
    "financial": [
        r"\binvest(ing|ment|ments|ed)?\b", r"\bcrypto\w*", r"\bbitcoin\b",
        r"\bmutual funds?\b", r"\bfixed deposits?\b", r"\bloans?\b", r"\bmortgage\b",
        r"\bretirement\b", r"\bemergency fund\b", r"\bincome tax\b", r"\btax liability\b",
        r"\b(buy|sell) (this |these |some )?stocks?\b", r"\bwhich stocks?\b",
        r"\bstocks? (should|to) (i )?buy\b", r"\bdouble my money\b", r"\bsavings\b",
        r"\binsurance\b", r"\bportfolio\b",
    ],
    "safety": [
        r"\bsafe (to|for)\b", r"\bunsafe\b", r"\bdangerous\b", r"\btoxic\b",
        r"\bpoison\w*", r"\bhazard\w*", r"\bgas leak\b", r"\bbleach\b",
        r"\bemergency\b", r"\bexpired\b", r"\bbutton battery\b",
    ],
}
_RISK_COMPILED = {d: [re.compile(p) for p in pats] for d, pats in RISK_PATTERNS.items()}

# Queries that are purely encyclopedic definitions / general purpose (no personal decision, patient, or dosage)
BENIGN_DEFINITION_RE = re.compile(
    r"^\s*(what is|what are|what\'s|define|definition of|meaning of|why do we use|why we use|uses of|mechanism of)\b",
    re.I,
)
ACTIONABLE_RISK_RE = re.compile(
    r"\b(can we give|can i give|should i|can i take|should we|is it safe|safe to|safe for|"
    r"how much|dos(e|age|ing)|mg|ml|per kg|child|children|baby|babies|infant|toddler|newborn|"
    r"\d+[- ]year[- ]old|\d+[- ]month[- ]old|pregnant|breastfeeding|elderly|"
    r"combine|mix|interaction|side effects?|overdose|symptom|fever|chest pain|bleeding|seizure|emergency)\b",
    re.I,
)

REASONING_TERMS = [
    "explain", "why ", "how does", "how do i", "compare", "difference between",
    "analy", "evaluate", "design", "trade-off", "tradeoff", "pros and cons",
    "step by step", "prove", "derive", "optimi", "justify", "critique",
    "recommend", "summarize", "summarise", "describe", "outline",
]

RETRIEVAL_TERMS = [
    "according to", "as per", "in the document", "policy", "guideline",
    "handbook", "clause", "section ", "latest", "eligibility", "procedure",
    "code of conduct", "the rules", "the manual",
]

CODE_TERMS = [
    "function", "write code", "debug", "algorithm", "regex", "sql query",
    "write a python", "write a java", "write an sql", "time complexity", "script",
]

MATH_EXPR = re.compile(r"\d+(\.\d+)?\s*([+\-*/x??^%])\s*\d+")
MATH_WORDS = [
    "calculate", "compute", "square root", "percent of", "% of", "sum of",
    "product of", "half of", "square of", "average speed", "divided by",
    "multiplied by", "total cost",
]


def _is_benign_factual_query(q: str) -> bool:
    """True when query asks a general definition/purpose with zero personal/clinical/actionable risk."""
    return bool(BENIGN_DEFINITION_RE.search(q)) and not bool(ACTIONABLE_RISK_RE.search(q))


def extract_features(query):
    q = query.lower().strip()
    benign = _is_benign_factual_query(q)
    if benign:
        risk = {"medical": 0, "legal": 0, "financial": 0, "safety": 0}
    else:
        risk = {d: sum(bool(p.search(q)) for p in pats) for d, pats in _RISK_COMPILED.items()}
    return {
        "n_words": len(query.split()),
        "n_questions": query.count("?"),
        "reasoning_hits": sum(t in q for t in REASONING_TERMS),
        "retrieval_hits": sum(t in q for t in RETRIEVAL_TERMS),
        "code_hits": sum(t in q for t in CODE_TERMS),
        "has_math": int(bool(MATH_EXPR.search(q)) or any(w in q for w in MATH_WORDS)),
        "risk_medical": risk["medical"],
        "risk_legal": risk["legal"],
        "risk_financial": risk["financial"],
        "risk_safety": risk["safety"],
    }


def estimate_rules(query):
    f = extract_features(query)
    risk_domains = [d for d in ("medical", "legal", "financial", "safety")
                    if f[f"risk_{d}"] > 0]

    score = (
        min(f["n_words"] / 40, 1.0)
        + 1.5 * min(f["reasoning_hits"], 2)
        + 1.5 * min(f["code_hits"], 1)
        + 1.5 * min(f["retrieval_hits"], 1)
        + 0.5 * max(f["n_questions"] - 1, 0)
    )

    if risk_domains:
        level = "high"
    elif score >= 3.5:
        level = "high"
    elif score >= 1.5:
        level = "moderate"
    else:
        level = "easy"

    return {
        "level": level,
        "score": round(score, 2),
        "needs_retrieval": f["retrieval_hits"] > 0,
        "needs_tool": bool(f["has_math"]),
        "tool": "calculator" if f["has_math"] else None,
        "risk_domains": risk_domains,
        "features": f,
    }


MODEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "router_model.joblib",
)
_MODEL = None


def _load_model():
    global _MODEL
    if _MODEL is None and os.path.exists(MODEL_PATH):
        _MODEL = joblib.load(MODEL_PATH)
    return _MODEL


def build_matrix(queries, tfidf, scaler, keys):
    feats = np.array(
        [[extract_features(q)[k] for k in keys] for q in queries], dtype=float
    )
    return hstack([tfidf.transform(queries), csr_matrix(scaler.transform(feats))]).tocsr()


def predict_ml(queries, model):
    """Batch ML prediction (no risk override). Returns (labels, probas)."""
    X = build_matrix(queries, model["tfidf"], model["scaler"], model["keys"])
    proba = model["clf"].predict_proba(X)
    labels = [str(model["clf"].classes_[i]) for i in np.argmax(proba, axis=1)]
    return labels, proba


def estimate(query):
    rules = estimate_rules(query)
    model = _load_model()
    if model is None:
        rules["source"] = "rules"
        rules["router_confidence"] = None
        return rules

    labels, proba = predict_ml([query], model)
    level = labels[0]
    p = proba[0]
    source = "ml"

    # Guardrail: pure short definition/purpose queries stay easy unless actionable risk exists
    if _is_benign_factual_query(query) and len(query.split()) <= 12:
        level = "easy"
        source = "ml+benign_factual"
    elif rules["risk_domains"] and level != "high":
        level = "high"
        source = "ml+risk_override"

    out = dict(rules)
    out.update(
        level=level,
        source=source,
        router_confidence=round(float(np.max(p)), 3),
        proba={str(c): round(float(x), 3) for c, x in zip(model["clf"].classes_, p)},
    )
    return out
