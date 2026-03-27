import os
import requests
import json
from interpreter import interpreter
from crewai import Agent

# 1. Ollama Check
def check_ollama():
    print("--- 1. Checking Ollama ---")
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "llama3.2",
        "prompt": "Say 'Ollama is ready!' and nothing else.",
        "stream": False
    }
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        print(f"✅ Ollama Response: {response.json().get('response', '').strip()}")
        return True
    except Exception as e:
        print(f"❌ Ollama Check Failed: {e}")
        return False

# 2. Open Interpreter Check
def check_open_interpreter():
    print("\n--- 2. Checking Open Interpreter ---")
    try:
        interpreter.offline = True
        interpreter.llm.model = "ollama/llama3.2"
        interpreter.auto_run = True
        # Run a safe command
        messages = interpreter.chat("Run `echo 'Hello World from Open Interpreter'` in the terminal", display=False)
        print(f"✅ Open Interpreter Result Captured.")
        return True
    except Exception as e:
        print(f"❌ Open Interpreter Failed: {e}")
        return False

# 3. OpenClaw Connection Check
def check_openclaw():
    print("\n--- 3. Checking OpenClaw Connection ---")
    openclaw_url = "http://127.0.0.1:18789"
    try:
        # Assuming a basic health/ping endpoint or just checking if the port is open and returns HTTP.
        # Often a base GET returns some info or at least an 200/404 indicating the server is alive.
        response = requests.get(f"{openclaw_url}/", timeout=3)
        print(f"✅ OpenClaw Server Responded. Status Code: {response.status_code}")
        # Placeholder for actual SDK integration or Agent command dispatching
        print(f"✅ OpenClaw Python Connection verified at {openclaw_url}")
        return True
    except Exception as e:
        print(f"❌ OpenClaw Check Failed: {e}")
        return False

# 4. Agent Initialization Check
def check_crewai_agent():
    print("\n--- 4. Checking CrewAI Agent Initialization ---")
    # To use local models via OpenAI format for CrewAI (default langchain proxy)
    os.environ["OPENAI_API_BASE"] = "http://localhost:11434/v1"
    os.environ["OPENAI_API_KEY"] = "ollama"
    os.environ["OPENAI_MODEL_NAME"] = "llama3.2"

    try:
        test_agent = Agent(
            role="System Tester",
            goal="Verify all systems are operational.",
            backstory="You are an automated diagnostic expert.",
            verbose=False,
            allow_delegation=False,
        )
        print(f"✅ CrewAI Agent initialized successfully. Role: {test_agent.role}")
        return True
    except Exception as e:
        print(f"❌ CrewAI Initialization Failed: {e}")
        return False

if __name__ == "__main__":
    print("================ SYSTEM READINESS CHECK ================")
    ollama_ok = check_ollama()
    interpreter_ok = check_open_interpreter()
    openclaw_ok = check_openclaw()
    agent_ok = check_crewai_agent()

    print("\n======================= SUMMARY ========================")
    print(f"Ollama: {'✅' if ollama_ok else '❌'}")
    print(f"Open Interpreter: {'✅' if interpreter_ok else '❌'}")
    print(f"OpenClaw: {'✅' if openclaw_ok else '❌'}")
    print(f"CrewAI: {'✅' if agent_ok else '❌'}")
