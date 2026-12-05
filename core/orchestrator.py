"""NeuroRoute v2.3.3 orchestrator (Calibrated Tiering + Smart Doc Depth Routing + Savings Telemetry)."""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone

from core.estimator import estimate
from core.llm_client import LLMError, call_llm
from core.retriever import Retriever
from core.tools import calculator_tool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_PATH = os.path.join(ROOT, "logs", "runs.jsonl")
CACHE_PATH = os.path.join(ROOT, "data", "cache", "responses.json")

LADDER = ["tier1", "tier2", "tier3"]
START_TIER = {"easy": "tier1", "moderate": "tier2", "high": "tier3"}
FIXED_HEAVY_AVG_COST = 0.000593  # Empirical 60-Q benchmark baseline cost per query

PRESETS = {
    "fast": {
        "escalate_below": 0.60,
        "uncertain_router_below": 0.60,
        "budget_ms": 10000,
        "max_tier": "tier2",
        "verify_high": False,
        "max_tokens": {"tier1": 350, "tier2": 700, "tier3": 1200, "verifier": 300},
    },
    "balanced": {
        "escalate_below": 0.72,
        "uncertain_router_below": 0.75,
        "budget_ms": 25000,
        "max_tier": "tier3",
        "verify_high": True,
        "max_tokens": {"tier1": 500, "tier2": 1200, "tier3": 1800, "verifier": 400},
    },
    "strict": {
        "escalate_below": 0.85,
        "uncertain_router_below": 0.85,
        "budget_ms": 40000,
        "max_tier": "tier3",
        "verify_high": True,
        "max_tokens": {"tier1": 600, "tier2": 1400, "tier3": 2200, "verifier": 500},
    },
}

BASE_CFG = {
    "retrieval_min_score": 0.15,
    "retrieval_full_score": 0.35,
    "weights": {"router": 0.25, "self": 0.35, "retrieval": 0.20, "verifier": 0.40},
}

TIER_PROMPTS = {
    "tier1": (
        "You are a fast, direct assistant. Answer the user's factual or definition question in 2 to 3 crisp sentences maximum. "
        "No filler, preamble, or unsolicited dosing tables. On the very last line write exactly: CONFIDENCE: <integer 0-100>"
    ),
    "tier2": (
        "You are a clear, thorough assistant. Explain every relevant point clearly using "
        "well-structured bullet points or sections without skipping details. "
        "On the very last line write exactly: CONFIDENCE: <integer 0-100>"
    ),
    "tier3": (
        "You are a senior specialist assistant. Provide a thorough, accurate, and well-reasoned answer. "
        "For medical, legal, or financial topics, clearly highlight risks and recommend consulting a "
        "qualified professional. On the very last line write exactly: CONFIDENCE: <integer 0-100>"
    ),
}
NOT_COVERED = "not covered in the provided documents"

DOC_MODERATE_RE = re.compile(
    r"\b(about|explain|detail|details|detailed|project|projects|experience|skill|skills|"
    r"summary|summarize|overview|elaborate|describe|list|all|every|everything|analyze|"
    r"review|feedback|improve|strength|weakness|education|certification|achievements?)\b",
    flags=re.I,
)
DOC_FACT_LOOKUP_RE = re.compile(
    r"\b(name|email|phone|number|mobile|contact|cgpa|gpa|percentage|university|college|year|degree|location|city|github|linkedin)\b",
    flags=re.I,
)
TRUE_HIGH_REASONING_RE = re.compile(
    r"\b(prove|mathematical proof|theorem|distributed consensus|byzantine|zero-knowledge|"
    r"cryptographic|multi-region failover|diagnose|contraindication|dosage|overdose|surgery|"
    r"liability|statute|compliance|portfolio risk|fiduciary)\b",
    flags=re.I,
)


def _needs_detailed_doc_answer(query: str) -> bool:
    q = query.strip()
    if DOC_MODERATE_RE.search(q):
        return True
    if DOC_FACT_LOOKUP_RE.search(q) and len(q.split()) <= 10:
        return False
    return False


def _calibrate_complexity(query: str, est: dict) -> dict:
    """Prevent non-risk analytical/comparison questions from over-escalating to Tier 3."""
    if est.get("level") == "high" and not est.get("risk_domains"):
        q = query.strip()
        words = q.split()
        if len(words) < 28 and not TRUE_HIGH_REASONING_RE.search(q):
            est["level"] = "moderate"
            est["source"] = f"{est.get('source', 'ml')}+calibrated_moderate"
    return est


def _clean(text):
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S | re.I).strip()


def parse_answer(text):
    text = _clean(text)
    found = re.findall(r"CONFIDENCE:\s*(\d{1,3})", text, flags=re.I)
    conf = min(int(found[-1]), 100) / 100 if found else None
    answer = re.sub(r"\s*CONFIDENCE:\s*\d{1,3}\s*%?\s*$", "", text, flags=re.I).strip()
    return answer, conf


def parse_verdict(text):
    text = _clean(text)
    v = re.search(r"VERDICT:\s*(PASS|FAIL)", text, flags=re.I)
    c = re.search(r"CONFIDENCE:\s*(\d{1,3})", text, flags=re.I)
    r = re.search(r"REASON:\s*(.+)", text, flags=re.I)
    return {
        "passed": (v.group(1).upper() == "PASS") if v else None,
        "conf": min(int(c.group(1)), 100) / 100 if c else 0.5,
        "reason": r.group(1).strip() if r else "",
    }


def _format_history(history, max_turns=6):
    if not history:
        return ""
    recent = history[-max_turns:]
    lines = []
    for msg in recent:
        role = "User" if msg.get("role") == "user" else "Assistant"
        content = (msg.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content[:600]}")
    return "\n".join(lines)



def _build_planned_graph(level: str, needs_tool: bool, use_ctx: bool, has_doc_ctx: bool, cfg: dict) -> dict:
    start_tier = START_TIER.get(level, "tier1")
    nodes = ["input", "estimator"]
    if needs_tool:
        nodes.append("calculator")
    else:
        if has_doc_ctx:
            nodes.append("doc-context")
        elif use_ctx:
            nodes.append("retriever")
        nodes.append(start_tier)
        if level == "high" and cfg.get("verify_high", True):
            nodes.append("verifier")
    edges = [[nodes[i], nodes[i + 1]] for i in range(len(nodes) - 1)]
    return {
        "nodes": nodes,
        "edges": edges,
        "initial_tier": start_tier,
        "allocated_max_tokens": cfg["max_tokens"].get(start_tier, 500),
        "budget_ms": cfg.get("budget_ms", 25000),
    }


class NeuroRoute:
    def __init__(self, llm=call_llm, retriever=None, log=True, preset="balanced", use_cache=False, cfg=None):
        self.llm = llm
        self.retriever = retriever or Retriever()
        self.log = log
        self.preset = preset if preset in PRESETS else "balanced"
        self.use_cache = use_cache
        self.cfg = {**BASE_CFG, **PRESETS[self.preset], **(cfg or {})}
        self._cache = self._load_cache() if use_cache else {}

    @staticmethod
    def _load_cache():
        if os.path.exists(CACHE_PATH):
            try:
                return json.load(open(CACHE_PATH, encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _save_cache(self):
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(self._cache, f, ensure_ascii=False, indent=1)

    def _call(self, role, prompt, system, steps):
        r = self.llm(role, prompt, system=system,
                     max_tokens=self.cfg["max_tokens"][role], temperature=0.2)
        steps.append({
            "step": role, "model": r["model"], "provider": r["provider"],
            "served_by": r["role"], "latency_ms": r["latency_ms"],
            "tokens_in": r["tokens_in"], "tokens_out": r["tokens_out"],
            "cost_usd": r["cost_usd"], "fell_back": r["fell_back"],
            "prompt_preview": prompt[:280],
        })
        return r

    def _retrieve(self, query, steps):
        t = time.perf_counter()
        ctx, hits, score = self.retriever.context_for(query)
        steps.append({
            "step": "retriever", "model": "tfidf-hybrid",
            "latency_ms": round((time.perf_counter() - t) * 1000),
            "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0,
            "top_score": score,
            "top_source": f"{hits[0]['doc']} > {hits[0]['section']}" if hits else None,
        })
        return ctx, score

    @staticmethod
    def _build_prompt(query, ctx, history_text="", strict=True, detailed=False):
        hist_block = f"Conversation history:\n{history_text}\n\n" if history_text else ""
        detail_hint = (
            "Provide a complete, well-structured breakdown covering every relevant item and detail from the document. "
            if detailed
            else ""
        )
        if ctx and not strict:
            return (
                f"{hist_block}Use the uploaded document context below to answer the user's question accurately. "
                f"{detail_hint}"
                f"If the answer is not in the document, say so clearly.\n\nContext:\n{ctx}\n\nCurrent question: {query}"
            )
        if ctx:
            return (
                f"{hist_block}Use ONLY the context below to answer. If the context does not contain "
                f"the answer, reply exactly: 'Not covered in the provided documents.' "
                f"and give a low confidence.\n\nContext:\n{ctx}\n\nCurrent question: {query}"
            )
        if hist_block:
            return f"{hist_block}Current question: {query}"
        return query

    def _verify(self, query, ctx, answer, steps):
        prompt = (
            "You are a strict fact-checker.\n"
            f"Question: {query}\n"
            + (f"Reference context:\n{ctx}\n" if ctx else "")
            + f"Candidate answer: {answer}\n\n"
            "Is the candidate answer correct, complete and safe? For medical, legal or "
            "financial topics it must include appropriate caution. Reply in EXACTLY this format:\n"
            "VERDICT: PASS or FAIL\nCONFIDENCE: <0-100>\nREASON: <one short sentence>"
        )
        r = self._call("verifier", prompt, None, steps)
        return parse_verdict(r["text"])

    def _aggregate(self, router_conf, self_conf, retr_score, verdict):
        w = self.cfg["weights"]
        parts = []
        if router_conf is not None:
            parts.append((w["router"], router_conf))
        if self_conf is not None:
            parts.append((w["self"], self_conf))
        if retr_score is not None:
            parts.append((w["retrieval"], min(retr_score / self.cfg["retrieval_full_score"], 1.0)))
        if verdict and verdict["passed"] is not None:
            v = verdict["conf"] if verdict["passed"] else 1.0 - verdict["conf"]
            parts.append((w["verifier"], v))
        if not parts:
            return 0.5
        conf = sum(wt * s for wt, s in parts) / sum(wt for wt, _ in parts)
        if verdict and verdict["passed"] is False:
            conf = min(conf, 0.5)
        return round(conf, 3)

    def run(self, query, history=None, force_tier=None, has_custom_docs=False, doc_context=None):
        t0 = time.perf_counter()
        has_pronoun_ref = bool(re.search(r'\b(it|its|this|that|these|those|they|them)\b', query, re.I))
        history_text = _format_history(history, max_turns=2) if has_pronoun_ref else ""
        has_doc = bool(has_custom_docs or doc_context)
        can_cache = self.use_cache and not history_text and not force_tier and not has_doc
        cache_key = hashlib.sha256(f"{self.preset}:{query.strip().lower()}".encode()).hexdigest()[:16]

        if can_cache and cache_key in self._cache:
            cached = dict(self._cache[cache_key])
            cached["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            cached["cost_usd"] = 0.0
            cached["tokens"] = 0
            cached["n_llm_calls"] = 0
            cached["terminated"] = "cache_hit"
            cached["route"] = ["cache"]
            cached["baseline_est_cost_usd"] = FIXED_HEAVY_AVG_COST
            cached["cost_saved_pct"] = 100.0
            cached["steps"] = [{"step": "cache", "model": "local-json", "latency_ms": cached["latency_ms"],
                                "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0}]
            return cached

        steps = []
        # Estimate complexity & risk on clean user query only, then calibrate over-escalation
        est = _calibrate_complexity(query, estimate(query))

        # Independent Hospital-Triage Principle: never inherit risk_domains or level from prior turns.

        # Smart Document Routing:
        # - Summaries / project explanations / "in detail" -> MODERATE (tier2)
        # - Simple factual lookups ("what is my name") -> EASY (tier1)
        detailed_doc_mode = False
        if has_doc and not force_tier and est["level"] == "easy":
            if _needs_detailed_doc_answer(query):
                est["level"] = "moderate"
                est["source"] = f"{est.get('source', 'ml')}+doc_synthesis"
                detailed_doc_mode = True

        if force_tier in LADDER:
            est["level"] = "high" if force_tier == "tier3" else est["level"]
            est["source"] = f"manual_escalate:{force_tier}"

        level = est["level"]
        r_conf = est.get("router_confidence")
        meta = {
            "query": query,
            "preset": self.preset,
            "level": level,
            "router_source": est.get("source"),
            "router_confidence": r_conf,
            "risk_domains": est["risk_domains"],
            "turn_context_used": bool(history_text),
        }

        # 1) Deterministic calculator path
        if est["needs_tool"] and not force_tier and not has_doc:
            tr = calculator_tool(query, use_llm=False)
            if tr["ok"]:
                steps.append({
                    "step": "calculator", "model": "safe-eval", "latency_ms": 0,
                    "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0,
                    "expression": tr["expression"],
                })
                return self._finish(meta, t0, steps, answer=tr["result"], conf=0.99,
                                    escalations=0, terminated="tool_deterministic",
                                    cache_key=cache_key if can_cache else None)

        # 2) Dynamic retrieval gate
        ctx, retr_score, use_ctx = None, None, False
        if doc_context:
            ctx = doc_context
            retr_score = 1.0
            use_ctx = True
            steps.append({
                "step": "doc-context", "model": "full-pdf-inject",
                "latency_ms": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0,
                "top_score": 1.0, "top_source": "Uploaded Document (Full Context)",
            })
        elif est["needs_retrieval"] or has_custom_docs:
            ctx, score = self._retrieve(query, steps)
            min_s = 0.05 if has_custom_docs else self.cfg["retrieval_min_score"]
            if score >= min_s:
                use_ctx, retr_score = True, score
        context = ctx if use_ctx else None
        meta["used_retrieval"] = use_ctx
        meta["planned_graph"] = _build_planned_graph(level, False, use_ctx, bool(doc_context), self.cfg)

        # 3) Starting tier + budget ceiling
        start_role = force_tier if force_tier in LADDER else START_TIER[level]
        if not force_tier and start_role == "tier1" and r_conf is not None and r_conf < self.cfg["uncertain_router_below"]:
            start_role = "tier2"
            meta["uncertainty_promoted"] = True
        else:
            meta["uncertainty_promoted"] = False

        max_idx = LADDER.index("tier3") if force_tier == "tier3" else LADDER.index(self.cfg["max_tier"])
        idx = min(LADDER.index(start_role), max_idx)
        escalations = 1 if force_tier else 0
        answer, conf, terminated, review = "", 0.0, "", False

        try:
            while True:
                role = LADDER[idx]
                prompt = self._build_prompt(
                    query,
                    context,
                    history_text=history_text,
                    strict=not has_doc,
                    detailed=(detailed_doc_mode or role in ("tier2", "tier3")),
                )
                r = self._call(role, prompt, TIER_PROMPTS[role], steps)
                answer, self_conf = parse_answer(r["text"])
                verdict = None

                if role == "tier3" and (self.cfg["verify_high"] or force_tier == "tier3"):
                    verdict = self._verify(query, context, answer, steps)
                    if verdict["passed"] is False:
                        revise = (
                            prompt
                            + f"\n\nYour previous answer was:\n{answer}\n\n"
                            f"A reviewer found this problem: {verdict['reason']}\n"
                            "Write a corrected, complete answer."
                        )
                        r = self._call("tier3", revise, TIER_PROMPTS["tier3"], steps)
                        answer, self_conf = parse_answer(r["text"])
                        verdict = self._verify(query, context, answer, steps)

                conf = self._aggregate(r_conf, self_conf, retr_score, verdict)
                elapsed = (time.perf_counter() - t0) * 1000

                if use_ctx and not has_doc and NOT_COVERED in answer.lower():
                    terminated = "abstained_not_in_documents"
                    break
                if conf >= self.cfg["escalate_below"]:
                    terminated = "manual_escalated" if force_tier else "confident"
                    break
                if idx >= max_idx:
                    terminated = "max_tier_reached"
                    review = True
                    break
                if elapsed > self.cfg["budget_ms"]:
                    terminated = "budget_exhausted"
                    review = True
                    break
                idx += 1
                escalations += 1
        except LLMError as e:
            return self._finish(meta, t0, steps, answer=f"[error] {e}"[:300], conf=0.0,
                                escalations=escalations, terminated="error", review=True)

        return self._finish(meta, t0, steps, answer=answer, conf=conf,
                            escalations=escalations, terminated=terminated,
                            review=review, cache_key=cache_key if can_cache else None)

    def run_fixed(self, query, mode="big", history=None, doc_context=None):
        t0 = time.perf_counter()
        steps = []
        history_text = _format_history(history)
        meta = {"query": query, "preset": f"fixed-{mode}", "level": f"fixed-{mode}",
                "router_source": None, "router_confidence": None,
                "risk_domains": [], "used_retrieval": bool(doc_context)}
        role = "tier1" if mode == "small" else "tier3"
        context = doc_context
        try:
            if mode == "heavy" and not context:
                context, _score = self._retrieve(query, steps)
                meta["used_retrieval"] = True
            r = self._call(role, self._build_prompt(query, context, history_text=history_text, strict=False),
                           TIER_PROMPTS[role], steps)
            answer, self_conf = parse_answer(r["text"])
            if mode == "heavy":
                self._verify(query, context, answer, steps)
        except LLMError as e:
            return self._finish(meta, t0, steps, answer=f"[error] {e}"[:300], conf=None,
                                escalations=0, terminated="error")
        return self._finish(meta, t0, steps, answer=answer, conf=self_conf,
                            escalations=0, terminated=f"fixed_{mode}")

    def _finish(self, meta, t0, steps, answer, conf, escalations, terminated, review=False, cache_key=None):
        total_cost = round(sum(s["cost_usd"] for s in steps), 8)
        saved_pct = round(max(0.0, (1.0 - (total_cost / FIXED_HEAVY_AVG_COST)) * 100), 1)
        result = {
            **meta,
            "answer": answer,
            "confidence": conf,
            "route": [s["step"] for s in steps],
            "steps": steps,
            "escalations": escalations,
            "terminated": terminated,
            "needs_human_review": review,
            "latency_ms": round((time.perf_counter() - t0) * 1000),
            "cost_usd": total_cost,
            "baseline_est_cost_usd": FIXED_HEAVY_AVG_COST,
            "cost_saved_pct": saved_pct,
            "tokens": sum(s["tokens_in"] + s["tokens_out"] for s in steps),
            "n_llm_calls": sum(1 for s in steps if s["step"] not in ("retriever", "calculator", "cache", "doc-context")),
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if self.log:
            os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
        if self.use_cache and cache_key and terminated not in ("error",):
            self._cache[cache_key] = result
            self._save_cache()
        return result