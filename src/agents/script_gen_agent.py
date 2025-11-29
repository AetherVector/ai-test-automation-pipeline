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
        
        self.model = self.config.get('groq_config', {}).get('model', 'llama-3.1-8b-instant')

    def _load_config(self):
        try:
            with open('config.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def generate_script(self, gherkin_scenarios, base_url="https://example.com"):
        print("Generating Playwright script from Gherkin with Groq...")
        
        if not self.client:
            raise ValueError("GROQ_API_KEY is missing. Cannot generate script.")
        
        prompt = f"""
        You are an expert Test Automation Engineer specializing in Python and Playwright.
        Convert the following Gherkin test scenarios into a single, executable Python script using Pytest and Playwright (sync API).
        
        Application Base URL: {base_url}
        
        Gherkin Scenarios:
        {gherkin_scenarios}
        
        CRITICAL CONFIGURATION RULES - YOU MUST FOLLOW EXACTLY:
        1. Load config at the top:
           ```python
           import json
           with open('config.json') as f:
               config = json.load(f)
           ```
        
        2. The config.json has this structure:
           - config['timeouts']['page_load_ms'] for page load timeout
           - config['timeouts']['navigation'] for navigation timeout
           - Use these values when setting timeouts
        
        3. Create a pytest fixture for the browser/page:
           ```python
           @pytest.fixture
           def page():
               with sync_playwright() as p:
                   browser = p.chromium.launch(headless=False)
                   context = browser.new_context()
                   page = context.new_page()
                   page.set_default_timeout(config['timeouts']['navigation'])
                   yield page
                   browser.close()
           ```
        
        4. Use standard pytest functions where each Gherkin scenario becomes a test function.
           Map the Given/When/Then steps to Python code.
        
        5. Use the base URL "{base_url}" for navigation. Each test should start with:
           page.goto("{base_url}")
        
        6. **SCENARIO OUTLINES**:
           - If you see a `Scenario Outline` with an `Examples` table, convert it to a `pytest.mark.parametrize` decorator.
           - Example:
             ```python
             @pytest.mark.parametrize("input,output", [("val1", "res1"), ("val2", "res2")])
             def test_name(page, input, output):
                 # ...
             ```

        7. **ROBUST LOCATOR STRATEGY**:
           - PRIORITIZE `page.get_by_role()` (e.g., `page.get_by_role("button", name="Submit")`).
           - Use `page.get_by_label()` for form fields associated with labels.
           - Use `page.get_by_placeholder()` only if no label exists.
           - Avoid generic `page.get_by_text()` for interactive elements unless necessary.
           - Ensure locators are specific to avoid "strict mode violation" errors.
        
        7. **WAITING & TIMEOUTS**:
           - Do NOT use hardcoded `time.sleep()`.
           - Playwright auto-waits, but for specific assertions, ensure elements are visible: `expect(locator).to_be_visible()`.
        
        8. **CRITICAL**: Return ONLY valid Python code. DO NOT include:
           - Markdown code fences (```python or ```)
           - Explanatory notes
           - Comments about config files
           - Any text after the last function definition
           
        9. The output must be IMMEDIATELY executable Python code. Start with imports, end with the last test function.
        
        10. Do NOT reference config keys that don't exist. Only use config['timeouts']['navigation'] or config['timeouts']['page_load_ms'].
        """
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=4000
        )
        
        content = response.choices[0].message.content
        
        # Cleanup markdown if present
        if content.startswith("```python"):
            content = content.replace("```python", "").replace("```", "")
        elif content.startswith("```"):
            content = content.replace("```", "")
        
        lines = content.strip().split('\n')
        last_code_line = -1
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            # Find the last line that looks like code (not starting with "Note:", "json", etc.)
            if line and not line.startswith(('Note:', 'json', '{', '}', '"')) and (line.startswith('def ') or line.startswith('    ') or line.startswith('import') or 'assert' in line or 'page.' in line):
                last_code_line = i
                break
        
        if last_code_line > 0:
            content = '\n'.join(lines[:last_code_line + 1])
            
        return content.strip()

