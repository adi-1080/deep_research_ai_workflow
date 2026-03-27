# System Setup & Configuration Guide

Follow these simple steps to ensure all backends are correctly configured for your "Agentic AI & LLM Automation" system before running your agent scripts.

## 1. Ollama (Local LLM Engine)
Ollama handles the underlying logic for Open Interpreter and our CrewAI agents, allowing offline execution.

1. **Install Ollama for Windows**: Download from [ollama.com](https://ollama.com) and install.
2. **Verify Installation**: Open a new Command Prompt or PowerShell and run:
   ```cmd
   ollama --version
   ```
3. **Pull our target model**: 
   ```cmd
   ollama pull llama3.2
   ```
4. **Start the API Server**: (Ollama starts automatically on Windows upon logging into the Desktop app. It runs on `127.0.0.1:11434`).
   ```cmd
   ollama serve
   ```
   *You can usually just leave it running in the background tray.*

## 2. OpenClaw (UI Automation Bridge)
OpenClaw exposes local desktop/browser automation over an API.

1. **Verify Service is Active**: OpenClaw is already confirmed to be running on `127.0.0.1:18789`. You do not need to reinstall it.
2. (If the service stops): Depending on your installation method (pip/npx/exe), restart the host API service binding to port `18789`.

## 3. Open Interpreter
Open Interpreter translates the reasoning instructions directly to terminal code and system calls. Our system configures this programmatically via `interpreter.offline = True` running through the local Ollama backend. No manual config is needed for Open Interpreter beyond running `init_env.bat`!

## Run System Tests
Once Ollama is pulled and OpenClaw is active, run the end-to-end tests:
```cmd
python check_readiness.py
python hello_world_workflow.py
```
