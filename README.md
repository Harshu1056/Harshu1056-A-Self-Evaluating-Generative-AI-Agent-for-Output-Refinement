# Self-Evaluating AI Agent for Output Refinement

A local web application that improves Large Language Model (LLM) responses through a **Generate-Critique-Improve** loop. Instead of returning the first answer immediately, the system generates a draft, critiques it using structured scores, refines it when needed, and returns the final response.

## What the Project Does

The system accepts a user query and optional document context. It uses three agent roles:

1. **Generator Agent** creates the first response.
2. **Critic Agent** evaluates the response using five quality criteria.
3. **Refiner Agent** improves the response using the Critic feedback.

The process stops when the response reaches the quality threshold or the maximum iteration limit is reached.

```text
User query or uploaded document
            |
            v
     React frontend
            |
            v
     FastAPI backend
            |
            v
 Generator Agent (Qwen3 4B)
            |
            v
     Initial response draft
            |
            v
  Critic Agent (Gemma3 4B)
            |
            v
 JSON critique and quality scores
            |
            +--> score >= 7.5 --> final response
            |
            +--> score < 7.5 --> Refiner Agent --> Critic Agent again
```

## Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| Frontend | React and Vite | User interface, response history, score and iteration display |
| Backend | Python and FastAPI | API endpoints, document extraction, pipeline orchestration |
| Local AI runtime | Ollama | Runs models locally without cloud APIs |
| Generator | `qwen3:4b` | Creates the initial response |
| Critic | `gemma3:4b` | Evaluates response quality and returns JSON feedback |
| Refiner | `qwen3:4b` | Revises the draft using critic feedback |
| Storage | Browser local storage and JSONL logs | Stores UI history, preferences, and model-call telemetry |

## Critic Evaluation Framework

The Critic scores each response from 0 to 10 using these criteria:

| Criterion | Question checked by the Critic |
|---|---|
| Accuracy | Is the answer factually, logically, mathematically, or programmatically correct? |
| Consistency | Do the explanation, reasoning, code, and conclusion agree with each other? |
| Completeness | Does the response cover all important requirements in the user query? |
| Clarity | Is the response readable, organized, and understandable? |
| Hallucination safety | Does the response avoid unsupported claims, invented facts, or fabricated citations? |

The overall quality score is calculated as the arithmetic mean:

```text
overall_score = (accuracy + consistency + completeness + clarity + hallucination_safety) / 5
```

The response is accepted when the overall score is at least `7.5`. Otherwise, the Refiner Agent receives the current response, issues, and suggestions for another revision.

> The Critic score is an LLM-based quality estimate. It is useful for internal quality control, but it is not external proof that every claim is true. Future extensions can add web retrieval, code execution, calculators, and document-grounded verification.

## Critique JSON Format

The Critic is prompted to return structured JSON similar to this:

```json
{
  "accuracy_score": 8.0,
  "consistency_score": 8.0,
  "completeness_score": 7.0,
  "clarity_score": 8.0,
  "hallucination_score": 7.0,
  "issues_found": [
    "The answer needs a clearer explanation of error handling."
  ],
  "suggestions": [
    "Add a concise explanation and an example."
  ],
  "overall_score": 7.6,
  "refinement_needed": false
}
```

`utils/scorer.py` validates and normalizes this output before the orchestrator uses it. Invalid or incomplete critique fields use safe fallback handling rather than causing an accidental acceptance.

## Dynamic Stopping Rules

| Setting | Default | Purpose |
|---|---:|---|
| Quality threshold | `7.5` | Accepts a response when the overall score meets the target |
| Maximum iterations | `5` | Prevents an infinite refinement loop |
| Generator temperature | `0.7` | Controls initial answer generation behavior |
| Critic temperature | `0.3` | Uses more stable evaluation behavior |
| Refiner temperature | `0.5` | Balances correction and response quality |

The code also supports optional evaluation controls through environment variables:

- `RETURN_BEST_SO_FAR=true` returns the highest-scoring candidate at the iteration cap.
- `MINIMUM_DIMENSION_GATE_ENABLED=true` enables a minimum individual-criterion score gate.
- `MINIMUM_DIMENSION_SCORE=<number>` sets the value for that gate.

## Requirements

### Hardware

- Windows 10 or Windows 11 recommended
- Intel Core i5 or equivalent processor
- At least 8 GB RAM; 16 GB or more recommended for smoother local inference
- About 20 GB free disk space for models, dependencies, logs, and the application
- GPU is optional but can improve local inference speed

### Software

- Python 3.10 or later
- Node.js 18 or later
- Ollama
- The models `qwen3:4b` and `gemma3:4b`

## Setup

### 1. Install and start Ollama

Install Ollama, then download the models:

```powershell
ollama pull qwen3:4b
ollama pull gemma3:4b
ollama serve
```

### 2. Install backend dependencies

From the `self_eval_agent` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Install frontend dependencies

```powershell
cd ui
npm install
cd ..
```

### 4. Start the backend

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8010
```

Backend API and Swagger documentation:

```text
http://127.0.0.1:8010/docs
```

### 5. Start the frontend

In a second terminal:

```powershell
cd ui
npm run dev -- --host 127.0.0.1 --port 5173
```

Open the frontend:

```text
http://127.0.0.1:5173
```

### Quick Start on Windows

`START_PROJECT.bat` starts Ollama, the FastAPI backend, and the React frontend in separate terminal windows.

```powershell
.\START_PROJECT.bat
```

## Configuration

The defaults are defined in `config.py`. Environment variables can override model and runtime settings.

```text
OLLAMA_BASE_URL=http://127.0.0.1:11434
GENERATOR_MODEL=qwen3:4b
CRITIC_MODEL=gemma3:4b
REFINER_MODEL=qwen3:4b
```

The model-call trace path can be changed with `OLLAMA_TRACE_PATH`.

## API Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/settings` | `GET` | Returns active model and pipeline settings |
| `/api/documents/extract` | `POST` | Extracts text from an uploaded supported document |
| `/api/run` | `POST` | Runs the pipeline synchronously |
| `/api/runs` | `POST` | Starts an asynchronous pipeline run |
| `/api/runs/{run_id}` | `GET` | Returns the current run status and result |
| `/api/runs/{run_id}/cancel` | `POST` | Requests cancellation of an active run |

## Supported Document Types

The document extraction endpoint supports:

```text
PDF, DOCX, XLSX, XLS, CSV, TXT, MD, JSON, and PPTX
```

Document text is extracted and used as additional context for the Generator and Critic. Legacy `.doc` files should be converted to `.docx` first.

## Project Structure

```text
self_eval_agent/
|- api.py                         FastAPI application and REST endpoints
|- main.py                        Command-line pipeline entry point
|- config.py                      Models, thresholds, temperatures, and trace settings
|- agents/
|  |- generator.py                Initial response generation role
|  |- critic.py                   Five-criterion JSON evaluation role
|  `- refiner.py                  Critique-guided response revision role
|- pipeline/
|  `- orchestrator.py             Generate-Critique-Improve control loop
|- utils/
|  |- ollama_client.py            Local Ollama model communication and call tracing
|  |- scorer.py                   Critique JSON validation and score calculation
|  `- logger.py                   Pipeline logging support
|- tests/
|  `- test_scorer.py              Scorer validation tests
|- evaluation/                    Evaluation helpers, pilot data, and workflow figure
|- ui/
|  |- src/App.jsx                 Main React application
|  |- src/components/             UI components
|  |- src/hooks/useRun.js         Frontend run-state hook
|  `- src/lib/                    Score and history helpers
`- START_PROJECT.bat              Windows startup helper
```

## Testing

Run scorer tests from the project directory:

```powershell
pytest tests/test_scorer.py
```

The included scorer tests cover valid and malformed Critic JSON, score normalization, required score fields, out-of-range values, and fallback behavior. End-to-end checks should additionally cover agent sequencing, cancellation, empty input, document extraction, and pipeline stopping behavior.

## Limitations

- The Critic is an LLM and may miss factual errors or give imperfect scores.
- Iterative refinement increases response time because it makes additional local model calls.
- The Refiner can only act on weaknesses identified clearly enough by the Critic.
- The current version focuses on text-based refinement.
- External fact verification, code execution, calculator checks, and trusted retrieval are future enhancements.

## Future Work

- Add web and document-grounded fact verification.
- Add code execution and test-case validation for programming tasks.
- Add calculator support for numerical tasks.
- Add domain-specific critics and scoring rubrics.
- Compare local models and evaluate with benchmark datasets and human reviewers.
- Improve inference speed through hardware acceleration, quantization, caching, and prompt optimization.

## License and Academic Use

This repository is intended for academic project work. Check the individual licenses of Ollama, Qwen, Gemma, React, FastAPI, and other dependencies before redistributing the system or using it commercially.
