# NeuroRoute: Self-Optimizing AI Inference Architecture

**Submission for SpectoV National Hackathon, AI Track, Problem SNH-AI-02**

NeuroRoute is an adaptive inference engine. Instead of sending every query through one fixed model (`Input → Model → Output`), it designs a computational pathway for each query: which model runs, whether retrieval or a tool is needed, whether a second model should verify the answer, how much budget to spend, and when to stop. Each decision is made at run time, and every request is logged with its route, latency, token usage, estimated cost and confidence.

- Live frontend: https://neuro-route-self-optimizing-ai-inference-architectur-ocvmixij5.vercel.app
- Live backend API: https://nandkishor-ux-neuroroute-api.hf.space
- Repository: https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture

---

## The problem

A fixed pipeline wastes compute on easy questions and under-serves hard or risky ones. A greeting does not need a 120B-parameter model, while a medical dosage question deserves a stronger model and an independent check. The challenge asks for a system that decides its own pathway per input, estimates its own confidence, escalates automatically, tracks cost and latency, and shows a measurable improvement over a fixed pipeline.

## How it works

```mermaid
flowchart TD
    Q["User query"] --> E["Complexity estimator<br/>rules + TF-IDF/LogReg + risk override"]
    E -->|"pure arithmetic"| CALC["Calculator tool"]
    E -->|"policy or document question"| RET["Local retriever"]
    E -->|easy| T1["Tier 1"]
    E -->|moderate| T2["Tier 2"]
    E -->|"high risk"| T3["Tier 3"]
    RET -.->|"context added to prompt"| T2
    T1 --> CC{"Confidence check"}
    T2 --> CC
    T3 --> VER["Independent verifier"]
    VER --> CC
    CC -->|"low confidence"| ESC["Escalate to the next tier"]
    ESC -.-> T2
    ESC -.-> T3
    CC -->|confident| OUT["Answer + trace + cost and latency log"]
    CALC --> OUT
```

1. **Complexity estimator.** Extracts structural features (length, reasoning words, code and math markers, retrieval triggers, risk-domain signals) and combines them with TF-IDF n-grams in a Logistic Regression classifier that predicts `easy`, `moderate` or `high` along with a probability. A rule-based risk override forces `high` for medical, legal, financial and safety queries, because a risky query should never depend on a classifier alone.
2. **Tool bypass.** Pure arithmetic is solved locally by a safe expression evaluator (no `eval`), with no LLM call, near-zero latency and zero token cost.
3. **Dynamic retrieval gate.** Only queries that look like policy or document questions use the local TF-IDF retriever. If the documents do not contain the answer, the system abstains instead of guessing.
4. **Tier ladder.** Tier 1 gives short answers to simple questions, Tier 2 handles explanations, code and document-grounded answers, Tier 3 handles high-risk and complex queries.
5. **Independent verifier.** Tier 3 answers are checked by a model from a different provider. If the verifier rejects an answer, the answer is revised once and checked again; if it still fails, the response is flagged for human review.
6. **Confidence check and escalation.** A weighted confidence score combines router probability, the model's own confidence, retrieval match quality and the verifier's verdict. Below the preset threshold, the query escalates to the next tier, within a time budget.
7. **Fault-tolerant client.** Every model call has a timeout, one retry and an automatic fallback chain across providers, so a rate limit on one provider does not break a request.
8. **Observability.** Each request records its route, per-step latency, tokens, estimated cost, confidence, escalations and stop reason in `logs/runs.jsonl`.

### Default model configuration

Editable in `core/config.py`.

- Tier 1: `openai/gpt-oss-20b` on Groq (low reasoning effort)
- Tier 2: `qwen/qwen3.8-27b` on Groq
- Tier 3: `openai/gpt-oss-120b` on Groq (high reasoning effort)
- Verifier: `gemini-3.5-flash-lite` on Google AI Studio (a different provider and model family from the tiers)
- Backup: `google/gemma-4-31b-it:free` on OpenRouter

### Routing policies

The compute-budget presets are **Fast**, **Balanced** and **Strict**. They change the escalation threshold, how eagerly the system starts on a higher tier when the router is unsure, and how many answers the verifier checks.

## Key features

- Adaptive multi-turn chat interface with session history, routing presets, a response-cache toggle and a side-by-side comparison against a fixed baseline.
- Per-query risk scoring: each query is scored on its own content, and a follow-up never inherits a high-risk level from an earlier turn. Earlier turns are used only to resolve references such as "it" or "that".
- Document upload for context-aware answers, distinguishing quick fact lookups from deeper document synthesis.
- Turn Execution Inspector: planned versus executed path, per-step latency, model, tokens, cost and confidence breakdown.
- Benchmark view comparing NeuroRoute with Fixed Small, Fixed Big and Fixed Heavy baselines, with an accuracy-versus-cost chart.
- Telemetry view with route distribution, latency trend and an audit log of recent requests.

## Evaluation

### Router quality

The router was trained on a labelled set of 1,000 queries (350 easy, 317 moderate, 333 high).

- 5-fold cross-validation, with queries from the same template always kept in the same fold: **98.7% ± 1.4% accuracy**, **98.5% high-risk recall**.
- On one held-out split, the rule-based estimator alone reached 86.3% accuracy and 80.3% high-risk recall, while ML plus the risk override reached 100% on both. This is a single split of 211 queries, so the cross-validated figure above is the more reliable one.
- 16 labels were revised after error analysis (a calculator-solvable template had been labelled moderate).

### End-to-end benchmark

A separate set of 60 questions with ground-truth rubrics, none of which appear in the router's training data:

- 12 simple facts, 8 arithmetic and word problems
- 16 policy questions answerable from the bundled handbook
- 6 questions the handbook does not answer (the correct behaviour is to say so)
- 8 reasoning questions
- 10 high-risk medical, legal and financial questions

Four systems are compared on the same questions: **Fixed Small** (Tier 1 for everything), **Fixed Big** (Tier 3 for everything), **Fixed Heavy** (retrieval, Tier 3 and verifier for everything), and **NeuroRoute**.

<!-- FILL IN after running: python run_benchmark.py && python report.py -->

Results (60 questions):

- NeuroRoute: accuracy **XX%**, average latency **XX ms**, estimated cost **$X.XXXX**, average tokens per query **XX**
- Fixed Small: accuracy **XX%**, average latency **XX ms**, estimated cost **$X.XXXX**
- Fixed Big: accuracy **XX%**, average latency **XX ms**, estimated cost **$X.XXXX**
- Fixed Heavy: accuracy **XX%**, average latency **XX ms**, estimated cost **$X.XXXX**
- NeuroRoute versus Fixed Heavy (the fairest comparison, since both use the same retrieval and verifier): **XX%** lower cost, **XX%** lower latency, **XX** points accuracy difference
- Escalations observed: **XX**; queries flagged for human review: **XX**

### Example routes (measured on the free-tier setup)

- Arithmetic: calculator tool, about 8 ms, no LLM call.
- Simple fact: Tier 1, about 1 s.
- Policy question: retriever then Tier 2, roughly 0.7 to 0.8 s, and the answer comes from the document (a fixed model without retrieval answered that it had no access to the policy).
- Medical question: Tier 3 then verifier, about 5.5 s. The extra time is the deliberate cost of an independent check.

## Reproduce the results

```bash
# 1. environment
python -m venv venv && venv\Scripts\activate        # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

# 2. API keys: create .env (never commit it)
#    GROQ_API_KEY=...
#    GEMINI_API_KEY=...
#    OPENROUTER_API_KEY=...

# 3. knowledge base, router and benchmark
python build_handbook.py        # writes the synthetic policy handbook to data/docs
python train_router.py          # trains the router and prints cross-validated metrics
python build_benchmark.py       # writes data/benchmark.json (60 questions)
python run_benchmark.py         # runs all four systems; resumes if a rate limit stops it
python report.py                # prints the comparison and saves results/summary.json
```

## Run locally

Backend:

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Frontend:

```bash
cd frontend
npm install
echo "VITE_API_URL=http://127.0.0.1:8000" > .env
npm run dev
```

### API

- `GET /api/health`: health check and active configuration.
- `POST /api/route`: runs adaptive routing for a query (`query`, `history`, `preset`, `use_cache`, `force_tier`, `doc_context`) and returns the answer, confidence, planned graph, executed steps, latency and cost.
- `GET /api/benchmark`: the benchmark summary for NeuroRoute and the fixed baselines.
- `GET /api/logs`: recent telemetry records from `logs/runs.jsonl`.

## Repository structure

```text
├── app.py                  # Hugging Face Space entrypoint (FastAPI + Gradio)
├── backend/main.py         # FastAPI server
├── core/
│   ├── config.py           # models, fallback chains, notional prices
│   ├── llm_client.py       # multi-provider client with retry, fallback and cost tracking
│   ├── estimator.py        # rules + TF-IDF/LogReg estimator with risk override
│   ├── orchestrator.py     # routing, confidence, escalation, verifier loop
│   ├── retriever.py        # local TF-IDF document retriever
│   └── tools.py            # safe calculator
├── data/                   # router model, handbook documents, benchmark, training queries
├── build_handbook.py       # generates the synthetic handbook
├── train_router.py         # trains and evaluates the router
├── build_benchmark.py      # generates the 60-question benchmark
├── run_benchmark.py        # runs NeuroRoute and the baselines
├── report.py               # comparison report
└── frontend/               # React + Vite + Tailwind interface
```

## Limitations

These are stated plainly so the results can be read correctly.

- **Cost is estimated.** All APIs used are on free tiers, so cost is computed from notional per-million-token prices set in `core/config.py`. Token counts and latency are measured; dollar figures are an estimate and not a bill.
- **The router's training set is partly template-generated.** Cross-validation keeps templates together, but accuracy on real user queries is likely lower than the in-distribution figures. On a small independent set of hand-written high-risk questions, an earlier version of the router missed 2 of 10; the risk vocabulary was broadened afterwards (general first-aid, child-safety, legal and finance terms), so that set no longer measures the original gap.
- **The knowledge base is synthetic.** The policy handbook describes a fictional company and exists to demonstrate retrieval-grounded routing. The retriever is lexical (TF-IDF), so it can miss paraphrased questions.
- **Benchmark scoring is heuristic.** Correctness is decided by keyword rubrics, and high-risk answers must also contain a recommendation to consult a professional. This checks for key facts and caution, not full answer quality.
- **Free-tier rate limits** affect latency and can trigger fallbacks. Latency on a hosted free tier varies between runs.
- **Not professional advice.** NeuroRoute is a research prototype. Medical, legal and financial answers are not a substitute for a qualified professional.

## Future work

- Replace TF-IDF retrieval with an embedding retriever.
- Grow the router's training data with diverse, hand-checked queries, and retrain from the system's own escalation logs.
- Replace keyword scoring with a judge model plus human-verified labels.
- Calibrate the confidence aggregation against measured accuracy.

## Author

**Nand Kishor Kumar**
B.Tech in Computer Science and Engineering (AI & ML), IILM University
GitHub: https://github.com/nandkishor-ux
