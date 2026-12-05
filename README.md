# NeuroRoute: Self-Optimizing AI Inference Architecture (SNH-AI-02)

NeuroRoute is an adaptive, self-optimizing AI inference engine and full-stack observability platform designed to dynamically route queries across heterogeneous model tiers, deterministic tools, retrieval pipelines, and independent verification stages. Instead of routing every user query through a static, expensive large language model pipeline, NeuroRoute evaluates each query's complexity, intent, and actionable domain risk independently in real time—delivering significant latency and cost reductions while preserving high accuracy and strict safety verification on critical queries.

Live Frontend: [https://neuro-route-self-optimizing-ai-infe.vercel.app](https://www.google.com/search?q=https://neuro-route-self-optimizing-ai-infe.vercel.app)
Live Backend API: [https://nandkishor-ux-neuroroute-api.hf.space](https://nandkishor-ux-neuroroute-api.hf.space)
GitHub Repository: [https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture](https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture)

---

## Core Architecture & Design Principles

### 1. Independent Per-Query Hospital-Triage Routing

NeuroRoute treats every incoming query like a patient arriving at a hospital triage desk:

* **Zero Cross-Turn Risk Inheritance:** Every query is scored independently on its own content, complexity, and actionable risk. A follow-up question never automatically inherits a `high` risk level from an earlier turn in the same session.
* **Context Resolution Without Risk Carryover:** Prior conversation turns are used strictly to resolve pronoun references (such as "it", "this", or "that") so the model understands the subject, while the routing tier and domain risk are recomputed fresh for every turn.
* **Intent-Gated Risk Detection:** Domain keywords alone (such as mentioning a medication name in a factual definition query like "What is aspirin?") do not force expensive high-risk escalation. High-risk routing (`Tier 3 + Verifier`) triggers only when sensitive domains (medical, legal, financial, safety) appear alongside actionable decision-making, personal symptoms, dosage questions, or vulnerable populations.

### 2. Hybrid 3-Layer Query Estimator (`core/estimator.py`)

1. **Deterministic & Structural Feature Extraction:** Extracts lexical length, question count, reasoning indicators, retrieval triggers, code generation markers, mathematical expressions, and intent-gated domain risk signals.
2. **TF-IDF + Logistic Regression Classifier (`data/router_model.joblib`):** Combines sparse TF-IDF n-gram features with scaled structural features to predict difficulty (`easy`, `moderate`, `high`) along with calibrated routing confidence probabilities.
3. **Complexity & Guardrail Calibration (`core/orchestrator.py`):** Prevents non-risk analytical queries from over-escalating while promoting uncertain low-confidence predictions (`router_confidence < uncertain_router_below`) to safer execution tiers.

### 3. Dynamic Execution DAG & Confidence Escalation (`core/orchestrator.py`)

For each turn, NeuroRoute constructs an explicit pre-execution `planned_graph` and dynamically adapts during execution:

* **Deterministic Tool Bypass (`calculator`):** Mathematical expressions are evaluated locally in ~0–3 ms with zero LLM token cost (`$0.000000`).
* **Response Caching (`cache`):** Repeated standalone queries hit a deterministic JSON cache with 100% cost savings.
* **Dynamic Retrieval Gate (`retriever` / `doc-context`):** Triggers hybrid TF-IDF document retrieval or full uploaded PDF/document context injection only when document synthesis or grounded knowledge is needed.
* **Tiered Model Ladder (`tier1` -> `tier2` -> `tier3`):**
* **Tier 1 (Fast / Lightweight):** Handles factual lookups, definitions, and simple queries in 1–3 crisp sentences at minimal latency and cost.
* **Tier 2 (Balanced / Structured):** Handles multi-step explanations, comparisons, code tasks, and document synthesis.
* **Tier 3 (Heavy / Specialist):** Handles complex reasoning, multi-constraint synthesis, and high-risk clinical, legal, or financial queries.


* **Confidence-Based Escalation & Independent Verifier (`verifier`):** Aggregates weighted confidence across router probability, model self-confidence, retrieval relevance score, and verifier verdict. If confidence falls below the preset threshold (`fast`, `balanced`, or `strict`), execution escalates up the ladder within the latency budget. High-risk `Tier 3` responses pass through an independent fact-checking `verifier` step that can trigger automatic self-correction if a safety or accuracy flaw is detected.

---

## Key Features

* **Adaptive Multi-Turn Chat Interface:** Clean, dark-mode conversational workspace with organized session history, preset routing policies (`Fast`, `Balanced`, `Strict`), deterministic response caching toggle, and side-by-side fixed-baseline comparison mode.
* **Evaluator Preset Cards:** One-click benchmark prompts covering Easy Factual, Moderate RAG + Tier 2, High-Risk Medical Triage, and Deterministic Symbolic Math.
* **Multimodal & Document RAG Support:** Upload PDFs or documents for context-aware routing that distinguishes quick fact lookups (`Tier 1`) from deep document synthesis (`Tier 2`).
* **Turn Execution Inspector (Resizable Side Panel):**
* Displays pre-execution `planned_graph` vs. actual executed DAG path.
* Interactive SVG execution graph showing per-step latency, model/provider, token counts, cost in USD, and confidence breakdown.
* Real-time cost savings percentage compared against an empirical Fixed-Heavy baseline.


* **60-Question Ground-Truth Benchmark View:**
* Compares `NeuroRoute` against fixed baselines (`Fixed Small`, `Fixed Big`, `Fixed Heavy`) across accuracy, median/average latency, total cost, and category-level accuracy (`factual`, `math`, `reasoning`, `high_risk`).
* Interactive SVG Pareto Efficiency Frontier scatter plot visualizing accuracy vs. cost/latency trade-offs.


* **Live Telemetry & Execution Audit Logs:**
* Interactive SVG Routing Tier Distribution chart and Turn Latency Trend sparkline.
* Detailed audit log table recording difficulty level, executed route, confidence score, latency, and query text.



---

## Repository Structure

```text
neuroroute/
├── app.py                      # Hugging Face Space entrypoint mounting FastAPI + Gradio on port 7860
├── README.md                   # Space metadata & project documentation
├── requirements.txt            # Python backend dependencies
├── backend/
│   └── main.py                 # FastAPI server exposing /api/route, /api/benchmark, /api/logs, /api/health
├── core/
│   ├── estimator.py            # Hybrid TF-IDF/ML + intent-gated domain risk query estimator
│   ├── orchestrator.py         # Adaptive execution engine, planned_graph builder, escalation & verifier loop
│   ├── llm_client.py           # Multi-tier LLM provider client with fallback handling and cost tracking
│   ├── retriever.py            # Hybrid TF-IDF document retriever
│   └── tools.py                # Deterministic safe-eval calculator tool
├── data/
│   ├── router_model.joblib     # Trained TF-IDF + Logistic Regression routing classifier
│   └── cache/                  # Local deterministic JSON response cache
├── logs/
│   └── runs.jsonl              # Structured JSONL execution telemetry audit log
└── frontend/
    ├── package.json            # React, Vite, and Tailwind CSS configuration
    ├── vite.config.js          # Vite build configuration
    └── src/
        └── App.jsx             # Interactive chat UI, Turn Execution Inspector, SVG charts & benchmark views

```

---

## Tech Stack

* **Backend & ML Engine:** Python 3.12, FastAPI, Uvicorn, Scikit-learn, SciPy, NumPy, Joblib, Gradio
* **Frontend & Visualization:** React, Vite, Tailwind CSS, Custom Interactive SVG Charts (Execution DAG, Pareto Frontier, Telemetry Sparklines)
* **Deployment:** Vercel (Frontend) + Hugging Face Spaces (FastAPI Backend)

---

## Local Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture.git
cd NeuroRoute-Self-Optimizing-AI-Inference-Architecture

```

### 2. Backend Setup (Python 3.12)

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

```

### 3. Frontend Setup (React + Vite)

```bash
cd frontend
npm install
# Create .env file pointing to local or hosted backend:
echo "VITE_API_URL=http://127.0.0.1:8000" > .env
npm run dev

```

---

## API Endpoints

* `GET /api/health` — Health check and active backend configuration status.
* `POST /api/route` — Executes adaptive routing for a query (`query`, `history`, `preset`, `use_cache`, `force_tier`, `doc_context`) and returns the answer, confidence, `planned_graph`, executed `steps`, latency, and cost metrics.
* `GET /api/benchmark` — Returns the 60-question ground-truth evaluation summary comparing NeuroRoute against Fixed Small, Fixed Big, and Fixed Heavy baselines.
* `GET /api/logs` — Returns recent execution telemetry records from `logs/runs.jsonl`.

---

## Author

Nand Kishor Kumar

B.Tech in Computer Science and Engineering (AI & ML), IILM University

GitHub: [https://github.com/nandkishor-ux](https://github.com/nandkishor-ux)
