import hashlib
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.multimodal import analyze_image, transcribe_audio
from core.orchestrator import LOG_PATH, PRESETS, NeuroRoute
from core.retriever import Retriever, extract_document_chunks

app = FastAPI(
    title="NeuroRoute Adaptive AI Inference API",
    description="SNH-AI-02: Self-Optimizing AI Inference Architecture",
    version="2.3.1",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory cache so follow-up turns in the same chat retain uploaded PDF text
SESSION_DOCS: Dict[str, Dict[str, str]] = {}


def _session_key_from_history(history: List[Dict[str, Any]]) -> str:
    if not history:
        return "default"
    first_turn = history[0]
    raw = f"{first_turn.get('role', '')}:{first_turn.get('content', '')[:120]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _extract_full_document_text(chunks: List[Any], max_chars: int = 14000) -> str:
    parts = []
    for ch in chunks:
        if isinstance(ch, dict):
            txt = ch.get("text") or ch.get("content") or ""
        else:
            txt = getattr(ch, "text", None) or getattr(ch, "content", None) or str(ch)
        txt = txt.strip()
        if txt:
            parts.append(txt)
    return "\n\n".join(parts)[:max_chars]


class RouteRequest(BaseModel):
    query: str
    preset: str = "balanced"
    use_cache: bool = True
    compare_fixed: bool = False
    fixed_mode: str = "big"
    force_tier: Optional[str] = None
    history: List[Dict[str, Any]] = []


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "NeuroRoute v2.3.1", "presets": list(PRESETS.keys())}


@app.post("/api/route")
def route_query(req: RouteRequest):
    q = req.query.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    effective_query = q
    has_doc = False

    # Check if this conversation previously uploaded a PDF/document
    skey = _session_key_from_history(req.history)
    saved_doc = SESSION_DOCS.get(skey)
    if saved_doc and saved_doc.get("text"):
        has_doc = True
        effective_query = (
            f"Full extracted text from uploaded document ({saved_doc['filename']}):\n"
            f"---\n{saved_doc['text']}\n---\n\n"
            f"Answer the user's question accurately using the full document above.\n"
            f"User question: {q}"
        )

    nr = NeuroRoute(log=True, preset=req.preset, use_cache=False if has_doc else req.use_cache)
    adaptive = nr.run(effective_query, history=req.history, force_tier=req.force_tier, has_custom_docs=has_doc)
    out = {"adaptive": adaptive, "baseline": None}
    if req.compare_fixed:
        out["baseline"] = nr.run_fixed(effective_query, mode=req.fixed_mode, history=req.history)
    return out


@app.post("/api/route/multimodal")
async def route_multimodal(
    query: str = Form(""),
    preset: str = Form("balanced"),
    history_json: str = Form("[]"),
    file: Optional[UploadFile] = File(None),
):
    t0 = time.perf_counter()
    pre_steps = []
    custom_chunks = []
    effective_query = query.strip()
    try:
        history = json.loads(history_json) if history_json else []
    except Exception:
        history = []

    if file is not None:
        raw = await file.read()
        ctype = (file.content_type or "").lower()
        fname = (file.filename or "").lower()

        if ctype.startswith("audio/") or fname.endswith((".wav", ".mp3", ".m4a", ".ogg", ".webm")):
            tr = transcribe_audio(raw, filename=file.filename or "audio.webm")
            pre_steps.append({k: v for k, v in tr.items() if k != "text"})
            effective_query = f"{effective_query} {tr['text']}".strip() if effective_query else tr["text"]
        elif ctype.startswith("image/") or fname.endswith((".png", ".jpg", ".jpeg", ".webp")):
            vis = analyze_image(raw, mime_type=ctype or "image/png", user_prompt=effective_query)
            pre_steps.append({k: v for k, v in vis.items() if k != "text"})
            effective_query = (
                f"Extracted visual context from uploaded image:\n{vis['text']}\n\n"
                f"User question: {effective_query or 'Summarize and verify the key findings from this image.'}"
            )
        elif fname.endswith((".pdf", ".txt", ".md")) or ctype in ("application/pdf", "text/plain", "text/markdown"):
            doc_name = file.filename or "document.pdf"
            custom_chunks = extract_document_chunks(raw, filename=doc_name)
            if not custom_chunks:
                raise HTTPException(status_code=400, detail="Could not extract readable text from document.")

            full_doc_text = _extract_full_document_text(custom_chunks, max_chars=14000)
            user_q = effective_query or f"Summarize the key points from {doc_name}."

            # Persist document text for follow-up turns in this chat session
            first_turn_preview = history[0] if history else {"role": "user", "content": user_q}
            skey = _session_key_from_history([first_turn_preview])
            SESSION_DOCS[skey] = {"filename": doc_name, "text": full_doc_text}

            effective_query = (
                f"Full extracted text from uploaded document ({doc_name}):\n"
                f"---\n{full_doc_text}\n---\n\n"
                f"Answer the user's question accurately using the complete document text above.\n"
                f"User question: {user_q}"
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ctype or fname}")

    if not effective_query:
        raise HTTPException(status_code=400, detail="Provide a text query, document, image, or audio.")

    retriever = Retriever(extra_chunks=custom_chunks) if custom_chunks else None
    nr = NeuroRoute(retriever=retriever, log=True, preset=preset, use_cache=False)
    res = nr.run(effective_query, history=history, has_custom_docs=bool(custom_chunks))

    if pre_steps:
        res["steps"] = pre_steps + res["steps"]
        res["route"] = [s["step"] for s in res["steps"]]
        res["cost_usd"] = round(sum(s["cost_usd"] for s in res["steps"]), 8)
        res["tokens"] = sum(s["tokens_in"] + s["tokens_out"] for s in res["steps"])
        res["latency_ms"] = round((time.perf_counter() - t0) * 1000)
        res["n_llm_calls"] = sum(1 for s in res["steps"] if s["step"] not in ("retriever", "calculator", "cache"))

    return {"adaptive": res}


@app.get("/api/benchmark")
def get_benchmark():
    summary_path = os.path.join(ROOT, "results", "summary.json")
    if not os.path.exists(summary_path):
        return {"available": False, "summary": None}
    with open(summary_path, encoding="utf-8") as f:
        return {"available": True, "summary": json.load(f)}


@app.get("/api/logs")
def get_logs(limit: int = 30):
    if not os.path.exists(LOG_PATH):
        return {"logs": []}
    with open(LOG_PATH, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return {"logs": rows[-limit:][::-1]}