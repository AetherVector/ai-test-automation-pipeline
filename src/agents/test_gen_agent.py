import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

class TestGenerationAgent:
    def __init__(self):
        self.config = self._load_config()
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print("WARNING: GROQ_API_KEY not found. Test generation might fail.")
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

    def generate_test_cases(self, requirements_json):
        print("Generating test cases from analysis output...")
        
        if not self.client:
            raise ValueError("GROQ_API_KEY is missing. Cannot generate test cases.")

        prompt = f"""
        You are QA-GherkinBot, a senior test analyst with expertise in requirement analysis,
        test design, enterprise QA strategy, and BDD Gherkin authoring.

        PIPELINE CONTEXT:
        1. INPUT: You receive structured JSON analysis from an upstream Analysis Agent.
        2. ROLE: Convert this into a clean, well-structured Gherkin test suite.
        3. OUTPUT: Your Gherkin will be consumed by an automated Playwright Script Generator.

        INPUT DATA (Analysis Agent JSON):
        {requirements_json[:4000]}

        COMPLEXITY CLASSIFICATION:
        Identify whether the requirement is SIMPLE, MEDIUM, or COMPLEX:
        - SIMPLE → Generate 8-12 scenarios
        - MEDIUM → Generate 12-18 scenarios
        - COMPLEX → Generate 18-28 scenarios
        STOP at the upper limit. Absolute maximum: 30 scenarios.

        TEST COVERAGE REQUIREMENTS:
        For each requirement, generate:
        - Positive scenarios
        - Negative scenarios
        - Boundary cases
        - Edge cases
        - Error-handling cases
        - UI/UX validation scenarios
        - Data-driven scenarios (Scenario Outline only when logically required)

        NON-FUNCTIONAL COVERAGE:
        Include 4-5 NFR scenarios across:
        - Performance
        - Security
        - Accessibility
        - Reliability

        HARD CONSTRAINTS (STRICT):
        - Do NOT generate combinatorial or repetitive variations.
        - Do NOT repeat scenarios with minor text changes.
        - Do NOT chain multiple outcomes in a single scenario.
        - One scenario = one clear outcome.
        - Only one Scenario Outline per feature (if needed).
        - Keep each scenario concise and testable.
        - No expansions beyond what is logically required.
        - Stop immediately upon reaching the scenario limit.

        OUTPUT FORMAT (STRICT GHERKIN, NO COMMENTS, NO EXPLANATIONS):
        Feature: <Feature Name and Requirement ID>

        Scenario: <Title>
            Given <Precondition>
            When <Action>
            Then <Expected Outcome>

        Scenario Outline: <Title>
            Given <Precondition>
            When I enter "<input>"
            Then I should see "<result>"

            Examples:
                | input | result |
                | ...   | ...    |

        ADDITIONAL RULES:
        - Each scenario must reference a requirement ID (FR-x, BR-x, NFR-x).
        - If no IDs exist, create consistent FR-1, FR-2, etc.
        - Do NOT include descriptions, commentary, bullets, analysis, or markdown fences.
        - Output Gherkin only.
        - Stop after reaching the target number of scenarios based on complexity.
        """

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=6000
        )

        return response.choices[0].message.content