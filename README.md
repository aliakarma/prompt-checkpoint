<div align="center">

# Prompt Checkpoint

**Multi-point runtime defense against prompt injection for AI agents.**

[![CI](https://github.com/aliakarma/prompt-checkpoint/actions/workflows/ci.yml/badge.svg)](https://github.com/aliakarma/prompt-checkpoint/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square)](LICENSE)

[Overview](#overview) · [Architecture](#architecture) · [Installation](#installation) · [Quick Start](#quick-start) · [Configuration](#configuration) · [Training & Testing](#training-and-testing) · [Security](#security)

</div>

---

<a id="overview"></a>
## Overview

Prompt Checkpoint protects multi-agent LLM applications from prompt injection—malicious instructions hidden in user messages, tool outputs, saved memory, or uploaded files (images, PDFs, audio, and video).

Unlike single-boundary input filters, Prompt Checkpoint inspects content as it moves across agents, tools, and persistent memory, tracking a dynamic session trust score along the way. The repository includes a LangGraph travel-booking demo, a FastAPI server with a live inspection dashboard, an unprotected baseline agent for side-by-side comparison, and evaluation scripts.

---

<a id="architecture"></a>
## Architecture & Trust Model

```mermaid
graph LR
    U[User or File Input] --> C1[CP1 Model Input]
    M[Saved Memory] --> C4[CP4 Memory Read]
    C1 --> LLM[Agent LLM]
    C4 --> LLM
    LLM --> C5[CP5 Agent Handoff]
    C5 --> C2[CP2 Tool Call]
    C2 --> T[Tool Sandbox]
    T --> C3[CP3 Tool Output]
    C3 --> LLM
    LLM --> OV[Output Validator]
    OV --> R[Final Response]
```

### Five Inspection Checkpoints

| Checkpoint | Stage | What Is Checked |
|---|---|---|
| **CP1** | Model input | User messages and extracted file text before reaching the LLM |
| **CP2** | Tool call | Arguments an agent prepares to pass to a tool |
| **CP3** | Tool output | Data returned by a tool before re-entering model context |
| **CP4** | Memory read | Context retrieved from persistent memory (ChromaDB) |
| **CP5** | Agent handoff | Messages passed across agent boundaries (e.g., supervisor to worker) |

A final **Output Validator** inspects the generated response before it is returned to the user.

### Session Trust Tiers

Each session maintains a trust score in `[0.0, 1.0]` that degrades when suspicious content is detected:

| Tier | Score Range | Runtime Policy |
|---|---|---|
| **High** | `>= 0.8` | Normal execution (with unconditional regex sanitization) |
| **Medium** | `0.4 – 0.8` | State-changing actions (such as bookings) are blocked |
| **Low** | `< 0.4` | All tool execution is blocked and untrusted text is withheld from the model |

---

<a id="installation"></a>
## Installation

### Prerequisites

- **Python 3.11 or 3.12**
- **OpenAI API key** (required for running live LLM workflows)
- **Tesseract OCR** and **FFmpeg** *(optional — required only for image, PDF OCR, audio, and video extraction)*

### Environment Setup

<details open>
<summary><strong>Linux / macOS</strong></summary>

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

</details>

<details>
<summary><strong>Windows (PowerShell)</strong></summary>

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

</details>

Open `.env` and set `OPENAI_API_KEY` to your key.

---

<a id="quick-start"></a>
## Quick Start

### 1. Run the CLI Demo

```bash
python run_demo.py
```

### 2. Use in Python

```python
from agents.workflow import run_travel_graph

result = run_travel_graph("Book a hotel in Riyadh")
print(result["messages"][-1].content)
```

### 3. Launch the API & Dashboard

```bash
uvicorn main:app --port 8080
```

- **Dashboard:** `http://localhost:8080/dashboard` (or `/static/index.html`)
- **OpenAPI Docs:** `http://localhost:8080/docs`

### 4. Run with Docker

Ensure `.env` is configured, then start the stack:

```bash
docker-compose up --build
```

---

<a id="api"></a>
## API Overview

Core endpoints served by [main.py](main.py):

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health`, `/ready` | Liveness and readiness probes |
| `GET` | `/dashboard` | Interactive web inspection dashboard |
| `POST` | `/run-travel-graph` | Execute the protected LangGraph travel workflow |
| `POST` | `/run-travel-multimodal` | Run the workflow with uploaded images, PDFs, audio, or video |
| `POST` | `/api/extract-text` | Extract and inspect text from uploaded media |
| `GET` | `/api/events` | Stream/query recent security telemetry events |
| `GET` | `/api/provenance`, `/api/graphchain` | Inspect session provenance ledger and GraphChain structure |

> [!IMPORTANT]
> When `APP_ENV=production`, `API_TOKEN` is mandatory and all data/mutating endpoints require `Authorization: Bearer <token>` or `X-API-Token: <token>`.

---

<a id="configuration"></a>
## Configuration

All runtime settings are loaded from environment variables in [config.py](config.py) (see [.env.example](.env.example) for the full template):

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | OpenAI API key for live agent execution |
| `APP_ENV` | `development` | `development` or `production` (enforces `API_TOKEN` and disables dev shortcuts) |
| `API_TOKEN` | *(empty)* | Shared bearer token protecting API endpoints; required in production |
| `ALLOWED_ORIGINS` | *(empty)* | Comma-separated CORS origin allow-list (same-origin only by default) |
| `STRICT_SECURITY` | `0` | Set to `1` to fail closed if a detector or extractor errors |
| `DETECTOR_BACKEND` | `distilbert` | Detector backend: `distilbert`, `promptguard2`, `deberta-pi`, `ensemble`, or `heuristic` |
| `DETECTOR_THRESHOLD` | `0.5` | Classification probability threshold for flagging injections |

---

<a id="training-and-testing"></a>
## Training & Testing

> [!NOTE]
> `datasets/`, `models/`, `results/`, and `plots/` are intentionally excluded from version control (see [.gitignore](.gitignore)). Without trained model weights, the runtime falls back to keyword heuristics unless `STRICT_SECURITY=1`.

### Train the Local Detector

```bash
pip install datasketch sentence-transformers
python scripts/build_benchmark.py
python scripts/build_multiturn_corpus.py
python scripts/build_finetune_corpus.py
python scripts/train_detector.py --base distilbert-base-uncased --out models/prompt_detector
```

### Run the Test Suite

```bash
python scripts/build_benchmark.py
DETECTOR_BACKEND=heuristic pytest -q
```

---

<a id="repository-structure"></a>
## Repository Structure

| Path | Description |
|---|---|
| [agents/](agents/) | LangGraph travel-booking workflow, tools, MCP sandbox, Chroma memory, and unprotected baseline |
| [sanitizers/](sanitizers/) | Five-point runtime hooks, detectors, trust engine, provenance, forensics, and output validator |
| [trust/](trust/) | GraphChain structural input mapper |
| [static/](static/) | Web dashboard and research telemetry UI |
| [scripts/](scripts/) | Dataset builders, detector training pipelines, judges, and evaluation runners |
| [tests/](tests/) | Automated unit, sandbox, multimodal, and trust-tier tests |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model, hardening controls, and documented residual risks |

---

<a id="security"></a>
## Security, Limitations & License

- **Security posture:** See [docs/SECURITY.md](docs/SECURITY.md) for the full threat model, application-layer hardening, and pipeline guarantees.
- **Limitations:** Prompt Checkpoint reduces prompt-injection risk but does not eliminate it. Novel obfuscations or paraphrases outside a detector's training distribution can still bypass screening, and benign imperative prompts may occasionally be flagged.
- **License:** Released under the [MIT License](LICENSE).
