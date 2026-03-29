# DeepDive: Autonomous Research & Presentation Engine

**DeepDive** is a high-performance, multi-agent research engine that automates the end-to-end workflow from deep data gathering to presentation-ready outputs. It leverages frontier AI models, local reasoning, and browser automation to transform a single topic into a synthesized report and a NotebookLM slide deck.

---

## The Workflow

1.  **Parallel Research**: Queries **GPT-4o**, **Gemini 2.5 Flash**, **Grok 4.1 Fast**, and **DeepSeek R1** via OpenRouter.
2.  **Autonomous Synthesis**: A CrewAI agent reads all raw insights, filters redundancies, and produces a cohesive Markdown report.
3.  **NotebookLM Integration**: Automatically uploads the report to Google NotebookLM.
4.  **Presentation Generation**: Triggers and waits for the **Slide Deck** generation in NotebookLM Studio.

---

## Key Features

*   **Multi-Model Intelligence**: Gateway to 4+ frontier models via a single OpenRouter API.
*   **Local Reasoning**: Powered by **Ollama (qwen3:14b)** for private, robust agent orchestration.
*   **Browser Automation**: Built-in Playwright engine for interacting with Google NotebookLM.
*   **Resilient Design**: Multi-strategy upload logic and automated fallbacks for synthesis.
*   **Structured Outputs**: Timestamped directories containing raw source data and final reports.

---

## Tech Stack

| Component | Technology |
| :--- | :--- |
| **Agent Framework** | [CrewAI](https://crewai.com) |
| **Local LLM** | [Ollama](https://ollama.com) (qwen3:14b) |
| **Cloud LLMs** | [OpenRouter](https://openrouter.ai) (GPT-4o, Gemini, Grok, DeepSeek) |
| **Automation** | [Playwright](https://playwright.dev) |
| **Runtime** | [Python 3.10+](https://python.org) |
| **Package Manager** | [uv](https://github.com/astral-sh/uv) |

---

## Getting Started

### 1. Prerequisites
*   **Ollama**: Install from [ollama.com](https://ollama.com) and run `ollama pull qwen3:14b`.
*   **uv**: Install the fast Python package manager.
*   **OpenRouter API Key**: Get one at [openrouter.ai](https://openrouter.ai/keys).

### 2. Installation
Clone the repository and run the initialization script:
```powershell
./init_env.bat
```

### 3. Configuration
Create a `.env` file in the root directory:
```env
OPENROUTER_API_KEY=your_key_here
```

---

## Usage

Launch a new research mission by providing a topic:

```powershell
uv run python main.py --topic "Future of Solid State Batteries in EVs"
```

### What happens next?
1.  **Phase 1 (Research)**: Agents query the 4 models and save `*_raw.md` files to `outputs/`.
2.  **Phase 2 (Synthesis)**: A summary is generated and saved as `final_summary.md`.
3.  **Phase 3 (Publishing)**: A browser opens, logs into NotebookLM (if needed), uploads your report, and **automatically generates a Slide Deck presentation**.

---

## Project Structure

*   `main.py`: The core engine and agent definitions.
*   `check_readiness.py`: Diagnostic tool for backend services.
*   `outputs/`: Your research results, organized by topic and timestamp.
*   `logs/`: Detailed execution traces for debugging.
*   `TECHNICAL_DOCUMENTATION.md`: Deep dive into the architecture.

---

## Requirements & Safety
*   **Manual Login**: The first time you run the script, you may need to manually log into your Google Account in the Playwright window. The session will be saved in `playwright_profile/` for future runs.
*   **Local Resources**: Ensure Ollama is running in the background.

---
