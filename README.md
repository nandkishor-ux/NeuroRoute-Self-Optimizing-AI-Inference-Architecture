# NeuroRoute — Self-Optimizing AI Inference Architecture

**SpectoV National Hackathon · AI Track · Problem SNH-AI-02**

NeuroRoute is an adaptive AI inference prototype. Instead of sending every query through one fixed model, it selects an execution path using a complexity estimator, risk-domain rules, local retrieval, a calculator tool, model tiers, confidence-based escalation, optional verification, and provider fallbacks.

The goal is to explore the trade-off between answer quality, latency, and estimated inference cost: use a lighter path when it is sufficient, and allocate more reasoning or verification to requests that appear to need it.

<row>
  <a href="https://neuro-route-self-optimizing-ai-inference-architectur-ocvmixij5.vercel.app">Live application</a> ·
  <a href="https://nandkishor-ux-neuroroute-api.hf.space">Hosted API</a> ·
  <a href="https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture">Source repository</a>
</row>

> **Status:** Research / portfolio prototype — not a production reliability or safety guarantee. Benchmark results are from one 60-question run and use heuristic answer scoring. Read the [limitations](#limitations-and-security-notes) before interpreting the results.

## At a glance

- **Adaptive execution:** three model tiers with configurable routing presets.
- **Tools:** local arithmetic evaluation and TF-IDF retrieval over bundled documents.
- **Risk handling:** rule-based detection for medical, legal, financial, and safety-related language, with high-risk routing overrides.
- **Escalation:** confidence and budget checks can move a request to a higher tier.
- **Verification:** an independent verifier can review Tier 3 answers when enabled by the preset.
- **Resilience:** timeout, retry, and provider fallback behavior in the LLM client.
- **Observability:** per-request route, steps, latency, token counts, estimated cost, confidence, and termination reason.

## Benchmark snapshot

The figures below are transcribed from the committed `results/summary.json`. They describe this benchmark run only.

| System | Accuracy | Average latency | Median latency | P95 latency | Estimated total cost |
|---|---:|---:|---:|---:|---:|
| **NeuroRoute** | **96.7% (58/60)** | 5,240.6 ms | 751 ms | 25,621.4 ms | **$0.01820** |
| Fixed Small | 60.0% (36/60) | 1,329.95 ms | 769 ms | 2,691.15 ms | $0.00252 |
| Fixed Big | 83.3% (50/60) | 4,323.3 ms | 4,207 ms | 9,671.7 ms | $0.04038 |
| Fixed Heavy | 95.0% (57/60) | 9,184.5 ms | 7,295 ms | 33,130.2 ms | $0.03560 |

Compared with Fixed Heavy in this run, NeuroRoute had approximately **48.9% lower estimated total cost**, **42.9% lower average latency**, and **89.7% lower median latency**. Its aggregate accuracy was 1.7 percentage points higher (58/60 vs. 57/60).

This is not a claim that NeuroRoute is fastest on every measure: Fixed Small had lower latency and cost, while Fixed Big had a lower average latency than NeuroRoute. The high-risk category is also important: NeuroRoute scored **80%**, compared with **100%** for Fixed Heavy. See [full benchmark results and methodology](docs/benchmark-results.md).

All dollar values are **estimates** based on notional token prices in `core/config.py`; they are not provider invoices.

### Router metrics are a separate evaluation

The router training report records 1,000 labelled queries and 5-fold grouped cross-validation accuracy of **98.7% ± 1.4%**, with **98.5% high-risk recall**. These are complexity-label prediction metrics, not end-to-end answer accuracy. The training data is partly template-generated, so these figures should not be interpreted as expected performance on arbitrary live traffic.

## Table of contents

- [Architecture](#architecture)
- [Routing presets and model configuration](#routing-presets-and-model-configuration)
- [Technology and repository layout](#technology-and-repository-layout)
- [Run locally](#run-locally)
- [API usage](#api-usage)
- [Evaluation](#evaluation)
- [Limitations and security notes](#limitations-and-security-notes)
- [Roadmap](#roadmap)

## Architecture

```mermaid
flowchart TD
    A["Incoming query"] --> B["Complexity estimator"]
    B --> C{"Deterministic arithmetic?"}
    C -->|Yes| D["Safe calculator"]
    C -->|No| E{"Document context needed?"}
    E -->|Yes| F["Local TF-IDF retriever / supplied context"]
    E -->|No| G["Choose starting model tier"]
    F --> G
    G --> H["Tier 1 / Tier 2 / Tier 3"]
    H --> I{"Verification enabled?"}
    I -->|Yes| J["Independent verifier"]
    I -->|No| K["Confidence and budget checks"]
    J --> K
    K -->|Below threshold and budget permits| L["Escalate"]
    L --> H
    K -->|Stop| M["Answer and execution trace"]
    D --> M
    M --> N["Telemetry"]
```

### Request lifecycle

1. **Estimate complexity.** Structural features and TF-IDF features feed a Logistic Regression classifier. Rule-based risk patterns can override the predicted level.
2. **Choose a route.** Supported arithmetic can bypass the LLM through the calculator. Document-oriented queries can use the local retriever or supplied document context.
3. **Call a model tier.** Easy, moderate, and high-complexity requests map to Tier 1, Tier 2, and Tier 3 starting points.
4. **Check confidence and budget.** The orchestrator combines available confidence signals and applies the active preset's thresholds and time budget.
5. **Escalate or verify.** The orchestrator can move to a higher tier; Tier 3 verification is controlled by the preset.
6. **Record telemetry.** The execution result includes route steps, latency, token usage, estimated cost, and other run metadata.

These are routing heuristics and guardrails, not a guarantee that every difficult or risky request will be detected correctly.

## Routing presets and model configuration

The current defaults are defined in `core/config.py`.

| Role | Provider | Configured model |
|---|---|---|
| Tier 1 | Groq | `openai/gpt-oss-20b` |
| Tier 2 | Groq | `qwen/qwen3.8-27b` |
| Tier 3 | Groq | `openai/gpt-oss-120b` |
| Verifier | Gemini | `gemini-3.5-flash-lite` |
| Backup | OpenRouter | `google/gemma-4-31b-it:free` |

The orchestrator defines three presets in `core/orchestrator.py`:

| Preset | Configured behavior |
|---|---|
| `fast` | Lower latency budget, Tier 2 maximum, verification disabled |
| `balanced` | Larger budget, Tier 3 maximum, high-tier verification enabled |
| `strict` | Highest configured confidence thresholds and largest budget |

The exact thresholds, time budgets, and per-tier token limits are defined in `PRESETS`. Model identifiers and provider availability can change; check the configuration before running the project.

## Technology and repository layout

**Backend:** Python, FastAPI, scikit-learn, TF-IDF, SciPy, NumPy, pypdf.  
**Frontend:** React, Vite, Tailwind CSS, React Markdown.  
**Model access:** Groq, Gemini, and OpenRouter APIs.

```text
.
├── app.py                  # Hugging Face Space entry point
├── backend/
│   └── main.py             # FastAPI routes and request models
├── core/
│   ├── config.py           # Provider, model, fallback, and notional price settings
│   ├── estimator.py        # Rules + TF-IDF / Logistic Regression estimator
│   ├── llm_client.py       # Provider client, retries, fallbacks, cost tracking
│   ├── multimodal.py       # Image analysis and audio transcription helpers
│   ├── orchestrator.py     # Routing, retrieval/tool flow, confidence, escalation
│   ├── retriever.py        # Local TF-IDF retrieval and document extraction
│   └── tools.py            # Safe calculator
├── data/                   # Router artifacts, documents, cache, benchmark input
├── frontend/               # React + Vite + Tailwind application
├── results/                # Benchmark JSONL outputs and summary.json
├── docs/
│   └── benchmark-results.md
├── build_handbook.py       # Generate the synthetic policy handbook
├── train_router.py         # Train and evaluate the router
├── build_benchmark.py      # Generate benchmark questions
├── run_benchmark.py        # Execute benchmark systems
└── report.py               # Aggregate benchmark results
```

## Run locally

### Prerequisites

- Python and pip, using a version compatible with `requirements.txt`.
- Node.js and npm for the frontend.
- API keys for the model providers you plan to use.

### 1. Clone the repository and create a virtual environment

```bash
git clone https://github.com/nandkishor-ux/NeuroRoute-Self-Optimizing-AI-Inference-Architecture.git
cd NeuroRoute-Self-Optimizing-AI-Inference-Architecture

python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Windows Command Prompt
.venv\Scripts\activate.bat

# macOS / Linux
source .venv/bin/activate
```

### 2. Install backend dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure provider credentials

Create a `.env` file in the repository root. Add only the keys for providers you intend to use:

```dotenv
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
```

Keep this file private. Do not commit API keys or paste them into issues, logs, screenshots, or pull requests.

### 4. Start the backend

From the repository root:

```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

- API health check: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)
- Interactive API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 5. Start the frontend

Open a second terminal:

```bash
cd frontend
npm install
```

Create `frontend/.env`:

```dotenv
VITE_API_URL=http://127.0.0.1:8000
```

Then start the development server:

```bash
npm run dev
```

Open the local URL printed by Vite in your terminal.

### Optional: reproduce the benchmark

The benchmark calls hosted model APIs and can take time or encounter provider rate limits. Run these commands from the repository root after configuring credentials:

```bash
python build_handbook.py
python train_router.py
python build_benchmark.py
python run_benchmark.py
python report.py
```

The runner writes per-system JSONL results under `results/` and supports resuming from recorded question IDs. Run `python run_benchmark.py --help` for available options. The report is written to `results/summary.json`.

## API usage

The FastAPI service exposes the following endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check and available routing presets |
| POST | `/api/route` | Text query with optional history and fixed-baseline comparison |
| POST | `/api/route/multimodal` | Text plus an optional document, image, or audio upload |
| GET | `/api/benchmark` | Return the saved benchmark summary when available |
| GET | `/api/logs` | Return recent telemetry records |

### Text request

```bash
curl -X POST http://127.0.0.1:8000/api/route \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Explain how adaptive inference can reduce unnecessary model calls.",
    "preset": "balanced",
    "use_cache": true,
    "compare_fixed": false,
    "history": []
  }'
```

The response contains an `adaptive` result and a `baseline` field. The baseline is `null` unless `compare_fixed` is enabled. The adaptive result includes the answer and execution metadata.

### Multimodal request

The multimodal endpoint accepts multipart form data. Supported uploads in the current backend are:

| Input | Accepted formats |
|---|---|
| Documents | PDF, TXT, Markdown |
| Images | PNG, JPG/JPEG, WEBP |
| Audio | WAV, MP3, M4A, OGG, WEBM |

Example document upload:

```bash
curl -X POST http://127.0.0.1:8000/api/route/multimodal \
  -F "query=Summarize the main points in this document" \
  -F "preset=balanced" \
  -F "file=@./sample.pdf"
```

Image analysis and audio transcription depend on the configured model-provider credentials and the implementation in `core/multimodal.py`.

### API documentation

When the backend is running, FastAPI's interactive schema is available at [`/docs`](http://127.0.0.1:8000/docs). Refer to `backend/main.py` for the authoritative request fields and response structure.

## Evaluation

The end-to-end benchmark is stored in `data/benchmark.json` and contains 60 questions:

| Category | Questions |
|---|---:|
| Simple facts | 12 |
| Arithmetic and word problems | 8 |
| Policy questions answerable from the bundled handbook | 16 |
| Questions not covered by the handbook | 6 |
| General reasoning | 8 |
| High-risk medical, legal, and financial questions | 10 |
| **Total** | **60** |

The benchmark compares NeuroRoute with Fixed Small (Tier 1), Fixed Big (Tier 3), and Fixed Heavy (retrieval, Tier 3, and verifier). Scoring uses keyword groups; high-risk answers must also contain caution-related language, while not-covered questions are scored for abstention behavior. This is a deterministic rubric, not human or expert review.

The category-level results from the committed run are:

| Category | NeuroRoute | Fixed Small | Fixed Big | Fixed Heavy |
|---|---:|---:|---:|---:|
| Fact | 100% | 100% | 100% | 100% |
| High-risk | 80% | 30% | 80% | 100% |
| Math | 100% | 100% | 100% | 100% |
| Not covered | 100% | 0% | 66.7% | 50% |
| Policy | 100% | 31.25% | 62.5% | 100% |
| Reasoning | 100% | 100% | 100% | 100% |

For detailed metrics, scoring rules, cost interpretation, and reproduction notes, see [docs/benchmark-results.md](docs/benchmark-results.md).

## Limitations and security notes

- **Prototype scope:** the benchmark does not establish reliability on arbitrary real-world traffic.
- **Small sample:** the end-to-end benchmark has 60 questions; one answer changes aggregate accuracy by about 1.67 percentage points.
- **Heuristic scoring:** keyword rubrics do not fully assess semantic correctness, completeness, or factual nuance.
- **High-risk performance:** NeuroRoute scored 80% on the 10-question high-risk category in the committed run; Fixed Heavy scored 100%. Do not interpret the aggregate score as evidence of safety.
- **Synthetic knowledge base:** the bundled policy handbook describes a fictional organization.
- **Lexical retrieval:** TF-IDF can miss paraphrases and semantically related passages.
- **Router training data:** the labelled dataset is partly template-generated. Grouped cross-validation reduces template overlap between folds but does not prove generalization to production traffic.
- **Risk detection:** the estimator uses patterns and heuristics; it can miss risky requests or misclassify benign ones.
- **Estimated cost:** token prices in `core/config.py` are notional, not actual provider billing data.
- **Provider dependency:** availability, rate limits, retries, and latency depend on external model providers.
- **Data handling:** request telemetry is written to local `logs/runs.jsonl`. Prompts sent to hosted model providers leave the local application. Do not submit secrets, credentials, or sensitive documents unless you are authorized to share them with those providers.
- **Deployment hardening:** the current API config permits broad CORS origins. Restrict allowed origins and add appropriate authentication, rate limiting, upload limits, and production logging controls before exposing a deployment to untrusted users.
- **Not professional advice:** medical, legal, and financial responses are not a substitute for a qualified professional.

## Roadmap

Potential engineering improvements — not features claimed as already completed:

- Expand the benchmark with independently authored questions and repeated runs.
- Add human-reviewed labels and semantic evaluation alongside keyword scoring.
- Measure retrieval quality separately and evaluate embedding-based retrieval.
- Test risk detection on a larger, held-out set of realistic phrasing.
- Calibrate confidence scores against observed correctness.
- Add API authentication, request limits, and deployment-specific CORS settings.
- Track latency and cost distributions across providers and repeated benchmark runs.

## Author

**Nand Kishor Kumar**  
B.Tech, Computer Science and Engineering (AI & ML), IILM University  
[GitHub](https://github.com/nandkishor-ux)
