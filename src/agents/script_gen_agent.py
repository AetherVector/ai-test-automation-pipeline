import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()


class ScriptGenerationAgent:
    def __init__(self):
        self.config = self._load_config()
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            print("WARNING: GROQ_API_KEY not found. Script generation might fail.")
            self.client = None
        else:
            self.client = Groq(api_key=api_key)

        self.model = self.config.get("groq_config", {}).get(
            "model", "llama-3.1-8b-instant"
        )

    def _load_config(self):
        try:
            with open("config.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def generate_script(
        self, gherkin_scenarios, framework="Pytest", base_url="https://example.com"
    ):
        if not self.client:
            raise ValueError("GROQ_API_KEY is missing. Cannot generate script.")

        prompt = f"""
You are an expert Test Automation Engineer specializing in Python and Playwright.
Convert the following Gherkin test scenarios into a SINGLE standalone Python test file.
This script will be executed directly by an automated agent, so it MUST be perfectly valid Python with NO extra text.

Application Base URL: {base_url}

Gherkin Scenarios:
{gherkin_scenarios}

CRITICAL RULES FOR DIRECT EXECUTION:
1. Output ONLY the raw Python code. NO markdown formatting, NO markdown fences (```), and NO explanations before or after.
2. The output MUST be a single valid Python script. 
3. NEVER generate auxiliary files (e.g., 'pytest.ini', 'conftest.py'). Put EVERYTHING, including the `page` fixture, directly in this script.
4. DO NOT use comments to separate files (e.g., avoid `# test_script.py` or `# conftest.py`).
5. Include all necessary imports at the top (`pytest`, Playwright's `sync_playwright` and `expect`).
6. Use Playwright sync API.
7. Use `expect(locator).to_be_visible()` for assertions.
8. DO NOT RENUMBER TESTS. The generated test function names MUST exactly match the EXPLICIT Scenario IDs found in the Gherkin text. If the text says "(ID: SC-004)", the Python function MUST be named `def test_sc004`. Pay close attention to the ID in the parentheses!
"""

        import re
        
        # Split the scenarios by "Scenario:" or "Scenario Outline:" to chunk them
        # We split by 'Scenario' but keep the split token using positive lookahead
        raw_scenarios = re.split(r"(?=Scenario(?:\sOutline)?:)", gherkin_scenarios)
        # The first item might be the Feature: header, so isolate it
        feature_header = ""
        scenarios_list = []
        
        for part in raw_scenarios:
            if not part.strip(): continue
            if part.strip().startswith("Feature:"):
                feature_header = part
            else:
                scenarios_list.append(part)
        
        if not scenarios_list:
            # Fallback if parsing fails
            scenarios_list = [gherkin_scenarios]
            
        # Group into chunks of 10 to avoid token limits
        chunk_size = 10
        chunks = [scenarios_list[i:i + chunk_size] for i in range(0, len(scenarios_list), chunk_size)]
        
        all_cleaned_scripts = []
        is_first_chunk = True
        
        for chunk in chunks:
            chunk_text = feature_header + "\n\n" + "".join(chunk) if is_first_chunk else "".join(chunk)
            
            chunk_prompt = prompt.replace(gherkin_scenarios, chunk_text)
            
            # Remove conflicting prompt overrides. Let the LLM write a full valid script every time.
            chunk_prompt = prompt.replace(gherkin_scenarios, chunk_text)

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": chunk_prompt}],
                temperature=0.1,
                max_tokens=4096,
            )

            raw_content = response.choices[0].message.content
            cleaned = self._clean_generated_code(raw_content)
            
            if is_first_chunk:
                all_cleaned_scripts.append(cleaned.strip())
            else:
                # Programmatically extract only the test functions using regex,
                # discarding the redundant imports and page fixtures the LLM generates.
                pattern = re.compile(r"^def\s+test_[\s\S]*?(?=^def\s+test_|\Z)", re.MULTILINE)
                functions = [m.group(0).strip() for m in pattern.finditer(cleaned)]
                
                if functions:
                    all_cleaned_scripts.extend(functions)
                else:
                    all_cleaned_scripts.append(cleaned.strip())
            
            is_first_chunk = False

        final_script = "\n\n".join(all_cleaned_scripts)
        return final_script

    def _clean_generated_code(self, content: str) -> str:
        # Strip markdown fences if the LLM disobeys
        content = content.replace("```python", "").replace("```", "").strip()

        # Truncate at INI headers to avoid syntax errors
        for marker in ["# pytest.ini", "### pytest.ini", "[pytest]"]:
            idx = content.find(marker)
            if idx != -1:
                content = content[:idx].strip()

        # Remove hallucinated file separation comments so it forms a single script
        cleaned_lines = []
        for line in content.splitlines():
            stripped = line.strip()
            # Skip file header comments
            if stripped.startswith("#") and (".py" in stripped or ".ini" in stripped):
                continue
            
            # Legacy cleanup for assertions
            if stripped.startswith("assert ") and ".is_visible()" in stripped:
                locator = stripped.replace("assert ", "").replace(".is_visible()", "")
                cleaned_lines.append(f"    expect({locator}).to_be_visible()")
            else:
                cleaned_lines.append(line)

        content = "\n".join(cleaned_lines).strip()

        # Isolate the script starting from the first standard import
        first_import_idx = -1
        for token in ("import pytest", "import os", "import json", "from playwright"):
            idx = content.find(token)
            if idx != -1:
                if first_import_idx == -1 or idx < first_import_idx:
                    first_import_idx = idx
        
        if first_import_idx != -1:
            content = content[first_import_idx:]

        # Ensure expect is imported
        if "expect" not in content and "from playwright.sync_api import sync_playwright" in content:
            content = content.replace(
                "from playwright.sync_api import sync_playwright",
                "from playwright.sync_api import sync_playwright, expect",
            )

        return content.strip()
