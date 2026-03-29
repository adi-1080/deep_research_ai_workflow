# DeepDive — Technical Architecture Documentation

> **Version:** 0.1.0  
> **Last Updated:** March 30, 2026  
> **Platform:** Windows (Python ≥ 3.10)  
> **Package Manager:** [uv](https://github.com/astral-sh/uv)

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Directory Structure](#4-directory-structure)
5. [Core Module Breakdown — main.py](#5-core-module-breakdown--mainpy)
   - 5.1 [Core Setup & Logging](#51-core-setup--logging)
   - 5.2 [Robustness & Resilience Logic](#52-robustness--resilience-logic)
   - 5.3 [AI Model Gateway (OpenRouter)](#53-ai-model-gateway-openrouter)
   - 5.4 [NotebookLM Browser Automation](#54-notebooklm-browser-automation)
   - 5.5 [CrewAI Tool Definitions](#55-crewai-tool-definitions)
   - 5.6 [CrewAI Agent Definitions](#56-crewai-agent-definitions)
   - 5.7 [Task & Workflow Orchestration](#57-task--workflow-orchestration)
   - 5.8 [Execution Pipeline](#58-execution-pipeline)
6. [Data Flow & Pipeline Diagram](#6-data-flow--pipeline-diagram)
7. [Supporting Scripts](#7-supporting-scripts)
   - 7.1 [check_readiness.py](#71-check_readinesspy)
   - 7.2 [hello_world_workflow.py](#72-hello_world_workflowpy)
   - 7.3 [init_env.bat](#73-init_envbat)
8. [Configuration & Environment](#8-configuration--environment)
9. [Output Artifacts](#9-output-artifacts)
10. [Error Handling & Fault Tolerance](#10-error-handling--fault-tolerance)
11. [Security Considerations](#11-security-considerations)
12. [Known Limitations & Future Work](#12-known-limitations--future-work)

---

## 1. System Overview

**DeepDive** is an autonomous, multi-agent research engine that:

1. **Queries multiple frontier AI models** (GPT-4o, Gemini 2.5 Flash, Grok 4.1 Fast, DeepSeek R1) on a user-specified research topic via the [OpenRouter](https://openrouter.ai) unified API.
2. **Synthesizes** the raw responses into a single, cohesive markdown report.
3. **Publishes** the final report to [Google NotebookLM](https://notebooklm.google.com/) via headless browser automation for audio/video overview generation.

The entire pipeline is orchestrated by **CrewAI** agents operating in a sequential, two-phase workflow with automatic fallback safeguards.

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER (CLI)                                  │
│                   python main.py --topic "..."                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      ORCHESTRATION LAYER                            │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  CrewAI  (Process.sequential)                                │   │
│  │                                                              │   │
│  │  Phase 1:                                                    │   │
│  │  ┌──────────────────┐     ┌───────────────────────┐          │   │
│  │  │  Lead Researcher │────▶│  Data Synthesizer     │          │   │
│  │  │  (Agent)         │     │  (Agent)              │          │   │
│  │  └────────┬─────────┘     └──────────┬────────────┘          │   │
│  │           │                          │                       │   │
│  │           │  Uses:                   │  Uses:                │   │
│  │           │  • FetchFromAITool       │  • ReadRawFilesTool   │   │
│  │           │                          │  • SaveSummaryTool    │   │
│  │           │                          │                       │   │
│  │  Phase 2: (after fallback check)     │                       │   │
│  │  ┌──────────────────┐                │                       │   │
│  │  │ Output Producer  │◀──────────────-┘                       │   │
│  │  │  (Agent)         │                                        │   │
│  │  └────────┬─────────┘                                        │   │
│  │           │  Uses:                                           │   │
│  │           │  • UploadToNotebookLMTool                        │   │
│  └───────────┼──────────────────────────────────────────────────┘   │
│              │                                                      │
└──────────────┼──────────────────────────────────────────────────────┘
               │
    ┌──────────┼──────────────────────────────────────────┐
    │          ▼                                          │
    │  EXTERNAL SERVICES                                  │
    │                                                     │
    │  ┌─────────────────┐    ┌────────────────────────┐  │
    │  │  OpenRouter API │    │  Google NotebookLM     │  │
    │  │  (4 AI models)  │    │  (Playwright browser)  │  │
    │  └─────────────────┘    └────────────────────────┘  │
    │                                                     │
    └─────────────────────────────────────────────────────┘
```

---

## 3. Technology Stack

| Component | Technology | Role |
|-----------|-----------|------|
| **Agent Orchestration** | [CrewAI](https://github.com/joaomdmoura/crewAI) ≥ 0.95.0 | Defines agents, tasks, and sequential workflows |
| **Local LLM Backbone** | [Ollama](https://ollama.com) + `qwen3:14b` | Drives agent reasoning (planning, tool selection) |
| **Multi-Model Research** | [OpenRouter API](https://openrouter.ai) | Unified gateway to GPT-4o, Gemini, Grok, DeepSeek |
| **Local Code Execution** | [Open Interpreter](https://github.com/OpenInterpreter/open-interpreter) ≥ 0.4.3 | Executes Python/shell commands on the host OS |
| **Browser Automation** | [Playwright](https://playwright.dev) ≥ 1.58.0 | Headful Chromium for NotebookLM file uploads |
| **Schema Validation** | [Pydantic](https://docs.pydantic.dev) (via CrewAI) | Tool input schemas (`BaseModel` subclasses) |
| **Environment Mgmt** | [python-dotenv](https://pypi.org/project/python-dotenv/) | Loads `.env` secrets at runtime |
| **HTTP Client** | [Requests](https://docs.python-requests.org) ≥ 2.33.0 | OpenRouter API calls with timeout handling |
| **Package Manager** | [uv](https://github.com/astral-sh/uv) | Fast Python dependency resolution & virtual env |

---

## 4. Directory Structure

```
gigacore/
├── .env                        # API keys (OPENROUTER_API_KEY) — git-ignored
├── .gitignore                  # Excludes .venv, .env, __pycache__, builds
├── .python-version             # Pins Python version for uv
├── pyproject.toml              # Project metadata & dependency declarations
├── uv.lock                     # Deterministic lockfile
│
├── main.py                     # ★ Core engine — agents, tools, pipeline
├── check_readiness.py          # Pre-flight diagnostic for all backends
├── hello_world_workflow.py     # Minimal end-to-end demo workflow
├── init_env.bat                # One-shot Windows setup script
│
├── SETUP_GUIDE.md              # User-facing setup instructions
├── TECHNICAL_DOCUMENTATION.md  # ★ This document
│
├── logs/
│   ├── workflow_execution.log  # Structured runtime logs (all runs appended)
│   └── test_ready.txt          # Output from hello_world_workflow.py
│
├── outputs/                    # Auto-generated per-run research outputs
│   └── {topic}_{timestamp}/    # One directory per execution
│       ├── chat_raw.md         # GPT-4o raw response
│       ├── gemini_raw.md       # Gemini 2.5 Flash raw response
│       ├── x_raw.md            # Grok 4.1 Fast raw response
│       ├── deepseek_raw.md     # DeepSeek R1 raw response
│       ├── final_summary.md    # Synthesized report
│       └── final_summary.txt   # TXT copy (for NotebookLM upload)
│
├── playwright_profile/         # Persistent Chromium user-data directory
│   └── Default/                # Preserves cookies/sessions across runs
│
└── .venv/                      # Virtual environment (auto-managed by uv)
```

---

## 5. Core Module Breakdown — `main.py`

The 577-line `main.py` is organized into **six clearly demarcated sections**, each separated by header comments. This section documents each in detail.

### 5.1 Core Setup & Logging

**Lines 1–61** — Initializes the runtime environment.

```
┌──────────────────────────────────────────────┐
│  1. UTF-8 stdout reconfiguration             │
│  2. Load .env (OPENROUTER_API_KEY)           │
│  3. Create default LLM (Ollama qwen3:14b)    │
│  4. Configure structured logging             │
│  5. Parse CLI args (--topic)                  │
│  6. Generate timestamped output directory     │
└──────────────────────────────────────────────┘
```

**Key Design Decisions:**

| Aspect | Detail |
|--------|--------|
| **LLM Model** | `ollama/qwen3:14b` running locally on `localhost:11434`. This is the *reasoning engine* that drives all three CrewAI agents. It is **not** one of the research models. |
| **Timestamp Stability** | The `RESEARCH_TIMESTAMP` env var ensures that if the process is re-entered (e.g., via a retry wrapper), the same output directory is reused. |
| **Topic Sanitization** | The `SAFE_TOPIC` variable strips non-alphanumeric characters for filesystem-safe directory names. |
| **Log Format** | `%(asctime)s [%(levelname)s] [%(name)s]: %(message)s` — structured by time, severity, and component name. |

### 5.2 Robustness & Resilience Logic

**Lines 63–92** — Provides the `@retry_ui_action` decorator.

```python
@retry_ui_action(retries=3, delay=5)
def some_flaky_browser_operation():
    ...
```

This decorator implements a **fixed-delay retry pattern** for any function that interacts with external UI services. It:

- Logs each attempt number and outcome.
- Catches **all exceptions**, not just HTTP errors — essential for Playwright timeout and DOM-not-found errors.
- Surfaces the *last* exception after exhausting all retries.
- Is currently applied to `openclaw_upload_to_notebooklm()`.

### 5.3 AI Model Gateway (OpenRouter)

**Lines 94–168** — The multi-model research layer.

#### Model Configuration Map

```python
API_CONFIGS = {
    "chat.openai.com":  {"model": "openai/gpt-4o",           "label": "ChatGPT (GPT-4o)"},
    "gemini.google.com": {"model": "google/gemini-2.5-flash", "label": "Gemini 2.5 Flash"},
    "x.com":            {"model": "x-ai/grok-4.1-fast",      "label": "Grok 4.1 Fast"},
    "deepseek.com":     {"model": "deepseek/deepseek-r1",     "label": "DeepSeek R1"},
}
```

The `domain` key is a **logical alias** — it does **not** mean the system browses to that website. All queries go through the single OpenRouter endpoint (`https://openrouter.ai/api/v1/chat/completions`).

#### `scrape_ai_response(domain, query)` Flow

```
1. Look up model config by domain key
2. Load OPENROUTER_API_KEY from environment
3. POST to OpenRouter with:
   - model identifier
   - user message (the research query)
   - max_tokens = 1500
   - HTTP-Referer & X-Title headers (required by OpenRouter)
4. Validate response:
   - HTTP 200 check
   - Content length ≥ 100 chars (rejects empty/failed responses)
5. Return raw content string
```

**Timeout:** 120 seconds per request — accommodates slower models (DeepSeek R1 with chain-of-thought).

### 5.4 NotebookLM Browser Automation

**Lines 170–309** — Physical browser automation for uploading the final report.

This is the most complex subsystem. It uses **Playwright's persistent browser context** with a headed Chromium instance to:

1. Navigate to `https://notebooklm.google.com/`
2. Handle the landing page ("Try NotebookLM" button)
3. Wait for user login (up to 60 seconds) if not already authenticated
4. Click "Create new" notebook
5. Upload the report file via **three fallback strategies**:

```
┌─────────────────────────────────────────────────────────────┐
│  Strategy 1: Click "Upload files" button in modal overlay   │
│  ├── Try role-based lookup: button[name="Upload files"]     │
│  └── Fallback to text-based: get_by_text("Upload files")   │
│                                                             │
│  Strategy 2: Direct file input injection                    │
│  └── Locate hidden input[type='file'], set files directly   │
│                                                             │
│  Strategy 3: Close modal → "Add sources" panel              │
│  ├── Press Escape to dismiss overlay                        │
│  ├── Click "Add sources" in left panel                      │
│  └── Retry "Upload files" button                            │
└─────────────────────────────────────────────────────────────┘
```

**File Conversion:** Markdown (`.md`) is copied to a `.txt` file before upload because NotebookLM accepts plain text more reliably than markdown.

**Session Persistence:** The `playwright_profile/` directory preserves cookies and sessions, so the user only needs to log into Google once.

### 5.5 CrewAI Tool Definitions

**Lines 311–408** — Four custom tools built on CrewAI's `BaseTool` with Pydantic input schemas.

| Tool Class | Name | Input Schema | Responsibility |
|------------|------|-------------|----------------|
| `FetchFromAITool` | "Fetch and Save AI Conversation" | `ScrapeQueryInput(domain, query)` | Calls `scrape_ai_response()`, then uses Open Interpreter to write the result to `{source}_raw.md` |
| `ReadRawFilesTool` | "Read Raw Research Files" | `ReadRawInput(reasoning)` | Reads all `*_raw.md` files from the output directory and concatenates them |
| `SaveSummaryTool` | "Save Final Summary to Disk" | `SaveSummaryInput(content)` | Writes the synthesized markdown report to `final_summary.md` |
| `UploadToNotebookLMTool` | "Upload Summary to NotebookLM" | `UploadNotebookInput(file_path)` | Delegates to `openclaw_upload_to_notebooklm()` for browser-based upload |

#### Tool Dependency Chain

```
FetchFromAITool ──▶ scrape_ai_response() ──▶ OpenRouter API
                ──▶ Open Interpreter       ──▶ Local filesystem write

ReadRawFilesTool ──▶ os.listdir / open()   ──▶ Read *_raw.md files

SaveSummaryTool ──▶ open() / write()       ──▶ Write final_summary.md

UploadToNotebookLMTool ──▶ openclaw_upload_to_notebooklm()
                       ──▶ Playwright       ──▶ NotebookLM browser
```

### 5.6 CrewAI Agent Definitions

**Lines 410–442** — Three specialized agents, each with distinct roles.

#### Agent Architecture Table

| Agent | Role | Goal | Tools | LLM |
|-------|------|------|-------|-----|
| **lead_researcher** | Browser Navigation Specialist | Retrieve insights from 4 LLM sources via OpenRouter | `FetchFromAITool` | `ollama/qwen3:14b` |
| **data_synthesizer** | Data Analyst & Context Merger | Synthesize raw data into a unified markdown report | `ReadRawFilesTool`, `SaveSummaryTool` | `ollama/qwen3:14b` |
| **output_producer** | Presentation Engineer | Upload final report to NotebookLM | `UploadToNotebookLMTool` | `ollama/qwen3:14b` |

**Common Configuration:**
- `verbose=True` — All agents emit detailed reasoning traces
- `allow_delegation=False` — Agents cannot delegate tasks to each other; strict ownership enforced

### 5.7 Task & Workflow Orchestration

**Lines 444–520** — Three tasks define the research pipeline.

#### Task 1: `task_research`

| Attribute | Value |
|-----------|-------|
| **Agent** | `lead_researcher` |
| **Description** | Query all 4 AI models sequentially via `FetchFromAITool` |
| **Expected Output** | Status table showing domain, model, status, and file path |
| **Critical Rules** | Must invoke the tool exactly 4 times; log errors but continue on single-model failures |

#### Task 2: `task_synthesize`

| Attribute | Value |
|-----------|-------|
| **Agent** | `data_synthesizer` |
| **Description** | 4-step process: Read → Synthesize → Save → Confirm |
| **Expected Output** | SUCCESS confirmation from `SaveSummaryTool` |
| **Failure Condition** | Task is considered FAILED if the agent returns a final answer without calling `Save Final Summary to Disk` |

#### Task 3: `task_publish`

| Attribute | Value |
|-----------|-------|
| **Agent** | `output_producer` |
| **Description** | Upload `final_summary.md` to NotebookLM |
| **Expected Output** | Confirmation that NotebookLM processed the file |

### 5.8 Execution Pipeline

**Lines 522–577** — The `execute()` function orchestrates the two-phase workflow.

```
execute()
 │
 ├──▶ Phase 1: Crew(lead_researcher, data_synthesizer)
 │    │
 │    ├── task_research  → Queries 4 models, saves raw files
 │    └── task_synthesize → Reads raw, writes final_summary.md
 │
 ├──▶ Fallback Check
 │    │
 │    └── If final_summary.md missing:
 │        ├── Try: Use task_synthesize.output as fallback text
 │        └── Last resort: Concatenate all *_raw.md files
 │
 └──▶ Phase 2: Crew(output_producer)
      │
      └── task_publish → Upload final_summary.md to NotebookLM
```

**Why Two Phases?**  
The pipeline is split into two separate `Crew` instances to:

1. **Guarantee file existence** — The fallback check between phases ensures `final_summary.md` always exists before the upload attempt.
2. **Isolate failure domains** — A research/synthesis failure doesn't prevent a manual retry of publication, and vice versa.
3. **Sequential dependency** — Phase 2 depends on Phase 1's output file, but CrewAI doesn't natively support inter-crew file dependencies.

---

## 6. Data Flow & Pipeline Diagram

```
                    ┌────────────────────┐
                    │  CLI: --topic "X"  │
                    └────────┬───────────┘
                             │
                    ┌────────▼───────────┐
                    │  Phase 1 Kickoff   │
                    └────────┬───────────┘
                             │
              ┌──────────────┼──────────────────────┐
              │              │                      │
     ┌────────▼────────┐  ┌──▼──────────┐  ┌───────▼───────┐
     │ OpenRouter:GPT4o│  │ OpenRouter:  │  │ OpenRouter:   │ ...
     │                 │  │ Gemini Flash │  │ Grok 4.1 Fast │
     └────────┬────────┘  └──┬──────────┘  └───────┬───────┘
              │              │                      │
              ▼              ▼                      ▼
     ┌─────────────────────────────────────────────────────┐
     │           outputs/{topic}_{timestamp}/               │
     │  ┌──────────┐ ┌────────────┐ ┌──────┐ ┌──────────┐  │
     │  │chat_raw  │ │gemini_raw  │ │x_raw │ │deepseek  │  │
     │  │.md       │ │.md         │ │.md   │ │_raw.md   │  │
     │  └──────────┘ └────────────┘ └──────┘ └──────────┘  │
     └──────────────────────┬──────────────────────────────┘
                            │
                   ┌────────▼────────┐
                   │  ReadRawFiles   │
                   │  Tool           │
                   └────────┬────────┘
                            │  Concatenated text
                   ┌────────▼────────┐
                   │  LLM Synthesis  │
                   │  (qwen3:14b)    │
                   └────────┬────────┘
                            │  Markdown report
                   ┌────────▼────────┐
                   │  SaveSummary    │
                   │  Tool           │
                   └────────┬────────┘
                            │  final_summary.md
                   ┌────────▼────────┐
                   │  Fallback Check │
                   └────────┬────────┘
                            │
                   ┌────────▼────────┐
                   │  Phase 2:       │
                   │  Playwright     │
                   │  → NotebookLM   │
                   └────────┬────────┘
                            │
                   ┌────────▼────────┐
                   │  ✅ Complete     │
                   └─────────────────┘
```

---

## 7. Supporting Scripts

### 7.1 `check_readiness.py`

A **pre-flight diagnostic** that validates all four system dependencies before running the main workflow.

| Check # | Backend | Method | Success Criteria |
|---------|---------|--------|-----------------|
| 1 | Ollama | `POST /api/generate` with `llama3.2` | HTTP 200 + valid response |
| 2 | Open Interpreter | `interpreter.chat(...)` with `ollama/llama3.2` | No exception thrown |
| 3 | OpenClaw | `GET http://127.0.0.1:18789/` | Any HTTP response (200 or 404) |
| 4 | CrewAI | `Agent(role="System Tester", ...)` | Agent instantiation succeeds |

**Usage:**
```cmd
uv run python check_readiness.py
```

### 7.2 `hello_world_workflow.py`

A **minimal end-to-end smoke test** that:

1. Opens a headed Chromium browser to `https://www.example.com`
2. Extracts the page title via Playwright
3. Writes the title to `logs/test_ready.txt` via Open Interpreter's `computer.run()` API
4. Verifies the file was written correctly

This script validates the Playwright → Open Interpreter → Filesystem pipeline without requiring any API keys.

**Usage:**
```cmd
uv run python hello_world_workflow.py
```

### 7.3 `init_env.bat`

A **one-shot Windows setup script** that:

```batch
1. mkdir logs                    # Create log directory
2. uv init                      # Initialize uv project
3. uv add crewai open-interpreter python-dotenv selenium playwright requests
4. uv run playwright install    # Download Chromium binaries
```

---

## 8. Configuration & Environment

### Environment Variables

| Variable | Source | Required | Purpose |
|----------|--------|----------|---------|
| `OPENROUTER_API_KEY` | `.env` file | **Yes** | Authenticates all OpenRouter API requests |
| `RESEARCH_TIMESTAMP` | Auto-set at runtime | No | Ensures idempotent output directories across retries |

### LLM Configuration

| Use Case | Model | Endpoint | Config Location |
|----------|-------|----------|----------------|
| **Agent Reasoning** (CrewAI) | `ollama/qwen3:14b` | `http://localhost:11434` | `main.py` line 26–29 |
| **Research: GPT-4o** | `openai/gpt-4o` | OpenRouter | `API_CONFIGS` dict |
| **Research: Gemini** | `google/gemini-2.5-flash` | OpenRouter | `API_CONFIGS` dict |
| **Research: Grok** | `x-ai/grok-4.1-fast` | OpenRouter | `API_CONFIGS` dict |
| **Research: DeepSeek** | `deepseek/deepseek-r1` | OpenRouter | `API_CONFIGS` dict |

### Tunable Parameters

| Parameter | Location | Default | Purpose |
|-----------|----------|---------|---------|
| `max_tokens` | `scrape_ai_response()` | `1500` | Token limit per model response |
| `timeout` | `requests.post()` | `120s` | HTTP timeout for OpenRouter calls |
| `retries` | `@retry_ui_action` | `3` | Upload retry attempts |
| `delay` | `@retry_ui_action` | `5s` | Delay between retries |
| Login wait | `page.wait_for(timeout=)` | `60s` | Time allowed for manual Google login |

---

## 9. Output Artifacts

Each execution creates a timestamped directory under `outputs/`:

```
outputs/{sanitized_topic}_{YYYYMMDD_HHMMSS}/
```

### File Manifest

| File | Size (typical) | Producer | Description |
|------|---------------|----------|-------------|
| `chat_raw.md` | 3–8 KB | `FetchFromAITool` | GPT-4o raw response |
| `gemini_raw.md` | 5–10 KB | `FetchFromAITool` | Gemini 2.5 Flash raw response |
| `x_raw.md` | 4–8 KB | `FetchFromAITool` | Grok 4.1 Fast raw response |
| `deepseek_raw.md` | 4–8 KB | `FetchFromAITool` | DeepSeek R1 raw response |
| `final_summary.md` | 1–5 KB | `SaveSummaryTool` or fallback | Synthesized report (< 2000 words) |
| `final_summary.txt` | Same as `.md` | `openclaw_upload_to_notebooklm()` | TXT copy for NotebookLM upload |

---

## 10. Error Handling & Fault Tolerance

The system employs a **defense-in-depth** strategy across five layers:

### Layer 1: Individual Model Failure Isolation

The research task instructs the agent to **continue** if a single model query raises a `RuntimeError`. This prevents one slow or failing model from blocking the entire pipeline.

### Layer 2: UI Retry Decorator

The `@retry_ui_action(retries=3, delay=5)` decorator wraps the NotebookLM upload function:

```
Attempt 1 → Fail → Wait 5s → Attempt 2 → Fail → Wait 5s → Attempt 3 → Fail → Raise
```

### Layer 3: Multi-Strategy Upload

The NotebookLM upload uses three progressively aggressive strategies:
1. Modal button click (most common path)
2. Direct hidden file-input injection
3. Escape modal → side-panel alternative path

### Layer 4: Fallback File Generation

If the synthesis agent fails to call `SaveSummaryTool`, the `execute()` function:
1. Checks if `final_summary.md` exists
2. Falls back to the agent's text output
3. Last resort: concatenates all raw files into a summary

### Layer 5: Structured Logging

All operations are logged to `logs/workflow_execution.log` with timestamps, severity levels, and component names, enabling post-mortem debugging:

```
2026-03-29 01:47:20 [INFO] [Research_Workflow]: [OpenRouter] Querying ChatGPT (GPT-4o)...
2026-03-29 01:47:35 [INFO] [Research_Workflow]: [OpenRouter] Received 4440 chars from ChatGPT (GPT-4o)
```

---

## 11. Security Considerations

| Concern | Mitigation |
|---------|-----------|
| **API Key Exposure** | `OPENROUTER_API_KEY` is stored in `.env`, which is listed in `.gitignore`. Never committed to version control. |
| **Browser Session Data** | `playwright_profile/` contains Google session cookies. It should be treated as sensitive and excluded from shared environments. |
| **Open Interpreter Access** | `interpreter.auto_run = True` allows arbitrary code execution on the host. This is by design (autonomous agent) but should only be run in trusted environments. |
| **Headless vs. Headed** | Playwright runs in `headless=False` mode to allow manual login. In production, ensure the machine is not publicly accessible. |

---

## 12. Known Limitations & Future Work

### Current Limitations

| Limitation | Impact |
|-----------|--------|
| **Single-threaded model queries** | Models are queried sequentially; parallelism would reduce total runtime by ~4×. |
| **No caching** | Re-running the same topic creates a new output directory and re-queries all models. |
| **Fixed token limit (1500)** | May truncate complex research topics. Consider making this configurable per model. |
| **Ollama dependency** | Agent reasoning requires a local Ollama instance. Cloud-hosted alternatives would improve portability. |
| **NotebookLM fragility** | UI selectors may break if Google updates the NotebookLM interface. |
| **No structured output validation** | Raw model responses are saved as-is without schema enforcement. |

### Planned Enhancements

| Enhancement | Description |
|-------------|-------------|
| **Parallel model queries** | Use `asyncio` + `aiohttp` to query all 4 models concurrently |
| **Response caching** | Hash-based cache with TTL to avoid redundant API calls |
| **Dynamic model selection** | Allow users to choose which models to query via CLI flags |
| **PDF/DOCX export** | Generate additional output formats beyond markdown |
| **Web dashboard** | Real-time monitoring UI showing pipeline progress |
| **Docker containerization** | Package entire stack (Ollama + app) in a single Docker Compose config |

---

> **End of Technical Documentation**
