import ast
import operator
import re

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def safe_eval(expr):
    """Evaluate an arithmetic expression WITHOUT using eval() on arbitrary code."""
    def _ev(node):
        if isinstance(node, ast.Expression):
            return _ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = _ev(node.left), _ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 12:
                raise ValueError("exponent too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](_ev(node.operand))
        raise ValueError("unsupported expression")
    return _ev(ast.parse(expr, mode="eval"))


def _fmt(x):
    if isinstance(x, float):
        x = round(x, 6)
        if x == int(x):
            return str(int(x))
    return str(x)


def _rule_expression(query):
    """Turn simple arithmetic questions into an expression string, or return None."""
    q = query.lower().replace(",", "")
    q = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*of\s*(\d+(?:\.\d+)?)", r"(\1/100*\2)", q)
    q = re.sub(r"half of\s*(\d+(?:\.\d+)?)", r"(0.5*\1)", q)
    q = re.sub(r"square of\s*(\d+(?:\.\d+)?)", r"(\1**2)", q)
    q = re.sub(r"square root of\s*(\d+(?:\.\d+)?)", r"(\1**0.5)", q)
    for word, sym in [(r"multiplied by", "*"), (r"divided by", "/"), (r"\btimes\b", "*"),
                      (r"\bplus\b", "+"), (r"\badd\b", "+"), (r"\bminus\b", "-"),
                      (r"\bsubtract\b", "-"), (r"\bx\b", "*"), ("×", "*"), ("÷", "/"),
                      (r"\^", "**")]:
        q = re.sub(word, f" {sym} ", q)
    q = re.sub(r"\b(what|is|the|calculate|compute|and|then|please|of|equal|equals|result|"
               r"value|answer|find|tell|me|sum|product)\b", " ", q)
    q = re.sub(r"[?=]", " ", q)
    q = re.sub(r"(?<=\d)\.(?!\d)", " ", q)  # trailing full stop
    if re.search(r"[a-z]", q):
        return None
    expr = re.sub(r"\s+", " ", q).strip()
    if not re.search(r"\d", expr) or not re.search(r"[\+\-\*/]", expr):
        return None
    return expr


def calculator_tool(query, use_llm=True):
    """Returns {'ok', 'expression', 'result', 'method', 'cost_usd', 'latency_ms', 'model'}"""
    expr = _rule_expression(query)
    if expr:
        try:
            return {"ok": True, "expression": expr, "result": _fmt(safe_eval(expr)),
                    "method": "rules", "cost_usd": 0.0, "latency_ms": 0, "model": None}
        except Exception:
            pass
    if not use_llm:
        return {"ok": False, "expression": None, "result": None, "method": "none",
                "cost_usd": 0.0, "latency_ms": 0, "model": None}
    try:
        from core.llm_client import call_llm
        r = call_llm(
            "tier1",
            "Convert the question into ONE arithmetic expression using only numbers, "
            "+ - * / ** and parentheses. Reply with ONLY the expression, nothing else.\n\n"
            f"Question: {query}",
            max_tokens=200, temperature=0.0,
        )
        expr = r["text"].strip().strip("`").replace("^", "**").replace(",", "")
        return {"ok": True, "expression": expr, "result": _fmt(safe_eval(expr)),
                "method": "llm_expression", "cost_usd": r["cost_usd"],
                "latency_ms": r["latency_ms"], "model": r["model"]}
    except Exception as e:
        return {"ok": False, "expression": None, "result": None,
                "method": f"failed: {str(e)[:80]}", "cost_usd": 0.0,
                "latency_ms": 0, "model": None}