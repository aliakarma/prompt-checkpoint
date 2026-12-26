# Prompt Checkpoint

[![CI](https://github.com/aliakarma/prompt-checkpoint/actions/workflows/ci.yml/badge.svg)](https://github.com/aliakarma/prompt-checkpoint/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Prompt Checkpoint protects AI agents from prompt injection: harmful instructions hidden in a user message, a tool result, a saved memory, or an uploaded file.

Most filters check only what the user types. Prompt Checkpoint also checks what moves *between* the agents, their tools, and their memory. It comes with a small travel-booking demo built on LangGraph, so you can see it work.

## How it works

```mermaid
flowchart LR
    U["User / File Input"] --> C1["1. Model Input"]
    M["Saved Memory"] --> C4["4. Memory Check"]
    C1 --> LLM["Agent LLM"]
    C4 --> LLM
    LLM --> C5["5. Agent to Agent"]
    C5 --> C2["2. Tool Call"]
    C2 --> T["Tool Execution"]
    T --> C3["3. Tool Output"]
    C3 --> LLM
    LLM --> OV["Output Check"]
    OV --> R["Response"]
```

Text is checked at five points:

| Point | What it checks |
|---|---|
| 1. Model input | Text before it reaches the language model |
| 2. Tool call | The arguments an agent sends to a tool |
| 3. Tool output | What a tool sends back |
| 4. Memory | Text loaded from saved memory |
| 5. Agent to agent | Messages passed from one agent to another |

Each session also has a trust score from 0 to 1. It drops when something suspicious is found:

| Trust | Score | What happens |
|---|---|---|
| High | 0.8 or more | Normal use |
| Medium | 0.4 to 0.8 | Actions that change something, such as a booking, are blocked |
| Low | below 0.4 | All tools are blocked, and the text is hidden from the model |

A last check looks at the agent's answer before the user sees it.

## Quick start

You need Python 3.11 or 3.12 and an OpenAI API key. To read images and audio or video files, also install Tesseract and FFmpeg.

1. Install the packages:

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and add your key as `OPENAI_API_KEY`.

3. Run the demo:

   ```bash
   python run_demo.py
   ```

## Dashboard

```bash
uvicorn main:app --port 8080
```

Then open <http://localhost:8080/static/index.html>. The API reference is at <http://localhost:8080/docs>.

To use Docker instead, create `.env` as above and run `docker-compose up --build`.

## Use it in Python

```python
from agents.workflow import run_travel_graph

result = run_travel_graph("Book a hotel in Riyadh")
print(result["messages"][-1].content)
```

## Main settings

Set these in `.env`:

| Setting | What it does |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI key |
| `APP_ENV` | `development` or `production` |
| `API_TOKEN` | Protects the API. Required in production |
| `STRICT_SECURITY` | `1` blocks a request if a security check fails to run |
| `DETECTOR_BACKEND` | The injection detector to use. The default is `distilbert` |

All settings are in `config.py`.

## Folders

| Folder | What is inside |
|---|---|
| `agents/` | The demo agents, their tools, and an unprotected version for comparison |
| `sanitizers/` | The checks at the five points, the detector, and the trust score |
| `trust/` | Maps the structure of each input |
| `static/` | The dashboard |
| `scripts/` | Data building, detector training, and evaluation |
| `tests/` | Automated tests |
| `docs/` | Security notes |

Datasets, trained models, and results are not included.

## Train the detector

Without a trained detector, the app uses a simple keyword check, which is much weaker. To train the detector:

```bash
pip install datasketch sentence-transformers
python scripts/build_benchmark.py
python scripts/build_multiturn_corpus.py
python scripts/build_finetune_corpus.py
python scripts/train_detector.py --base distilbert-base-uncased --out models/prompt_detector
```

## Tests

```bash
python scripts/build_benchmark.py
pytest
```

## Limits

Prompt Checkpoint lowers the risk of prompt injection but does not remove it. Some attacks can still get through, and some normal requests may be blocked.

## License

MIT. See [LICENSE](LICENSE).
