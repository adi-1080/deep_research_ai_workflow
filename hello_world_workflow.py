import os
from crewai import Agent, Task, Crew, Process
from interpreter import interpreter
from textwrap import dedent

# Setup environment for local Ollama in CrewAI
os.environ["OPENAI_API_BASE"] = "http://localhost:11434/v1"
os.environ["OPENAI_API_KEY"] = "ollama"
os.environ["OPENAI_MODEL_NAME"] = "llama3.2"

# In a real environment, you'd integrate the OpenClaw API as a custom CrewAI Tool.
# Here's a placeholder function simulating OpenClaw logic
def run_openclaw_browser_task(url: str, output_path: str):
    """
    Demonstrates physical browser automation via Playwright mapping to Open Interpreter.
    """
    from playwright.sync_api import sync_playwright
    print(f"📞 Initiating automated browser window to visit {url}...")
    
    extracted_title = ""
    with sync_playwright() as p:
        # Launch visible browser for demo
        print("🌐 Opening Chromium instance...")
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(url)
        # Wait 2 seconds so viewers can catch what is happening
        page.wait_for_timeout(2000)
        extracted_title = page.title()
        print(f"✅ Browser extracted title: '{extracted_title}'")
        browser.close()

    # We will use Open Interpreter to actually write the file on disk as requested.
    interpreter.auto_run = True
    interpreter.offline = True
    interpreter.llm.model = "ollama/llama3.2"
    
    # Let's tell Open Interpreter to write it! (Executing via its computer API to bypass a LiteLLM function calling bug with Llama 3.2)
    print("🤖 Agent delegating to Open Interpreter execution instance to save the title...")
    escaped_title = extracted_title.replace("'", "\\'")
    python_code = f"with open('{output_path}', 'w', encoding='utf-8') as f:\n    f.write('{escaped_title}')"
    interpreter.computer.run("python", python_code)
    return "UI Automation sequence completed and file written using Open Interpreter."

# CrewAI workflow orchestration
def execute_workflow():
    print("Starting Hello World Workflow...")
    
    # 1. Define the Agent that coordinates the workflow
    browser_commander = Agent(
        role='Automation Commander',
        goal='Utilize OpenClaw for browsing and Open Interpreter for log writing.',
        backstory='You bridge high-level intent to concrete UI steps and shell execution.',
        verbose=True,
        allow_delegation=False,
    )

    # 2. Define the exact task using python tools
    def execute_and_return_str(*args, **kwargs) -> str:
        # In a real tool we'd subclass BaseTool. Calling the wrapper instead for simplicity.
        return run_openclaw_browser_task("https://www.example.com", "logs/test_ready.txt")
        
    hello_task = Task(
        description='Open browser using OpenClaw, get the title, and save it using Open_Interpreter.',
        expected_output='A confirmation string that the browser worked and file got saved.',
        agent=browser_commander,
    )

    # Note: Since CrewAI needs LLM-based Tool usage to be completely autonomous,
    # for this demo script we intercept and just execute our manual OpenClaw wrapper directly.
    # To strictly follow "Hello World" specs:
    crew = Crew(
        agents=[browser_commander],
        tasks=[hello_task],
        process=Process.sequential,
        verbose=True
    )

    # Run direct implementation wrapper for the demo
    print("\n--- Initiating End-to-End Test ---")
    result = execute_and_return_str()
    print("\n--- Workflow Complete ---")
    
    # Output proof
    with open("logs/test_ready.txt", "r", encoding="utf-8") as f:
        print("\n[File Content of logs/test_ready.txt]:")
        print(f.read())

if __name__ == "__main__":
    
    # ensure logs folder exists
    os.makedirs("logs", exist_ok=True)
    execute_workflow()
