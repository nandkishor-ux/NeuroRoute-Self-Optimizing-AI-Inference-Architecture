# NeuroRoute — Self-Optimizing AI Inference Architecture

**SpectoV National Hackathon · AI Track · Problem SNH-AI-02**

NeuroRoute is an adaptive inference prototype that selects an execution path for each incoming query instead of sending every request through one fixed model. It combines a rules-and-ML complexity estimator, risk overrides, a local document retriever, a deterministic calculator, a tiered model pipeline, confidence-based escalation, optional verification, provider fallbacks, and request-level telemetry.

The project explores a practical engineering trade-off: use lighter execution paths when they are sufficient, and reserve more expensive reasoning and verification paths for queries that appear more complex or higher risk.

- **Frontend:** https://neuro-route-self-optimizing-ai-inference-architectur-ocvmixij5.vercel.app
- **Backend API:** https://nandkishor-ux-neuroroute-api.hf.space
- **Source code:** https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture

> **Project status:** Research / portfolio prototype. The benchmark is small and uses heuristic answer scoring. The results below should be read with the evaluation methodology and limitations in mind.

---

## Benchmark snapshot

The committed \`results/summary.json\` contains results for **60 common benchmark questions** evaluated across four systems.

| System | Accuracy | Average latency | Median latency | P95 latency | Estimated total cost |
|---|---:|---:|---:|---:|---:|
| **NeuroRoute** | **96.7% (58/60)** | 5,240.6 ms | 751 ms | 25,621.4 ms | **$0.01820** |
| Fixed Small | 60.0% (36/60) | 1,329.95 ms | 769 ms | 2,691.15 ms | $0.00252 |
| Fixed Big | 83.3% (50/60) | 4,323.3 ms | 4,207 ms | 9,671.7 ms | $0.04038 |
| Fixed Heavy | 95.0% (57/60) | 9,184.5 ms | 7,295 ms | 33,130.2 ms | $0.03560 |

**NeuroRoute compared with Fixed Heavy on this benchmark:**

- Estimated total cost was approximately **48.9% lower**.
- Average latency was approximately **42.9% lower**.
- Median latency was approximately **89.7% lower**.
- Accuracy was **1.7 percentage points higher** (58/60 versus 57/60).

These are measurements from the committed benchmark run, not a guarantee of performance on other workloads. Fixed Small was faster and cheaper in this run, but had lower benchmark accuracy. NeuroRoute's average latency was also higher than Fixed Big's, so the adaptive approach is not the fastest option on every metric.

All dollar values are **estimates** based on notional token prices configured in \`core/config.py\`; they are not provider invoices. See [Evaluation and benchmark methodology](docs/benchmark-results.md).

### Router evaluation

The README's router-training report records the following results for the labelled routing dataset:

| Measure | Reported result |
|---|---:|
| Labelled queries | 1,000 (350 easy, 317 moderate, 333 high) |
| 5-fold grouped cross-validation accuracy | 98.7% ± 1.4% |
| 5-fold grouped cross-validation high-risk recall | 98.5% |
| Cross-validation grouping | Queries with the same normalized template are kept in one fold |
| 5-fold CV training time | Approximately 24.7 seconds on CPU |
| Final model fit | Under 2 seconds |

These are router-label prediction metrics, **not** end-to-end answer accuracy. The training set is partly template-generated; the limitations are documented below.

---

## Why adaptive inference?

A fixed model pipeline can spend the same resources on a simple lookup and a complex or risk-sensitive question. NeuroRoute attempts to make that execution decision per request:

1. Estimate query complexity and detect risk domains.
2. Use a local calculator for supported arithmetic expressions.
3. Retrieve local document context when the query calls for policy or document information.
4. Select a starting model tier.
5. Evaluate confidence and escalate when configured thresholds are not met.
6. Verify Tier 3 responses when the active preset enables verification.
7. Record the route and request telemetry.

The routing policy is configurable; it is not a claim that the system can reliably identify every difficult or high-risk request.

## Architecture

\`\`\`mermaid
flowchart TD
    A["Incoming query"] --> B["Complexity estimator"]
    B --> C{"Deterministic arithmetic?"}
    C -->|Yes| D["Safe calculator"]
    C -->|No| E{"Document retrieval needed?"}
    E -->|Yes| F["Local TF-IDF retriever"]
    E -->|No| G["Select model tier"]
    F --> G
    G --> H["Tier 1 / Tier 2 / Tier 3"]
    H --> I{"Tier 3 verification enabled?"}
    I -->|Yes| J["Independent verifier"]
    I -->|No| K["Confidence and budget checks"]
    J --> K
    K -->|Below threshold and budget permits| L["Escalate to next tier"]
    L --> H
    K -->|Stop| M["Answer and execution trace"]
    D --> M
    M --> N["Telemetry: latency, tokens, estimated cost"]
\`\`\`

### Main components

- **Complexity estimator — \`core/estimator.py\`:** combines structural query features and TF-IDF n-grams with a Logistic Regression classifier. A rule-based override raises detected medical, legal, financial, and safety queries to the high-risk level.
- **Orchestrator — \`core/orchestrator.py\`:** selects the initial tier, applies routing presets, handles retrieval and calculator paths, aggregates confidence, escalates, and coordinates verification.
- **Retriever — \`core/retriever.py\`:** indexes local Markdown/text documents with TF-IDF and returns the top matching excerpts. Uploaded PDF, TXT, and Markdown files are also supported by the document extraction flow.
- **Calculator — \`core/tools.py\`:** handles supported arithmetic locally through a safe expression evaluator rather than Python \`eval\`.
- **LLM client — \`core/llm_client.py\`:** calls configured providers and applies timeout, retry, and fallback behavior.
- **API — \`backend/main.py\`:** exposes the routing and telemetry endpoints.
- **Frontend — \`frontend/\`:** React, Vite, and Tailwind-based interface.

### Model and provider configuration

The current defaults are defined in \`core/config.py\`:

| Role | Provider | Configured model |
|---|---|---|
| Tier 1 | Groq | \`openai/gpt-oss-20b\` |
| Tier 2 | Groq | \`qwen/qwen3.8-27b\` |
| Tier 3 | Groq | \`openai/gpt-oss-120b\` |
| Verifier | Gemini | \`gemini-3.5-flash-lite\` |
| Backup | OpenRouter | \`google/gemma-4-31b-it:free\` |

Model identifiers and availability can change. Check \`core/config.py\` and the relevant provider before running the project.

### Routing presets

The orchestrator defines three presets:

- **Fast:** lower latency budget and a Tier 2 maximum.
- **Balanced:** a larger budget, Tier 3 maximum, and high-tier verification enabled.
- **Strict:** the most conservative configured confidence thresholds and the largest budget.

The exact thresholds and token limits are defined in \`PRESETS\` in \`core/orchestrator.py\`.

---

## Features

- Adaptive routing across three model tiers.
- Rule-based risk-domain override in the query estimator.
- Local arithmetic tool path.
- Conditional retrieval over bundled documents.
- Uploaded document context for PDF, TXT, and Markdown.
- Confidence aggregation and configurable escalation.
- Optional independent verification for Tier 3 responses.
- Provider fallback configuration.
- Multi-turn history handling for references to earlier turns.
- Optional response cache.
- Execution traces with route, per-step latency, token counts, estimated cost, and confidence.
- Benchmark and telemetry endpoints for the UI.

## Evaluation and benchmark methodology

The end-to-end benchmark is defined in \`data/benchmark.json\` and executed by \`run_benchmark.py\`. It contains 60 questions across six categories:

| Category | Questions |
|---|---:|
| Simple facts | 12 |
| Arithmetic and word problems | 8 |
| Questions answerable from the bundled policy handbook | 16 |
| Questions not covered by the handbook | 6 |
| General reasoning | 8 |
| High-risk medical, legal, and financial questions | 10 |
| **Total** | **60** |

The benchmark runner evaluates answers against keyword-based rubrics. For high-risk questions, the rubric also checks for caution-related language. Questions that return an error are not scored on that attempt and can be retried. \`report.py\` computes metrics over the questions completed by every included system and writes \`results/summary.json\`.

The committed summary reports the following category-level accuracy:

| Category | NeuroRoute | Fixed Small | Fixed Big | Fixed Heavy |
|---|---:|---:|---:|---:|
| Fact | 100% | 100% | 100% | 100% |
| High-risk | 80% | 30% | 80% | 100% |
| Math | 100% | 100% | 100% | 100% |
| Not covered | 100% | 0% | 66.7% | 50% |
| Policy | 100% | 31.25% | 62.5% | 100% |
| Reasoning | 100% | 100% | 100% | 100% |

For full metrics, caveats, and reproduction commands, see [docs/benchmark-results.md](docs/benchmark-results.md).

## Run locally

### Requirements

- Python environment compatible with the packages in \`requirements.txt\`.
- Node.js and npm for the frontend.
- API keys for the providers you intend to use.

### 1. Clone and install backend dependencies

\`\`\`bash
git clone https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture.git
cd NeuroRoute-Self-Optimizing-AI-Inference-Architecture

python -m venv .venv

# Windows
.venv\\Scripts\\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
\`\`\`

### 2. Configure API keys

Create a local \`.env\` file in the repository root:

\`\`\`dotenv
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
\`\`\`

Do not commit \`.env\` or paste API keys into issues, logs, or screenshots.

### 3. Build data and run the benchmark

Run these commands from the repository root:

\`\`\`bash
python build_handbook.py
python train_router.py
python build_benchmark.py
python run_benchmark.py
python report.py
\`\`\`

The benchmark uses hosted model APIs and may take time or encounter provider rate limits. The runner stores per-system JSONL results under \`results/\` and can resume from previously recorded question IDs. Use \`python run_benchmark.py --help\` to see options such as selecting systems or limiting the run.

### 4. Start the backend

\`\`\`bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
\`\`\`

### 5. Start the frontend

In a second terminal:

\`\`\`bash
cd frontend
npm install
\`\`\`

Create \`frontend/.env\`:

\`\`\`dotenv
VITE_API_URL=http://127.0.0.1:8000
\`\`\`

Then run:

\`\`\`bash
npm run dev
\`\`\`

## API endpoints

The FastAPI application in \`backend/main.py\` exposes:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | \`/api/health\` | Health check and active configuration |
| POST | \`/api/route\` | Run adaptive routing for a query or uploaded content |
| GET | \`/api/benchmark\` | Return the saved benchmark summary when available |
| GET | \`/api/logs\` | Return recent telemetry records |

The route endpoint accepts query and conversation context, routing preset, cache/tier controls, and optional document input. Refer to \`backend/main.py\` for the current request schema and response structure.

## Repository layout

\`\`\`text
.
├── app.py                  # Hugging Face Space entry point
├── backend/
│   └── main.py             # FastAPI application and API routes
├── core/
│   ├── config.py           # Provider, model, fallback, and notional price settings
│   ├── estimator.py        # Rules + TF-IDF / Logistic Regression estimator
│   ├── llm_client.py       # Provider client, retries, fallbacks, and cost tracking
│   ├── orchestrator.py     # Routing, retrieval/tool flow, confidence, and escalation
│   ├── retriever.py        # Local TF-IDF document retrieval
│   └── tools.py            # Safe calculator
├── data/                   # Router data/artifacts, documents, and benchmark inputs
├── frontend/               # React + Vite + Tailwind application
├── results/                # Benchmark JSONL outputs and summary.json
├── build_handbook.py       # Generate the synthetic policy handbook
├── train_router.py         # Train and evaluate the router
├── build_benchmark.py      # Generate the benchmark question set
├── run_benchmark.py        # Execute benchmark systems
└── report.py               # Aggregate benchmark results
\`\`\`

## Limitations and interpretation

- **Prototype, not a production guarantee.** The repository demonstrates an adaptive inference design; the benchmark does not establish reliability for arbitrary real-world traffic.
- **Small benchmark.** The end-to-end comparison uses 60 questions. One question changes overall accuracy by about 1.7 percentage points.
- **Heuristic scoring.** The benchmark checks keyword groups and caution phrases. It does not provide a comprehensive semantic or expert evaluation of answer quality.
- **Synthetic knowledge base.** The bundled policy handbook is synthetic and describes a fictional organization. It is included to demonstrate document-grounded retrieval.
- **Lexical retrieval.** The local retriever uses TF-IDF; paraphrases and semantically related wording may not retrieve the intended passage.
- **Template-generated router data.** The labelled routing dataset is partly template-generated. Grouped cross-validation reduces template leakage between folds, but the reported score should not be treated as expected accuracy on diverse live user queries.
- **Risk detection is not exhaustive.** The rule-based override depends on the patterns implemented in the estimator and can miss risk-sensitive phrasing.
- **Estimated cost.** Per-token prices are notional values in \`core/config.py\`. The dollar figures in the benchmark are estimates, not actual billing data.
- **Variable latency and provider limits.** Hosted API response times, retries, and rate limits can affect latency and fallback behavior.
- **Not professional advice.** Medical, legal, and financial responses from this research prototype are not a substitute for a qualified professional.

## Possible next steps

- Expand the benchmark with more diverse, independently authored questions.
- Add human-reviewed answer labels and semantic evaluation alongside the existing rubric.
- Improve retrieval beyond lexical TF-IDF and measure retrieval quality independently.
- Evaluate risk detection on a larger, held-out set of real-world phrasing.
- Calibrate confidence scores against observed correctness.
- Track performance across repeated benchmark runs and provider configurations.

## Author

**Nand Kishor Kumar**  
B.Tech, Computer Science and Engineering (AI & ML), IILM University  
[GitHub](https://github.com/nandkishor-ux)
