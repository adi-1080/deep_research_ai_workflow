import sys
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
import os
import json
import time
import logging
import datetime
import requests
from textwrap import dedent
from collections.abc import Callable
from functools import wraps

from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import BaseTool
from pydantic import Field, BaseModel
from interpreter import interpreter

# =====================================================================
# 1. CORE SETUP & LOGGING
# =====================================================================

from dotenv import load_dotenv
load_dotenv()

default_llm = LLM(
    model="ollama/qwen3:14b",
    base_url="http://localhost:11434"
)

# Ensure root log directory exists
os.makedirs("logs", exist_ok=True)

# Configure structured workflow logging
logging.basicConfig(
    filename='logs/workflow_execution.log',
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [%(name)s]: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("Research_Workflow")

import argparse
parser = argparse.ArgumentParser(description="Autonomous Research Engine")
parser.add_argument("--topic", type=str, required=True, help="Topic to research")
args, _ = parser.parse_known_args()
RESEARCH_TOPIC = args.topic
SAFE_TOPIC = "".join([c if c.isalnum() else "_" for c in RESEARCH_TOPIC]).strip("_").lower()

# Create context directory for this execution
TIMESTAMP_VAR = "RESEARCH_TIMESTAMP"
if TIMESTAMP_VAR in os.environ:
    TIMESTAMP = os.environ[TIMESTAMP_VAR]
else:
    TIMESTAMP = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    os.environ[TIMESTAMP_VAR] = TIMESTAMP

OUTPUT_DIR = f"outputs/{SAFE_TOPIC}_{TIMESTAMP}"
os.makedirs(OUTPUT_DIR, exist_ok=True)
logger.info(f"Initialized research run for '{RESEARCH_TOPIC}'. Directory: {OUTPUT_DIR}")


# =====================================================================
# 2. ROBUSTNESS & RESILIENCE LOGIC
# =====================================================================

def retry_ui_action(retries=3, delay=5):
    """
    Retry Decorator for UI operations that depend on OpenClaw/DOM availability.
    If an HTTP UI error occurs, it waits 'delay' seconds and tries up to 'retries' times.
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(1, retries + 1):
                try:
                    logger.info(f"UI Action '{func.__name__}' - Attempt {attempt}/{retries}")
                    result = func(*args, **kwargs)
                    logger.info(f"UI Action '{func.__name__}' succeeded on attempt {attempt}.")
                    return result
                except Exception as e:
                    last_exception = e
                    logger.warning(f"UI Action '{func.__name__}' failed on attempt {attempt}: {e}")
                    if attempt < retries:
                        logger.info(f"Waiting {delay} seconds before retrying...")
                        time.sleep(delay)
            
            logger.error(f"UI Action '{func.__name__}' failed after {retries} attempts.")
            raise last_exception
        return wrapper
    return decorator


# =====================================================================
# 3. OPENCLAW API SDK MOCKS & CREWAI TOOLS
# =====================================================================
# In a true deployment with a real python OpenClaw library, you would
# `import openclaw` here and call its `.navigate()`, `.click()`, `.read()`

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Each "domain" now maps to a specific model on OpenRouter
API_CONFIGS = {
    "chat.openai.com": {
        "model": "openai/gpt-4o",
        "label": "ChatGPT (GPT-4o via OpenRouter)",
    },
    "gemini.google.com": {
        "model": "google/gemini-2.5-flash",
        "label": "Gemini 2.5 Flash via OpenRouter",
    },
    "x.com": {
        "model": "x-ai/grok-4.1-fast",
        "label": "Grok 4.1 Fast via OpenRouter",
    },
    "deepseek.com": {
        "model": "deepseek/deepseek-r1",
        "label": "DeepSeek R1 via OpenRouter",
    },
}

def scrape_ai_response(domain: str, query: str) -> str:
    config = API_CONFIGS.get(domain)
    if not config:
        raise ValueError(f"No model config for domain: {domain}")

    from dotenv import load_dotenv
    load_dotenv()
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError(
            "Missing OPENROUTER_API_KEY in .env file. "
            "Get your free key at https://openrouter.ai/keys"
        )

    logger.info(f"[OpenRouter] Querying {config['label']}...")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost",   # required by OpenRouter
        "X-Title": f"{RESEARCH_TOPIC.title()} Research Workflow",
    }

    payload = {
        "model": config["model"],
        "messages": [{"role": "user", "content": query}],
        "max_tokens": 1500,
    }

    resp = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=120)

    if resp.status_code != 200:
        raise ValueError(
            f"OpenRouter API error for model '{config['model']}': "
            f"HTTP {resp.status_code} — {resp.text}"
        )

    content = resp.json()["choices"][0]["message"]["content"]

    if not content or len(content.strip()) < 100:
        raise ValueError(
            f"Model '{config['model']}' returned an empty or too-short response."
        )

    logger.info(f"[OpenRouter] Received {len(content)} chars from {config['label']}")
    return content

@retry_ui_action(retries=3, delay=5)
def openclaw_upload_to_notebooklm(file_path: str) -> str:
    """
    Physically opens NotebookLM via Playwright to orchestrate file upload.
    Handles the 'Create Audio and Video Overviews from websites' modal overlay
    that NotebookLM shows after creating a new notebook.
    """
    import os
    import shutil
    from playwright.sync_api import sync_playwright

    # Convert MD to TXT path
    txt_path = file_path.rsplit('.', 1)[0] + '.txt'
    shutil.copy2(file_path, txt_path)
    abs_txt_path = os.path.abspath(txt_path)
    logger.info(f"Converted '{file_path}' to text file '{abs_txt_path}' for NotebookLM upload.")
    
    # We will use persistent context in the current dir
    user_data_dir = os.path.join(os.getcwd(), 'playwright_profile')
    os.makedirs(user_data_dir, exist_ok=True)

    with sync_playwright() as p:
        # Launch headed to allow manual login if needed
        browser_context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            viewport={'width': 1280, 'height': 800},
            args=["--disable-blink-features=AutomationControlled"]
        )
        
        page = browser_context.pages[0] if len(browser_context.pages) > 0 else browser_context.new_page()
        page.goto('https://notebooklm.google.com/')
        
        # Step 1: Check if we are on the landing page ("Try NotebookLM")
        try:
            try_btn = page.get_by_text("Try NotebookLM", exact=True)
            if try_btn.is_visible(timeout=5000):
                try_btn.click()
        except:
            pass

        logger.info("Waiting up to 60s for User to login or for Google Dashboard to open...")
        # Step 2: Dashboard login wait
        try:
            create_locator = page.get_by_text("Create new", exact=False)
            create_locator.first.wait_for(state="visible", timeout=60000)
            logger.info("Logged in! Found 'Create new' area.")
            create_locator.first.click()
        except Exception as e:
            browser_context.close()
            raise ValueError("Timeout: Could not find 'Create new' after 60s. Please ensure you are logged in.") from e

        # Step 3: Handle the source addition modal / overlay after notebook creation.
        # NotebookLM may show a "Create Audio and Video Overviews from websites"
        # modal with buttons: [Upload files] [Websites] [Drive] [Copied text].
        logger.info("Notebook created. Handling source addition UI...")
        page.wait_for_timeout(3000)
        
        uploaded = False
        
        # --- Strategy 1: Click "Upload files" button in the modal ---
        # This is the most common case when the overlay modal appears.
        try:
            # Try role-based lookup first, then text-based
            upload_btn = page.get_by_role("button", name="Upload files")
            if not upload_btn.first.is_visible(timeout=3000):
                upload_btn = page.get_by_text("Upload files")
            
            if upload_btn.first.is_visible(timeout=3000):
                logger.info("Found 'Upload files' button in modal. Clicking to open file chooser...")
                with page.expect_file_chooser(timeout=10000) as fc_info:
                    upload_btn.first.click()
                file_chooser = fc_info.value
                file_chooser.set_files(abs_txt_path)
                uploaded = True
                logger.info(f"Uploaded file via file chooser: {abs_txt_path}")
        except Exception as e:
            logger.info(f"Strategy 1 (Upload files button) did not work: {e}")
        
        # --- Strategy 2: Try to set files directly on hidden input[type='file'] ---
        if not uploaded:
            try:
                logger.info("Trying direct file input strategy...")
                file_input = page.locator("input[type='file']")
                file_input.first.wait_for(state="attached", timeout=10000)
                file_input.first.set_input_files(abs_txt_path)
                uploaded = True
                logger.info(f"Uploaded file via hidden file input: {abs_txt_path}")
            except Exception as e:
                logger.info(f"Strategy 2 (hidden file input) did not work: {e}")
        
        # --- Strategy 3: Close modal with Escape, then use "Add sources" panel ---
        if not uploaded:
            try:
                logger.info("Trying to close modal and use Add sources panel...")
                page.keyboard.press("Escape")
                page.wait_for_timeout(1500)
                
                # Find "Add sources" in left panel
                add_src = page.get_by_text("Add sources", exact=False)
                if add_src.first.is_visible(timeout=5000):
                    add_src.first.click()
                    page.wait_for_timeout(2000)
                
                # Now try Upload files button again
                upload_btn = page.get_by_text("Upload files")
                if upload_btn.first.is_visible(timeout=5000):
                    with page.expect_file_chooser(timeout=10000) as fc_info:
                        upload_btn.first.click()
                    file_chooser = fc_info.value
                    file_chooser.set_files(abs_txt_path)
                    uploaded = True
                    logger.info(f"Uploaded file via Add sources panel: {abs_txt_path}")
            except Exception as e:
                logger.info(f"Strategy 3 (Add sources panel) did not work: {e}")
        
        if not uploaded:
            browser_context.close()
            raise ValueError("All upload strategies failed. Could not upload file to NotebookLM.")
        
        # Wait for NotebookLM to process the uploaded file
        logger.info("Waiting for NotebookLM to process uploaded file...")
        page.wait_for_timeout(10000)
        
        # Click any confirmation button (e.g. "Insert") if it appears
        try:
            for btn_name in ["Insert", "Add", "Done", "Save"]:
                confirm_btn = page.get_by_role("button", name=btn_name)
                if confirm_btn.first.is_visible(timeout=2000):
                    confirm_btn.first.click()
                    logger.info(f"Clicked '{btn_name}' confirmation button.")
                    page.wait_for_timeout(3000)
                    break
        except:
            pass

        page.wait_for_timeout(3000)

        # =====================================================================
        # SLIDE DECK GENERATION
        # After upload, click the "Slide Deck" button in the Studio panel
        # to trigger presentation creation, then wait for it to finish.
        # =====================================================================
        logger.info("Attempting to click 'Slide Deck' button in Studio panel...")
        slide_deck_clicked = False

        # Strategy 1: Role-based button lookup
        try:
            sd_btn = page.get_by_role("button", name="Slide Deck")
            if sd_btn.first.is_visible(timeout=8000):
                sd_btn.first.click()
                slide_deck_clicked = True
                logger.info("Clicked 'Slide Deck' button via role selector.")
        except Exception as e:
            logger.info(f"Slide Deck Strategy 1 (role) did not work: {e}")

        # Strategy 2: Text-based lookup
        if not slide_deck_clicked:
            try:
                sd_btn = page.get_by_text("Slide Deck", exact=True)
                if sd_btn.first.is_visible(timeout=5000):
                    sd_btn.first.click()
                    slide_deck_clicked = True
                    logger.info("Clicked 'Slide Deck' button via text selector.")
            except Exception as e:
                logger.info(f"Slide Deck Strategy 2 (text) did not work: {e}")

        # Strategy 3: Locate by partial text / CSS in the Studio panel
        if not slide_deck_clicked:
            try:
                sd_btn = page.locator("text=/Slide\\s*Deck/i")
                if sd_btn.first.is_visible(timeout=5000):
                    sd_btn.first.click()
                    slide_deck_clicked = True
                    logger.info("Clicked 'Slide Deck' button via regex text locator.")
            except Exception as e:
                logger.info(f"Slide Deck Strategy 3 (regex locator) did not work: {e}")

        if not slide_deck_clicked:
            logger.warning("Could not find or click 'Slide Deck' button. Skipping presentation generation.")
        else:
            # A confirmation dialog may appear — click "Create" / "Generate" if prompted
            page.wait_for_timeout(3000)
            try:
                for confirm_name in ["Create", "Generate", "OK", "Confirm", "Yes"]:
                    confirm_btn = page.get_by_role("button", name=confirm_name)
                    if confirm_btn.first.is_visible(timeout=2000):
                        confirm_btn.first.click()
                        logger.info(f"Clicked '{confirm_name}' confirmation for Slide Deck.")
                        break
            except:
                pass

            # Wait for the slide deck to be generated.
            # Poll for up to 5 minutes, checking every 15 seconds for indicators
            # that the deck is ready (e.g. a "View" / "Open" / "Download" button,
            # or the spinner/progress element disappears).
            logger.info("Waiting for Slide Deck presentation to be generated (up to 5 minutes)...")
            max_wait_seconds = 300
            poll_interval_ms = 15000
            elapsed = 0

            while elapsed < max_wait_seconds:
                page.wait_for_timeout(poll_interval_ms)
                elapsed += poll_interval_ms // 1000

                # Check if generation is complete by looking for completion indicators
                try:
                    # Look for a "View in Google Slides" or similar link/button
                    for done_text in [
                        "View in Google Slides", "Open in Slides",
                        "Open", "View", "Download", "Share"
                    ]:
                        done_el = page.get_by_text(done_text, exact=False)
                        if done_el.first.is_visible(timeout=2000):
                            logger.info(
                                f"Slide Deck generation complete! Found '{done_text}' element "
                                f"after ~{elapsed}s."
                            )
                            elapsed = max_wait_seconds  # break outer loop
                            break
                except:
                    pass

                # Also check if any progress/loading indicator has disappeared
                try:
                    spinner = page.locator("[role='progressbar'], .loading-spinner, mat-spinner")
                    if spinner.count() == 0 or not spinner.first.is_visible(timeout=1000):
                        # No spinner visible — might be done
                        # Give it a bit more time to be sure
                        page.wait_for_timeout(5000)
                        logger.info(f"No loading indicator detected after ~{elapsed}s. Assuming complete.")
                        break
                except:
                    pass

                logger.info(f"Slide Deck still generating... ({elapsed}s / {max_wait_seconds}s)")

            logger.info("Slide Deck generation wait finished.")
            # Final pause to let any animations/saves complete
            page.wait_for_timeout(5000)

        browser_context.close()

    return "NotebookLM upload and Slide Deck presentation generation complete."

# --- Defining CrewAI Tools using BaseTool ---

class ScrapeQueryInput(BaseModel):
    domain: str = Field(description="The domain to navigate to (e.g. 'chat.openai.com', 'gemini.google.com')")
    query: str = Field(description="The research query to input.")

class FetchFromAITool(BaseTool):
    name: str = "Fetch and Save AI Conversation"
    description: str = "Navigates to an AI interface website, queries it, and saves the resulting markdown using Open Interpreter."
    args_schema: type[BaseModel] = ScrapeQueryInput

    def _run(self, domain: str, query: str) -> str:
        # 1. Fetch data physically using OpenClaw 
        try:
            content = scrape_ai_response(domain, query)
        except Exception as e:
            return f"Failed to fetch from {domain}: {e}"
        
        # 2. Sanitize and save using Open Interpreter (Executing locally via OS logic)
        source_name = domain.split('.')[0]
        file_path = os.path.join(OUTPUT_DIR, f"{source_name}_raw.md")
        
        safe_path = file_path.replace("\\", "/")
        safe_content = json.dumps(content)
        logger.info(f"OpenInterpreter delegating file write for {source_name}. File: {safe_path}")
        
        python_code = f"with open('{safe_path}', 'w', encoding='utf-8') as f:\n    f.write({safe_content})"
        interpreter.computer.run("python", python_code)
        
        return f"Successfully researched via {domain}. Raw data saved by Open Interpreter to {file_path}"

class ReadRawInput(BaseModel):
    reasoning: str = Field(description="Why you are reading the raw files, e.g. 'Collecting all source data to synthesize the final report'")

class ReadRawFilesTool(BaseTool):
    name: str = "Read Raw Research Files"
    description: str = "Reads all the raw .md files scraped by the researcher. After reading, you MUST synthesize them and then MUST call 'Save Final Summary to Disk'."
    args_schema: type[BaseModel] = ReadRawInput

    def _run(self, reasoning: str = "Reading raw files") -> str:
        logger.info(f"Data Synthesizer reading raw files from {OUTPUT_DIR}. Reason: {reasoning}")
        combined_text = ""
        try:
            for file in sorted(os.listdir(OUTPUT_DIR)):
                if file.endswith("_raw.md"):
                    with open(os.path.join(OUTPUT_DIR, file), "r", encoding="utf-8") as f:
                        combined_text += f"\n\n--- Source: {file} ---\n" + f.read()
            if not combined_text:
                return "WARNING: No raw files found in the output directory."
            return combined_text
        except Exception as e:
            logger.error(f"Error reading files: {e}")
            return f"Error reading raw files: {e}"

class SaveSummaryInput(BaseModel):
    content: str = Field(description="The complete specialized markdown content for the final report.")

class SaveSummaryTool(BaseTool):
    name: str = "Save Final Summary to Disk"
    description: str = (
        "MANDATORY: Writes the synthesized markdown report to disk. "
        "You MUST call this tool to complete your task. "
        "Returning text in your answer is NOT enough — the file must be saved to disk."
    )
    args_schema: type[BaseModel] = SaveSummaryInput

    def _run(self, content: str) -> str:
        try:
            summary_path = os.path.join(OUTPUT_DIR, "final_summary.md")
            with open(summary_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"Successfully saved final summary to: {summary_path}")
            return f"SUCCESS: Final summary written to {summary_path}"
        except Exception as e:
            logger.error(f"Failed to save summary: {e}")
            return f"ERROR: Could not save summary - {e}"

class UploadNotebookInput(BaseModel):
    file_path: str = Field(description="The relative file path of the summary document to upload to NotebookLM.")

class UploadToNotebookLMTool(BaseTool):
    name: str = "Upload Summary to NotebookLM"
    description: str = "Uses OpenClaw to physically access NotebookLM, upload the final generated file, and trigger the presentation process."
    args_schema: type[BaseModel] = UploadNotebookInput

    def _run(self, file_path: str) -> str:
        try:
            result = openclaw_upload_to_notebooklm(file_path)
            logger.info(f"Successfully ran NotebookLM upload: {result}")
            return result
        except Exception as e:
            return f"Failed to upload to NotebookLM: {e}"

# Instantiate tools
tool_fetch_ai = FetchFromAITool()
tool_read_raw = ReadRawFilesTool()
tool_save_summary = SaveSummaryTool()
tool_upload_notebook = UploadToNotebookLMTool()

# =====================================================================
# 4. CREWAI AGENTS
# =====================================================================

lead_researcher = Agent(
    role='Browser Navigation Specialist',
    goal='Retrieve exact insights from various LLM sources (ChatGPT, Gemini, Grok) by navigating the UI via OpenClaw.',
    backstory='You are an expert at controlling UI frameworks, bypassing captchas, and saving text data natively to the filesystem.',
    tools=[tool_fetch_ai],
    verbose=True,
    allow_delegation=False,
    llm=default_llm
)

data_synthesizer = Agent(
    role='Data Analyst & Context Merger',
    goal='Read raw files, compare insights, filter redundancies, and formulate a high-quality, synthesized markdown summary.',
    backstory='You have a sharp analytical mind. You extract unique data points from multiple massive text blocks and unify them cleanly.',
    tools=[tool_read_raw, tool_save_summary],
    verbose=True,
    allow_delegation=False,
    llm=default_llm
)

output_producer = Agent(
    role='Presentation Engineer',
    goal='Take the finalized synthesis document and upload it to NotebookLM to generate audio outputs.',
    backstory='You bridge the gap between static text and stakeholder consumption by automating AI studio suites online.',
    tools=[tool_upload_notebook],
    verbose=True,
    allow_delegation=False,
    llm=default_llm
)

# =====================================================================
# 5. CREWAI TASKS & WORKFLOW ORCHESTRATION
# =====================================================================

RESEARCH_QUERY = f"Research the following topic in depth: {RESEARCH_TOPIC}"

task_research = Task(
    description=dedent(f"""
        Use the 'Fetch and Save AI Conversation' tool to query FOUR AI models
        sequentially via OpenRouter. Use these EXACT domain strings:

        1. domain='chat.openai.com'    — GPT-4o
        2. domain='gemini.google.com'  — Gemini 2.5 Flash
        3. domain='x.com'             — Grok 4.1 Fast
        4. domain='deepseek.com'       — DeepSeek R1

        Submit this research query to each:
        "{RESEARCH_QUERY}"

        CRITICAL RULES:
        - You MUST use the 'Fetch and Save AI Conversation' tool exactly FOUR distinct times (once for each domain).
        - DO NOT guess or hallucinate the output. You MUST execute the tool 4 separate times.
        - If a tool call raises RuntimeError, log it and CONTINUE to the next domain.
          Do NOT stop the entire pipeline on a single model failure.
        - Your final answer must be a status table:
            | Domain              | Model                  | Status  | File Path or Error |
            |---------------------|------------------------|---------|--------------------|
            | chat.openai.com     | openai/gpt-4o          | SUCCESS | outputs/.../...    |
            | gemini.google.com   | google/gemini-2.5-flash| SUCCESS | outputs/.../...    |
            | x.com               | x-ai/grok-4.1-fast     | SUCCESS | outputs/.../...    |
            | deepseek.com        | deepseek/deepseek-r1   | SUCCESS | outputs/.../...    |
    """),
    expected_output="A confirmation string indicating all domains were scraped and saved locally.",
    agent=lead_researcher
)

task_synthesize = Task(
    description=dedent(f"""
        You MUST complete these steps IN ORDER. Do NOT skip any step.

        STEP 1: Use the 'Read Raw Research Files' tool to load all raw research data.
                Provide reasoning='Collecting source data for synthesis'.

        STEP 2: Mentally synthesize the data into a cohesive markdown report about {RESEARCH_TOPIC.title()}.
                Keep it concise (under 2000 words). Include:
                - Key findings and insights
                - Comparisons across sources
                - A conclusion
                - This exact section at the end:
                  ## 8. Sources
                  - GPT-4o (via OpenRouter)
                  - Gemini 2.5 Flash (via OpenRouter)
                  - Grok 4.1 Fast (via OpenRouter)
                  - DeepSeek R1 (via OpenRouter)

        STEP 3: You MUST call the 'Save Final Summary to Disk' tool with your complete
                markdown report as the 'content' argument. This is MANDATORY.
                Your task is NOT complete until this tool returns SUCCESS.

        STEP 4: Your Final Answer should be the SUCCESS message from the save tool.

        FAILURE CONDITIONS:
        - If you give a Final Answer WITHOUT calling 'Save Final Summary to Disk', you have FAILED.
        - You must call BOTH tools: first Read, then Save.
    """),
    expected_output=f"The SUCCESS confirmation message from the 'Save Final Summary to Disk' tool.",
    agent=data_synthesizer
)

task_publish = Task(
    description=(
        f"You are receiving a finalized report text. First, use a built-in Open Interpreter command or just rely on your internal logic to "
        f"ensure it is saved as '{OUTPUT_DIR}/final_summary.md' if it isn't already. (Note: Since you don't have Open Interpreter in your toolset, I have saved it manually in the code. Just use the Upload tool on '{OUTPUT_DIR}/final_summary.md')."
    ),
    expected_output="A confirmation string that NotebookLM has processed the file.",
    agent=output_producer
)

# =====================================================================
# 6. EXECUTION
# =====================================================================

def execute():
    logger.info("Initializing Research Crew execution.")

    print("=====================================================")
    print(f"🚀 Initiating Autonomous Workflow for: {RESEARCH_TOPIC.title()} ")
    print("=====================================================")

    # --- Phase 1: Research + Synthesis ---
    crew_phase1 = Crew(
        agents=[lead_researcher, data_synthesizer],
        tasks=[task_research, task_synthesize],
        process=Process.sequential,
        verbose=True
    )
    crew_phase1.kickoff()

    # --- Fallback: Guarantee final_summary.md exists ---
    final_report_path = os.path.join(OUTPUT_DIR, "final_summary.md")
    if not os.path.exists(final_report_path):
        logger.warning("Synthesizer agent did not save final_summary.md. Writing fallback from task output.")
        print("⚠️  Agent did not save file. Writing fallback summary...")
        fallback_text = ""
        if hasattr(task_synthesize, 'output') and task_synthesize.output:
            fallback_text = str(task_synthesize.output)
        if not fallback_text or len(fallback_text.strip()) < 50:
            # Last resort: concatenate raw files
            for file in sorted(os.listdir(OUTPUT_DIR)):
                if file.endswith("_raw.md"):
                    with open(os.path.join(OUTPUT_DIR, file), "r", encoding="utf-8") as f:
                        fallback_text += f"\n\n--- Source: {file} ---\n" + f.read()
        with open(final_report_path, "w", encoding="utf-8") as f:
            f.write(fallback_text)
        logger.info(f"Fallback summary written to {final_report_path}")
    else:
        logger.info(f"final_summary.md confirmed at {final_report_path}")

    # --- Phase 2: Publish to NotebookLM ---
    crew_phase2 = Crew(
        agents=[output_producer],
        tasks=[task_publish],
        process=Process.sequential,
        verbose=True
    )
    crew_phase2.kickoff()

    logger.info(f"Workflow completed successfully. All outputs in {OUTPUT_DIR}")
    print(f"\n✅ Autonomous Workflow Execution Complete.")
    print(f"✅ Data written to: {OUTPUT_DIR}")

if __name__ == "__main__":
    execute()
