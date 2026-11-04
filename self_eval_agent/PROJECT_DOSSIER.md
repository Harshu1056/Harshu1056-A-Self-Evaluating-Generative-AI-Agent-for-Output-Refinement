# Self-Evaluating AI Agent Project Dossier

## 1. Project Identity

Project name: Self-Evaluating Generative AI Agent for Output Refinement

Primary idea:
This project takes a user query, generates an answer, critiques that answer, and optionally refines it through one or more iterations until the answer becomes good enough or the loop decides that further improvement is not worth the cost.

Core pattern:
Generate -> Critique -> Improve

Current runtime stack:
- Backend: Python + FastAPI
- Frontend: React + Vite
- Local model runtime: Ollama
- Models currently intended for use:
  - Generator: `qwen3:4b`
  - Critic: `gemma3:4b`
  - Refiner: `qwen3:4b`

## 2. High-Level Architecture

The project is divided into five main layers:

1. Configuration layer
   Loads model names, thresholds, and loop behavior.

2. Agent layer
   Contains the generator, critic, and refiner logic.

3. Pipeline layer
   Orchestrates the sequence of calls and stop conditions.

4. Utility layer
   Provides logging, scoring, and Ollama communication.

5. Interface layer
   Exposes the pipeline through:
   - a FastAPI HTTP service
   - a React web interface
   - a CLI entry point

## 3. Full Directory Structure and Why Each Part Exists

### Root files

#### `config.py`
Purpose:
Central runtime configuration for the entire system.

Why it is used:
This file ensures that model names, temperatures, thresholds, and loop controls are not scattered across the codebase. That makes the project easier to tune and safer to modify.

Current responsibilities:
- loads environment variables with `dotenv`
- defines Ollama base URL
- defines default and role-specific model names
- defines temperatures for each role
- defines model roles, quality thresholds, evaluation ablations, and trace output

Important fields:
- `OLLAMA_BASE_URL`
  - default: `http://127.0.0.1:11434`
  - used by `utils/ollama_client.py`
- `OLLAMA_MODEL`
  - fallback model when role-specific models are not supplied
- `GENERATOR_MODEL`
- `CRITIC_MODEL`
- `REFINER_MODEL`
- `GENERATOR_TEMPERATURE`
- `CRITIC_TEMPERATURE`
- `REFINER_TEMPERATURE`
- `MAX_ITERATIONS`
- `QUALITY_THRESHOLD`
- `RETURN_BEST_SO_FAR` (default `false`; an evaluation ablation)
- `MINIMUM_DIMENSION_GATE_ENABLED` (default `false`; an evaluation ablation)
- `MINIMUM_DIMENSION_SCORE`
- `OLLAMA_TRACE_PATH`

Why this file matters:
Without this file, experimentation would require code edits in multiple places. With it, you can alter behavior by changing `.env` values or by editing a single source file.

#### `api.py`
Purpose:
FastAPI service that exposes the pipeline to the frontend.

Why it is used:
The React UI cannot directly call Python classes. This file acts as the bridge between browser requests and backend orchestration logic.

Endpoints:
- `GET /api/settings`
  - returns display settings for the UI
- `POST /api/run`
  - executes the pipeline for a given query

Internal parts:
- `FastAPI(...)`
  - creates the web app
- `CORSMiddleware`
  - allows the frontend on another local port to call the backend
- `RunRequest`
  - Pydantic request model for incoming query payload

Why this file matters:
It is the main integration layer between the user-facing UI and the AI loop.

#### `main.py`
Purpose:
Command-line interface entry point.

Why it is used:
Not every run has to happen through the browser. This file lets the project run in terminal mode for debugging and local experiments.

Current responsibilities:
- prints a banner
- prompts the user for input
- runs the orchestrator
- prints the initial response, intermediate iterations, final score, and final output
- handles keyboard interruption

Why this file matters:
It gives a simpler fallback interface and is very useful for testing backend logic without involving the browser.

#### `requirements.txt`
Purpose:
Python dependency manifest.

Current dependencies:
- `python-dotenv`
- `pydantic`
- `colorama`
- `fastapi`
- `uvicorn`
- `requests`

Why each dependency is used:
- `python-dotenv`
  - loads environment variables from `.env`
- `pydantic`
  - validates structured critique data and request bodies
- `colorama`
  - colorized terminal logging
- `fastapi`
  - backend API framework
- `uvicorn`
  - ASGI server for running FastAPI
- `requests`
  - HTTP client for talking to Ollama

Why this file matters:
It defines the minimum Python runtime requirements for the project.

#### `PROJECT_DOSSIER.md`
Purpose:
This documentation file.

Why it is used:
To give a full technical explanation of the project, including implementation reasoning and operational caveats.

#### `uvicorn.err.log` and `uvicorn.out.log`
Purpose:
Captured server startup logs from background process testing.

Why they exist:
They were used to diagnose startup issues with background server launches.

Risk note:
These can contain local diagnostics and should not be committed casually in a production repository.

### `.vscode`

#### `.vscode/tasks.json`
Purpose:
VS Code task automation for backend and frontend startup.

Why it is used:
It lets the user run the app from VS Code without remembering long commands.

Defined tasks:
- `Run Backend`
- `Run Frontend`

Why this file matters:
It improves developer experience and reduces launch mistakes.

### `agents`

This directory contains the role-based model workers.

#### `agents/__init__.py`
Purpose:
Marks `agents` as a Python package.

Why it is used:
Allows imports like `from agents.generator import GeneratorAgent`.

#### `agents/generator.py`
Purpose:
Generates the initial draft answer to the user query.

Why it is used:
The pipeline needs a first-pass answer before anything can be critiqued or refined.

Important internal pieces:
- `GeneratorAgent`
  - owns an `OllamaClient`
  - owns a `Logger`
- `generate(user_query: str) -> str`
  - sends a system prompt plus the user query
  - requests a model response
  - logs the result
  - raises `RuntimeError` on failure

Prompt design purpose:
The generator prompt explicitly tries to force:
- plain text
- directness
- reduced markdown noise
- no unnecessary headings
- no follow-up question

Why this file matters:
It defines the baseline quality and style of the first draft.

#### `agents/critic.py`
Purpose:
Evaluates the current answer and returns structured critique data.

Why it is used:
The project is self-evaluating, so it needs an internal evaluator that can score and explain weaknesses.

Important internal pieces:
- `CriticAgent`
- `critique(user_query, response) -> CritiqueResult`

What it sends to the model:
- original query
- response to evaluate
- scoring dimensions
- required JSON structure
- presentation quality criteria

Why the critic exists:
Without it, the loop has no basis for deciding:
- whether improvement is needed
- what exactly is wrong
- what should be fixed

Why this file matters:
It turns the pipeline from a simple generator into a self-reviewing system.

#### `agents/refiner.py`
Purpose:
Takes the original response plus the critique and produces an improved version.

Why it is used:
A critique alone is not enough. The system must operationalize the critique into a better answer.

Important internal pieces:
- `RefinerAgent`
- `refine(user_query, original_response, critique) -> str`

What it uses:
- the original query
- the previous response
- issues found
- suggested improvements
- the individual scores

Prompt design purpose:
The refiner prompt explicitly tries to:
- remove markdown clutter
- remove conversational filler
- remove repeated content
- improve scanability
- avoid unnecessary links

Why this file matters:
It is the "improve" step of the Generate-Critique-Improve loop.

### `pipeline`

#### `pipeline/__init__.py`
Purpose:
Marks `pipeline` as a Python package.

#### `pipeline/orchestrator.py`
Purpose:
Central execution engine for the full loop.

Why it is used:
This file is the heart of the project. It decides the order of calls, stores iteration history, and stops the loop under the right conditions.

Major constructs:
- `PipelineResult`
  - structured output of an entire run
- `PipelineOrchestrator`
  - coordinates all three agents

`PipelineResult` fields:
- `user_query`
- `initial_response`
- `iterations`
- `final_response`
- `total_iterations`
- `final_score`
- `improvement_log`

`run(user_query)` behavior:
1. generate initial response
2. critique it
3. if good enough, stop
4. otherwise refine it
5. repeat with dynamic stopping

Dynamic stopping logic currently implemented:
- stop if `critique.refinement_needed` is false
- stop if `overall_score >= QUALITY_THRESHOLD`
- stop if score improvement is too small
- stop if the refined answer is too similar to the previous answer
- stop at hard safety cap `MAX_ITERATIONS`

Why this file matters:
It defines the intelligence of the overall workflow, not just the intelligence of the individual models.

### `utils`

#### `utils/__init__.py`
Purpose:
Marks `utils` as a Python package.

#### `utils/logger.py`
Purpose:
Provides colored, safe console logging.

Why it is used:
The pipeline performs multiple steps and can produce verbose output. This logger keeps debugging readable.

Important functions:
- `log_step`
- `log_output`
- `log_score`
- `log_warning`
- `log_success`

Important implementation detail:
- `_safe_text(...)` converts output through `cp1252` fallback encoding

Why this matters:
Local model output may contain Unicode characters that can crash standard Windows terminal output. This utility prevents that.

#### `utils/scorer.py`
Purpose:
Defines the critique schema and parser.

Why it is used:
The critic is instructed to return JSON, but local models are imperfect. This file provides a safe, validated structure around the critic’s output.

Main parts:
- `CritiqueResult`
  - Pydantic model for critique data
- `_extract_json_block`
  - pulls JSON from raw model text or fenced code blocks
- `parse_critique_json`
  - converts raw text into `CritiqueResult`
  - falls back to a safe default if parsing fails

Why this file matters:
It protects the pipeline against malformed critic output.

#### `utils/ollama_client.py`
Purpose:
Minimal HTTP client for calling Ollama’s chat API.

Why it is used:
This project does not directly use OpenAI or LangChain now. It talks to the local Ollama runtime over HTTP.

Main method:
- `chat(model, temperature, messages) -> str`

Behavior:
- sends a POST request to `/api/chat`
- disables streaming
- returns only the final text content
- raises an error if the response is not text

Why this file matters:
It decouples model communication from agent logic. If another local model server is adopted later, the replacement work is mostly isolated here.

### `ui`

This directory contains the React frontend.

#### `ui/index.html`
Purpose:
Root HTML shell for the Vite application.

Why it is used:
Provides the document root where React mounts.

#### `ui/package.json`
Purpose:
Frontend dependency and script manifest.

Key scripts:
- `dev`
- `build`
- `preview`

Key dependencies:
- `react`
- `react-dom`

Key dev dependencies:
- `vite`
- `@vitejs/plugin-react`

Why this file matters:
It defines how the frontend is installed, served, and built.

#### `ui/package-lock.json`
Purpose:
Locks exact frontend dependency versions.

Why it is used:
Ensures more reproducible installs across environments.

#### `ui/vite.config.js`
Purpose:
Vite development server configuration.

Current settings:
- host: `127.0.0.1`
- port: `5173`

Why this file matters:
Controls the local frontend server behavior.

#### `ui/src/main.jsx`
Purpose:
React entry point.

Why it is used:
Mounts the root `App` component into the DOM.

#### `ui/src/App.jsx`
Purpose:
Main frontend logic and screen layout.

Why it is used:
This is the browser-side control room for the full system.

Major responsibilities:
- loads backend settings
- accepts user query
- triggers `/api/run`
- renders pipeline iteration details
- renders score dashboard
- renders improvement log
- handles keyboard shortcut `Ctrl+Enter`

Main state variables:
- `query`
- `settings`
- `activeTab`
- `result`
- `isRunning`
- `error`
- `openIterations`

Main helper components and functions:
- `ScoreBar`
- `MiniLineChart`
- `FinalScoreBars`
- `handleRun`
- `handleQueryKeyDown`
- `toggleIteration`

Why this file matters:
It is the full user-facing workflow for the app.

#### `ui/src/styles.css`
Purpose:
Controls all visual presentation for the React UI.

Why it is used:
Separates style from logic and defines a custom interface rather than default browser styling.

Main design features:
- split sidebar + main content layout
- cards for iteration display
- charts and bars for scores
- mobile responsive behavior
- custom color palette and gradients

Why this file matters:
It directly affects usability, readability, and perceived polish.

#### `ui/dist`
Purpose:
Production build artifacts.

Contents:
- compiled HTML
- bundled JS
- bundled CSS

Why it exists:
Generated by `vite build`.

Risk note:
Usually generated artifacts do not need hand editing.

#### `ui/node_modules`
Purpose:
Installed frontend packages.

Why it exists:
Local dependency tree for React and Vite.

Risk note:
This is generated content, not authored project logic.

### `__pycache__` folders

Purpose:
Python bytecode cache.

Why they exist:
Created automatically by Python for import acceleration.

Risk note:
Generated files, usually not important for source understanding.

## 4. Model Selection and Why Each Model Was Chosen

Before discussing individual role assignment, one fact must be stated clearly:

This project does not train large language models from scratch, and it does not fine-tune model weights inside this repository.

The project uses pretrained local models served by Ollama, and the contribution of this repository is the system wrapped around those models:
- prompt design
- role separation
- orchestration logic
- dynamic iteration control
- critique parsing
- frontend visualization

### 4.1 Training Information of the Models

#### Are the models trained in this project?
No.

This project does not include:
- pretraining pipelines
- supervised fine-tuning pipelines
- reinforcement learning from human feedback pipelines
- LoRA or adapter training
- custom checkpoint generation
- gradient updates on model parameters

So from an engineering point of view, this repository is an inference-time orchestration system, not a model-training framework.

#### What kind of model usage is happening here?
The project performs inference only.

That means the system:
- sends prompts to a model
- receives a text response
- critiques the response
- refines the response
- stops when quality conditions are satisfied

It does not change the underlying neural weights of `qwen3:4b` or `gemma3:4b`.

#### Then what is the project actually improving?
The project improves output quality through system-level design rather than model retraining. Improvement comes from:
- structured prompts
- separate model roles
- iterative feedback
- response scoring
- stopping logic

This is an important academic distinction:

Model training:
- changes model parameters

This project:
- changes model behavior through orchestration and prompting

### 4.2 Important Model Facts for This Project

The most relevant model properties in this project are:
- parameter scale
- quantized size on disk
- ability to run on local hardware
- formatting discipline
- critique quality
- rewrite quality
- speed under repeated calls
- stability across iterations

For this project, practical usability matters as much as raw intelligence because the system may call models multiple times for a single user query.

### 4.3 Model Runtime Constraints

The target hardware for this project is limited compared with server-grade AI infrastructure.

Important operational constraints:
- 4 GB VRAM makes large models impractical
- 16 GB RAM limits how comfortably multiple models can be swapped
- iterative refinement multiplies inference cost
- using different models for different roles improves specialization but may increase latency

Because of this, the chosen models are not "best in the world" models. They are the best realistic local models for this machine's constraints.

### Generator model: `qwen3:4b`
Why it is used:
- lighter than some alternatives
- good general instruction following
- more comfortable on your hardware for initial drafting

Expected role:
- produce a decent first answer quickly

Merit:
- faster response generation on limited hardware

Demerit:
- may be verbose or stylistically messy without strong prompting

Important technical notes:
- used only for inference
- not fine-tuned inside this repository
- selected for drafting and rewriting efficiency
- suitable for repeated local calls where latency matters
- more dependent on prompt constraints for output cleanliness

### Critic model: `gemma3:4b`
Why it is used:
- intended to act as a stronger reviewer for structure and quality
- the critic role benefits from consistency and slightly stricter judgment

Expected role:
- score the response
- identify issues
- recommend improvements

Merit:
- better at acting like an evaluator than using the same lightweight draft-oriented model for everything

Demerit:
- model swapping through Ollama can slow the loop on 4 GB VRAM

Important technical notes:
- used as a prompted evaluator, not as a trained scoring classifier
- critique quality depends on JSON compliance and prompt discipline
- more valuable for quality review than for cheapest possible latency
- useful because the critic role benefits from stricter wording and structured judgment

### Refiner model: `qwen3:4b`
Why it is used:
- lighter model for rewriting and cleanup
- keeps the improve step from becoming too expensive

Expected role:
- rewrite the current answer using the critique

Merit:
- reasonable speed for iterative rewriting

Demerit:
- may occasionally preserve some unwanted style unless the prompt is strict

Important technical notes:
- also used only for inference
- chosen because refinement can happen more than once
- lower runtime cost helps keep the total pipeline usable on local hardware
- quality depends on how well the model can transform critique feedback into cleaner text

### 4.4 Important Information About the Models That Should Be Explicitly Understood

1. The models are external pretrained models
   - they are not authored by this repository

2. The project does not permanently learn from user interactions
   - each run is processed independently unless additional persistence is added later

3. The system performs prompt-based specialization
   - one model can act differently depending on whether it is prompted as a generator, critic, or refiner

4. Critique scores are model-generated judgments
   - they are useful signals, not guaranteed truth

5. The overall quality depends on both model capability and workflow design
   - a strong model with weak orchestration can still perform poorly
   - a moderate local model can perform well if prompts and loop logic are strong

6. Multi-model use is a design choice, not a requirement
   - this project supports both one-model and multi-model configurations

7. The project currently has no automated benchmark harness
   - model selection is based on practical experimentation and observed behavior on the target machine

### 4.5 Important Model-Related Limitations

The project does not currently provide:
- fine-tuning datasets
- training logs
- evaluation datasets with ground-truth references
- reward models
- preference optimization
- memory-based continual learning
- retrieval grounding
- citation verification
- semantic judge verification against an external authority

This defines the current scope properly:

The project is a local, iterative, prompt-driven AI refinement system, not a full end-to-end model development and training platform.

### Why not use one model for everything?

One-model configuration is simpler and often more stable, but separate roles can sometimes produce better specialization:
- generator drafts
- critic judges
- refiner rewrites

This project supports both:
- one-model fallback via `OLLAMA_MODEL`
- role-specific override via `GENERATOR_MODEL`, `CRITIC_MODEL`, `REFINER_MODEL`

## 5. Sensitive Information in This Project

This section is important.

### Sensitive information that may exist or be introduced

1. Environment variables
   - `.env` can contain runtime configuration
   - if extended later, it could contain tokens, URLs, or credentials

2. User queries
   - every query entered by the user can be sensitive
   - examples: personal data, company data, internal prompts, confidential text

3. Model outputs
   - generated and refined responses may reproduce sensitive user input
   - critique logs may also expose the same content in structured form

4. Logs
   - console logs can contain:
     - user prompts
     - generated answers
     - critique JSON
     - runtime error details

5. Local API surface
   - backend runs on localhost, which is safer than public exposure
   - if the host is changed from `127.0.0.1` to `0.0.0.0`, it can become network-exposed

6. Ollama endpoint
   - current default `http://127.0.0.1:11434` is local-only
   - if redirected to a remote host, data may leave the machine

7. Build and server diagnostics
   - `uvicorn.err.log` and `uvicorn.out.log` may expose runtime information

### Sensitive design areas

1. `api.py`
   - direct execution endpoint for arbitrary user prompts

2. `utils/ollama_client.py`
   - any request content sent here reaches the model runtime

3. `utils/logger.py`
   - intentionally prints content to terminal

4. `pipeline/orchestrator.py`
   - stores and returns all intermediate responses and critiques

5. `ui/src/App.jsx`
   - displays full critique JSON and full iteration history in the browser

### Security merits

- local-first runtime
- localhost binding for frontend and backend
- no external paid API dependency in current version
- no hardcoded secret in source files observed

### Security weaknesses

- no authentication on backend endpoints
- no access control on local API
- no prompt redaction
- no log redaction
- no request rate limiting
- no encrypted storage or secure audit trail
- frontend exposes full critique details that may be noisy or sensitive

## 6. Merits of the Project

1. Clear modular architecture
   - agents, pipeline, utilities, UI, and API are separated cleanly

2. Local AI inference
   - no dependency on cloud APIs for normal use

3. Human-readable iteration history
   - useful for education, debugging, and explainability

4. Dynamic stopping
   - more efficient than blindly doing a fixed number of loops

5. Strong experimentation potential
   - easy to swap models, thresholds, and prompts

6. Good interface coverage
   - CLI plus browser UI

7. Fault tolerance in critique parsing
   - malformed critic output does not crash the whole pipeline immediately

8. Prompt specialization
   - generator, critic, and refiner are guided differently

9. Frontend observability
   - the user can inspect raw critique JSON, scores, and iteration outputs

10. Developer convenience
   - VS Code tasks simplify startup

## 7. Demerits of the Project

1. Slow on low-memory hardware
   - switching between `qwen3:4b` and `gemma3:4b` can be expensive on 4 GB VRAM

2. Critique quality depends heavily on prompt compliance
   - local models may not always return perfect JSON or reliable judgments

3. No semantic similarity measurement
   - no semantic-similarity early-stop rule is currently implemented

4. Limited scoring sophistication
   - the critic invents scores; there is no external verification

5. No persistence layer
   - no database for saving sessions, prompts, or results

6. No streaming UX
   - backend waits for full answer before returning, so the UI can appear stuck during long runs

7. No authentication or multi-user protection
   - acceptable for a local prototype, weak for shared environments

8. Focused scorer regression tests
   - `tests/test_scorer.py` covers valid, 0-100, out-of-range, null, missing-score, and prose-only critic output

9. Local API configuration
   - the default backend URL is `http://127.0.0.1:8010`; a Vite environment override can replace it

10. Logs can be verbose and expose content
   - useful for debugging, but risky for privacy

11. The critic can be stylistically overconfident
   - a local model can produce critique that sounds precise even when it is not

12. No source citation enforcement
   - answers may still contain unsupported claims

## 8. Detailed End-to-End Execution Flow

1. User enters a prompt in the React UI or CLI.
2. Frontend sends query to `POST /api/run`.
3. FastAPI validates the request using `RunRequest`.
4. `PipelineOrchestrator.run(...)` starts.
5. Generator model creates initial response.
6. Critic model scores the response and suggests fixes.
7. Orchestrator checks stop conditions.
8. If the five-score mean is below the threshold, or an enabled minimum-dimension gate fails:
   - refiner model rewrites the answer
   - the revised candidate returns to the Critic
   - the loop continues until acceptance or the five-pass safety cap
9. Final `PipelineResult` is returned to frontend.
10. React renders:
   - pipeline view
   - score dashboard
   - improvement log
   - final response

## 8A. Orchestration System: Complete Explanation

This section explains the orchestration system in full detail because it is the most important engineering component in the project.

### 8A.1 What the orchestration system is

The orchestration system is the decision-making controller that manages all AI role interactions.

In this project, the orchestration system is primarily implemented in:
- [orchestrator.py](D:\ai_agent\self_eval_agent\pipeline\orchestrator.py)
- [config.py](D:\ai_agent\self_eval_agent\config.py)
- [api.py](D:\ai_agent\self_eval_agent\api.py)

It is responsible for:
- selecting the order of execution
- moving data from one agent to another
- deciding whether another iteration is useful
- preventing infinite or wasteful loops
- returning structured results to the frontend

Without orchestration, the project would just be three disconnected model calls.

### 8A.2 Why orchestration is necessary

Large language models do not naturally coordinate themselves across multiple steps. If a system wants to:
- generate
- self-evaluate
- revise
- stop intelligently

then a control layer is required.

That control layer is the orchestration system.

Its job is not to generate language directly. Its job is to manage the logic of when, why, and how generation happens.

### 8A.3 Main orchestration components

#### `PipelineOrchestrator`
This is the central class that runs the whole loop.

Its internal dependencies:
- `GeneratorAgent`
- `CriticAgent`
- `RefinerAgent`
- `Logger`

It acts as the executive controller of the project.

#### `PipelineResult`
This dataclass stores the final structured outcome of the whole run.

Fields stored:
- `user_query`
- `initial_response`
- `iterations`
- `final_response`
- `total_iterations`
- `final_score`
- `improvement_log`

This object is important because it preserves not only the final answer, but also the reasoning trail of how that answer evolved.

### 8A.4 Exact orchestration workflow

The orchestration workflow is:

1. Receive query
2. Call generator
3. Store initial response
4. Call critic on current response
5. Read score and critique data
6. Evaluate stop conditions
7. If stop condition is satisfied, return result
8. Otherwise call refiner
9. Compare refined response with previous response
10. Update iteration history and logs
11. Repeat until stopping criteria are met

This means the orchestrator is effectively a loop controller plus a decision engine.

### 8A.5 Data flowing through the orchestration system

The orchestrator touches nearly all important data in the project.

#### Inputs handled by orchestration
- raw user query
- current response
- critique object
- model score values
- iteration configuration values

#### Outputs produced by orchestration
- final response
- iteration history
- final score
- stop reason through improvement logs

#### Intermediate values used internally
- current candidate response
- optional best-scoring candidate for the `RETURN_BEST_SO_FAR` evaluation ablation
- structured critique and the recomputed five-score mean

### 8A.6 Dynamic stopping logic inside orchestration

The orchestration system uses dynamic stopping instead of blindly repeating a fixed count.

#### Current stop conditions

1. the recomputed five-score mean reaches `QUALITY_THRESHOLD`
2. when enabled, every individual dimension also reaches `MINIMUM_DIMENSION_SCORE`
3. the system reaches `MAX_ITERATIONS`, a hard cap of five critique/refine passes

After the cap, the system performs one final Critic evaluation. By default it returns the latest response; the opt-in `RETURN_BEST_SO_FAR` ablation returns the highest-scoring evaluated response instead. Invalid, missing, null, or out-of-range critique scores trigger a conservative fallback score of 5.0 and request refinement. A consistently 0-100 rubric is rescaled to 0-10 before validation.

### 8A.7 Why the orchestration system is important academically

From a project perspective, the orchestration system is where the "agentic" behavior lives.

The models themselves are pretrained black-box components. The repository's original contribution is mainly in how those components are coordinated.

So if someone asks what makes this project different from just calling a local model once, the answer is:

The orchestration system adds:
- role separation
- self-critique
- revision control
- dynamic stopping
- explainable iteration history

### 8A.8 Sensitive information handled by the orchestration system

This is one of the most sensitive parts of the project because orchestration centrally processes and stores all important content.

#### Sensitive data directly handled

1. User query
   - may contain personal, academic, or confidential information

2. Generated answer
   - may reproduce or transform sensitive user input

3. Critique output
   - may quote or restate the response in structured form

4. Improvement log
   - may describe weaknesses and changes in ways that reveal the original content

5. Final response
   - may still contain confidential or private information derived from the input

#### Sensitive operational behavior

The orchestrator stores all iteration content in memory during a run. This means:
- the original response remains accessible
- the critique remains accessible
- all refined responses remain accessible
- improvement history remains accessible

If additional logging, persistence, or telemetry were added carelessly, this could become a privacy risk.

### 8A.9 Security risks inside orchestration

1. Full intermediate retention
   - every iteration is stored in `iterations`
   - useful for transparency, but increases exposure surface

2. No content redaction
   - prompts and responses are not masked

3. No field-level access control
   - all returned critique data is visible to the frontend

4. No confidentiality tiering
   - system treats all prompts the same, whether trivial or sensitive

5. No secure persistence model
   - data is kept in-memory for the request lifecycle, but if later persisted, extra controls would be needed

6. Critique duplication effect
   - one sensitive input can appear multiple times:
     - in original response
     - in critique issues
     - in suggestions
     - in refined response

### 8A.10 Merits of the orchestration system

1. Clear control flow
   - easy to understand and debug

2. Strong modular separation
   - agents remain independent

3. Dynamic stopping
   - more efficient than static looping

4. High observability
   - every iteration can be shown to the user

5. Easy configuration
   - thresholds and model roles are centralized

6. Flexible model routing
   - supports one-model and multi-model use

### 8A.11 Demerits of the orchestration system

1. Latency can become high
   - each iteration requires multiple model calls

2. Critique-driven loops can amplify bad judgment
   - if the critic is weak, the loop may optimize for the wrong thing

3. Text similarity is shallow
   - string similarity is not true semantic similarity

4. No asynchronous streaming stages
   - UI must wait for the backend response

5. No retry logic for transient model errors
   - failures are surfaced directly rather than gracefully retried

6. No explicit stop-reason field in the final schema
   - stop reasons are currently inferred from `improvement_log`

### 8A.12 Future improvements specifically for orchestration

1. Add explicit `stop_reason` to `PipelineResult`
2. Add retry logic for model call failures
3. Add per-stage timing metrics
4. Add semantic similarity using embeddings
5. Add token budget awareness
6. Add stage-wise streaming to the UI
7. Add redaction rules for sensitive content
8. Add benchmarking and evaluation harnesses

## 9. Why Each Major Design Choice Was Used

### Why FastAPI?
- simple and clean for local JSON APIs
- automatic request parsing through Pydantic
- works well with React as a separate frontend

### Why React + Vite?
- quick development feedback
- clean component structure
- easy stateful UI for tabs, charts, and logs

### Why Ollama?
- local model serving
- easy model switching
- avoids external API costs

### Why three role-based agents?
- clearer responsibility boundaries
- easier experimentation with model specialization
- easier to understand conceptually

### Why dynamic iteration?
- reduces wasted computation
- stops when quality stops improving
- more realistic than a hardcoded fixed-loop design

### Why Pydantic for critique parsing?
- validates structure
- provides safer handling of imperfect model outputs

### Why keep CLI and web UI both?
- CLI helps debugging
- web UI helps demonstration and exploration

## 9A. Complete Information About Ollama in This Project

This section explains Ollama in complete detail because it is one of the most important infrastructure components in the project.

### 9A.1 What Ollama is

Ollama is the local model runtime used by this project.

It is not the language model itself.

It is the software layer that:
- stores local models
- loads them into memory
- serves them through an API
- executes inference requests
- returns generated responses

In simple terms:
- Ollama is the model runner
- `qwen3:4b` and `gemma3:4b` are the actual models
- the Python backend is the orchestration layer that decides how to use those models

### 9A.2 Why Ollama was chosen for this project

Ollama was selected because this project is designed for local execution.

Main reasons:
- avoids dependency on external paid APIs
- supports local model experimentation
- improves privacy compared with cloud-only usage
- provides a simple HTTP interface
- allows role-specific model selection
- fits the academic and prototype nature of this project

For this project, Ollama is especially useful because the pipeline makes repeated model calls during:
- generation
- critique
- refinement

Without a local runtime like Ollama, this loop would either depend on external APIs or require a more complex custom serving setup.

### 9A.3 How Ollama is used in this project

The project talks to Ollama through:
- [ollama_client.py](D:\ai_agent\self_eval_agent\utils\ollama_client.py)
- [config.py](D:\ai_agent\self_eval_agent\config.py)

Current default Ollama base URL:

```text
http://127.0.0.1:11434
```

This means the backend communicates with a locally running Ollama service over HTTP.

The request flow is:

1. User enters query in React UI or CLI
2. Backend receives the query
3. `PipelineOrchestrator` calls one of the agents
4. Agent calls `OllamaClient.chat(...)`
5. `OllamaClient` sends a POST request to Ollama's `/api/chat`
6. Ollama runs the selected model locally
7. Ollama returns generated text
8. Backend continues the loop

### 9A.4 What Ollama actually does at runtime

At runtime, Ollama handles:
- model loading
- memory allocation
- inference execution
- request/response processing
- model switching when different roles use different models

This is important because the backend itself does not contain model weights or inference logic. The backend only issues requests and receives text output.

### 9A.5 Models currently used through Ollama

The project currently uses the following downloaded local models:
- `qwen3:4b`
- `gemma3:4b`

Recommended role mapping:
- Generator: `qwen3:4b`
- Critic: `gemma3:4b`
- Refiner: `qwen3:4b`

These are not hardcoded permanently. They can be changed through environment variables.

### 9A.6 Ollama configuration in this project

Key configuration values:

- `OLLAMA_BASE_URL`
  - address of the local Ollama server

- `OLLAMA_MODEL`
  - fallback shared model for all roles

- `GENERATOR_MODEL`
  - model used by generator

- `CRITIC_MODEL`
  - model used by critic

- `REFINER_MODEL`
  - model used by refiner

This design supports:
- one-model mode
- separate-model mode

### 9A.7 Important advantages of Ollama in this project

1. Local-first execution
   - prompts and outputs stay on the machine unless the setup is changed

2. No cloud API cost
   - once models are downloaded, usage does not depend on token billing

3. Easier experimentation
   - model roles can be changed quickly

4. Good fit for academic prototypes
   - simple to explain and easy to run locally

5. Simple backend integration
   - the API is straightforward enough to call with `requests`

6. Model independence from frontend
   - frontend does not need to know model-serving details

### 9A.8 Important limitations of Ollama in this project

1. Performance depends heavily on local hardware
   - weak hardware means slow response times

2. Multi-model role switching can increase latency
   - generator, critic, and refiner may use different models
   - Ollama may need to swap loaded models

3. Small local models have quality limits
   - they may hallucinate
   - they may produce weak critique
   - they may ignore formatting instructions

4. Long iterative workflows increase runtime
   - one user query may require several Ollama calls

5. Background inference is still local-resource-intensive
   - CPU, RAM, and GPU pressure can all increase

### 9A.9 Sensitive information related to Ollama

This section is very important.

Ollama is local, but it still handles sensitive content.

#### Sensitive content sent to Ollama

1. User queries
2. Generated answers
3. Critique prompts
4. Critique JSON requests
5. Refiner instructions
6. Previous model outputs

This means that for one user query, Ollama may receive multiple versions of the same information.

#### Why this matters

Even though the runtime is local:
- sensitive prompts are still transmitted over local HTTP
- prompts are still present in process memory
- outputs are still present in backend memory
- logs may indirectly expose model-related content

#### Important safety note

If `OLLAMA_BASE_URL` is ever changed from localhost to a remote endpoint, then user data may no longer stay on the same machine.

So from a privacy perspective, the value of `OLLAMA_BASE_URL` is sensitive operational configuration.

### 9A.10 Security considerations specific to Ollama

1. Localhost binding is safer than public network exposure
2. No backend authentication means any local process could call the API if not otherwise restricted
3. Ollama requests contain raw prompt content
4. Model outputs can reflect or transform confidential input
5. Multi-stage prompting increases duplication of sensitive content in memory

### 9A.11 Why Ollama is central to the success of this project

The project is a self-evaluating loop, not a single prompt-response system.

That means the model runtime must support repeated local execution reliably.

Ollama is central because it makes the following possible:
- local generation
- local critique
- local refinement
- switching models by role
- privacy-preserving experimentation

Without Ollama, the rest of the system would lose its local-first character.

### 9A.12 Engineering interpretation of Ollama in this project

In this project, Ollama should be understood as infrastructure, not merely as a tool.

It plays the role of:
- inference server
- model host
- local AI execution environment

The project code is built around the assumption that Ollama is available and stable. That makes it a foundational dependency of the current design.

## 9B. Complete Information About FastAPI in This Project

This section explains FastAPI in complete detail because it is the main backend framework used by the project.

### 9B.1 What FastAPI is

FastAPI is the Python web framework used to expose the pipeline as a local HTTP API.

It is not the model runtime, and it is not the orchestration system itself.

Its role is to:
- receive requests from the frontend or CLI-integrated clients
- validate incoming data
- call backend logic
- return structured JSON responses

In this project, FastAPI is the communication bridge between:
- the React frontend
- the Python orchestration layer

### 9B.2 Why FastAPI was chosen

FastAPI was chosen because it is a strong fit for local AI service backends.

Main reasons:
- simple API creation
- clean Python syntax
- built-in request validation through Pydantic
- easy JSON response handling
- very suitable for frontend-backend separation
- lightweight enough for a local prototype

For this project, FastAPI is especially useful because the frontend needs a clear way to:
- fetch current settings
- submit a user query
- receive the full iteration result

### 9B.3 Where FastAPI is implemented in this project

FastAPI is implemented in:
- [api.py](D:\ai_agent\self_eval_agent\api.py)

Core objects used there:
- `FastAPI(...)`
- `CORSMiddleware`
- `RunRequest`

### 9B.4 FastAPI application structure in this project

The backend app is created as:

```python
app = FastAPI(title="Self-Evaluating AI Agent API")
```

This creates the backend service container.

Then CORS middleware is attached so that the React frontend running on another local port can communicate with it.

### 9B.5 FastAPI endpoints in this project

The project currently exposes two main endpoints.

#### `GET /api/settings`
Purpose:
Returns current runtime configuration to the frontend.

Returned information includes:
- max iterations
- quality threshold
- generator model
- critic model
- refiner model

Why it is used:
The React UI displays these values in the settings panel so the user can see which configuration is active.

#### `POST /api/run`
Purpose:
Runs the full Generate-Critique-Improve pipeline.

Input:
- JSON body with a `query` field

Process:
- validate request body
- instantiate the orchestrator
- run the pipeline
- return full pipeline result

Output:
- user query
- initial response
- iteration history
- final response
- total iterations
- final score
- improvement log

### 9B.6 Request model validation with FastAPI

FastAPI uses Pydantic in this project through:
- `RunRequest`

This validates that the incoming request contains the expected structure before the pipeline is executed.

Why this matters:
- reduces malformed input handling errors
- keeps endpoint contracts clear
- improves reliability of frontend-backend communication

### 9B.7 FastAPI request-response flow in this project

Detailed flow:

1. User types query in the React UI
2. Frontend sends `POST /api/run`
3. FastAPI receives the request
4. Pydantic validates the body
5. FastAPI handler calls `PipelineOrchestrator().run(...)`
6. Orchestrator performs generation, critique, and refinement
7. Result is converted into JSON-compatible structure
8. FastAPI returns that JSON to the frontend
9. React renders the result

For settings:

1. Frontend loads
2. React calls `GET /api/settings`
3. FastAPI returns config values
4. Frontend displays them in the sidebar

### 9B.8 Why FastAPI is important in the architecture

FastAPI is important because it decouples the user interface from the core AI logic.

Without FastAPI:
- the React frontend could not directly use Python classes
- the UI would require a completely different integration strategy

With FastAPI:
- the Python pipeline remains modular
- the frontend remains independent
- the API contract stays simple

This is a good architectural separation for maintainability.

### 9B.9 Sensitive information handled by FastAPI

FastAPI is one of the most sensitive parts of the project because it is the official entry and exit point for user data.

Sensitive information passing through FastAPI includes:
- raw user query
- initial model response
- all intermediate responses
- critique scores
- issues found
- suggestions
- final response
- improvement log

This means FastAPI endpoints can expose nearly the full internal state of a run.

### 9B.10 Security considerations for FastAPI in this project

Current security strengths:
- runs on localhost by default
- frontend also uses localhost
- no public internet dependency is required for normal operation

Current security weaknesses:
- no authentication
- no authorization
- no rate limiting
- no content redaction
- no audit-level access control
- permissive CORS configuration

Important note about CORS:

The project currently allows:
- all origins
- all methods
- all headers

This is convenient for development, but it is not ideal for hardened deployment.

### 9B.11 Why CORS middleware is used

The frontend runs on one local port and the backend runs on another.

Example:
- frontend: `127.0.0.1:5173`
- backend: `127.0.0.1:8010`

Browsers block many cross-origin requests by default. `CORSMiddleware` is used so the React app can communicate with the FastAPI backend.

Why it matters:
- without CORS handling, the browser frontend would fail to call the backend

### 9B.12 FastAPI operational behavior in this project

FastAPI is usually run through Uvicorn using a command like:

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8010 --reload
```

Important runtime details:
- `api:app` points to the FastAPI app object
- `--host 127.0.0.1` keeps it local
- `--port 8010` defines the backend port
- `--reload` helps development by restarting on source changes

### 9B.13 Merits of FastAPI in this project

1. Simple and readable backend code
2. Strong compatibility with Pydantic
3. Easy JSON API construction
4. Good fit for frontend integration
5. Lightweight for local development
6. Clear separation from UI and model runtime

### 9B.14 Demerits of FastAPI in this project

1. No built-in protection has been added in this project for sensitive requests
2. The current implementation exposes full intermediate results
3. No async streaming response is implemented yet
4. No job queue or background task management is used
5. No session persistence is currently attached to the API

### 9B.15 Future FastAPI improvements

1. Add authentication if the backend is ever exposed beyond localhost
2. Restrict CORS to trusted origins only
3. Add rate limiting
4. Add request logging with redaction
5. Add streaming progress endpoints
6. Add health-check and diagnostics endpoints
7. Add explicit error schema for frontend reliability
8. Add persistence-backed run history

## 10. Operational Notes

### Backend launch
Typical command:

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8010 --reload
```

### Frontend launch

```powershell
cd ui
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

### Role-specific model launch configuration

```powershell
$env:GENERATOR_MODEL="qwen3:4b"
$env:CRITIC_MODEL="gemma3:4b"
$env:REFINER_MODEL="qwen3:4b"
python -m uvicorn api:app --host 127.0.0.1 --port 8010 --reload
```

## 11. What Is Most Important to Remember About This Project

This project is not just a chatbot.

It is a local iterative reasoning-and-rewriting system with:
- role-specific prompting
- structured self-critique
- dynamic refinement control
- a visualization layer for the whole loop

Its biggest strengths are transparency, modularity, and local execution.

Its biggest weaknesses are speed, model inconsistency, and lack of hard guarantees around truthfulness and formatting.

## 12. Recommended Future Improvements

1. Add automated tests for orchestrator behavior.
2. Add streaming status updates to the UI.
3. Add editable model selection in the settings panel.
4. Add configurable thresholds from the frontend.
5. Add semantic similarity instead of plain text similarity.
6. Add response post-processing to strip leftover markdown noise.
7. Add authentication if exposed beyond localhost.
8. Add session persistence and exportable reports.
9. Add prompt templates in separate files instead of hardcoding them in Python.
10. Add benchmark queries to compare model combinations objectively.
