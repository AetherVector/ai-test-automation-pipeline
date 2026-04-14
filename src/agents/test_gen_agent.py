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

    # ─────────────────────────────────────────────────────────────
    # SYSTEM PROMPT — shared identity for all generation calls
    # ─────────────────────────────────────────────────────────────
    SYSTEM_PROMPT = (
        "You are QA-GherkinBot, a principal-level QA architect with 15+ years of "
        "experience in enterprise test strategy, ISTQB Advanced certification, and "
        "BDD/Gherkin authoring for Fortune-500 delivery pipelines.\n"
        "You never produce placeholder or filler scenarios. Every scenario you write "
        "could be handed to a manual tester or fed into Playwright and executed immediately."
    )

    def generate_test_cases(self, requirements_json, previous_scenarios=None):
        print("Generating test cases from analysis output...")

        if not self.client:
            raise ValueError("GROQ_API_KEY is missing. Cannot generate test cases.")

        diff_instr = ""
        if previous_scenarios:
            diff_instr = f"""
--- DIFF MODE (comparing with previous version) ---
Previous scenarios:
{previous_scenarios}

Rules for diff mode:
1. NEW scenario → prefix title with [NEW].
2. Modified scenario (requirement changed) → prefix with [UPDATED].
3. Unchanged scenario → prefix with [UNCHANGED].
Keep scenario IDs (SC-xxx) consistent with the previous version where applicable.
"""
            tag_prefix = "[NEW/UPDATED/UNCHANGED] "
        else:
            tag_prefix = ""

        prompt = f"""PIPELINE CONTEXT:
You receive structured JSON from an upstream Analysis Agent. Convert it into a
production-grade Gherkin test suite that will be consumed by Playwright automation.

INPUT DATA (Analysis Agent JSON):
{requirements_json[:3000]}
{diff_instr}

═══════════════════════════════════════════════════
MANDATORY TEST DESIGN TECHNIQUES (ISTQB-aligned)
═══════════════════════════════════════════════════
Apply ALL of the following systematically for every identified feature:

1. EQUIVALENCE PARTITIONING
   - Identify valid and invalid equivalence classes for each input field.
   - Write at least one scenario per class.
   - Use CONCRETE values: "john.doe@company.com" not "<email>".

2. BOUNDARY VALUE ANALYSIS (BVA)
   - For numeric/length constraints, test: min-1, min, min+1, max-1, max, max+1.
   - Example: If username is 3-20 chars → test 2 chars, 3 chars, 20 chars, 21 chars.

3. DECISION TABLE TESTING
   - For features with multiple conditions (e.g., login + role + status), cover
     key condition combinations. Use Scenario Outline with Examples table.

4. STATE TRANSITION TESTING
   - For entities with states (e.g., order: pending→confirmed→shipped→delivered),
     test valid transitions AND invalid transitions (e.g., shipped→pending).

5. ERROR GUESSING
   - Based on common real-world defects: empty submits, double-clicks, special
     characters (é, ñ, 中文), SQL injection ("'; DROP TABLE--"), XSS ("<script>alert(1)</script>"),
     whitespace-only input, extremely long input (500+ chars).

═══════════════════════════════════════════════════
COVERAGE CATEGORIES (generate scenarios in this order)
═══════════════════════════════════════════════════

A. HAPPY PATH (2-4 scenarios per feature)
   - Primary use case with valid data, asserting exact expected outcome.

B. NEGATIVE / VALIDATION (3-5 per feature)
   - Each invalid input class: empty, wrong format, out-of-range, forbidden chars.
   - Assert the EXACT error message text (infer from BRD or use realistic ones like
     "Username must be between 3 and 20 characters").

C. BOUNDARY (2-3 per feature)
   - Min/max edges with concrete values.

D. INTEGRATION / WORKFLOW (2-3 total)
   - Multi-step end-to-end journeys: e.g., register → verify email → login → perform action.

E. ERROR HANDLING & RECOVERY (2-3 total)
   - Network timeout simulation, server error handling, session expiry behavior.

F. SECURITY (2-3 total)
   - XSS payload in input fields, SQL injection in search/login, unauthorized access
     to protected routes, CSRF token validation.

G. ACCESSIBILITY (1-2 total)
   - Tab-order navigation through form fields, ARIA label presence on interactive elements,
     color contrast compliance on error states.

H. PERFORMANCE (1-2 total)
   - Page load within threshold, response time for critical actions under normal load.

═══════════════════════════════════════════════════
SCENARIO COUNT TARGETS
═══════════════════════════════════════════════════
- SIMPLE requirements → 20-25 scenarios
- MEDIUM requirements → 25-35 scenarios
- COMPLEX requirements → 35-45 scenarios
Absolute cap: 45. Stop immediately when target is reached.

═══════════════════════════════════════════════════
HARD RULES (violation = failure)
═══════════════════════════════════════════════════
- ONE scenario = ONE testable assertion. Never chain multiple Then outcomes.
- Use Scenario Outline ONLY for data-driven cases with 3+ data rows.
- Every step must use CONCRETE values: "admin@test.com", "P@ssw0rd123", "12345".
  NEVER use abstract placeholders like <valid_email> without an Examples table.
- Every scenario MUST have at least: Given (precondition), When (action), Then (assertion).
- Include the expected UI text, error message, or state change in the Then step.
- NEVER produce filler like "Scenario: Scenario" or "Scenario: Test".
- Each scenario title must be unique and descriptive of what it verifies.
- Reference requirement IDs (FR-x, BR-x, NFR-x). Create them if absent.
- NO markdown, NO commentary, NO bullets. Output only valid Gherkin.

═══════════════════════════════════════════════════
OUTPUT FORMAT
═══════════════════════════════════════════════════
Feature: <Feature Name> (FR-x)

Scenario: {tag_prefix}<Descriptive Title> (ID: SC-xxx)
    Given <concrete precondition>
    When <concrete action>
    Then <concrete expected outcome with exact text/values>

Scenario Outline: {tag_prefix}<Descriptive Title> (ID: SC-xxx)
    Given <precondition>
    When I enter "<field_value>"
    Then I should see "<expected_result>"
    Examples:
        | field_value     | expected_result            |
        | concrete_val_1  | concrete_expected_1        |
        | concrete_val_2  | concrete_expected_2        |
"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.15,
            max_tokens=4096,
        )
        return response.choices[0].message.content

    def regenerate_rejected_cases(
        self,
        requirements_json: str,
        rejected_cases: str,
        rejection_reasons: dict | None = None,
    ) -> str:
        """Regenerate alternatives for rejected test cases.

        Args:
            requirements_json: Full analysis JSON from the Analysis Agent.
            rejected_cases: Gherkin text of all rejected scenarios.
            rejection_reasons: Optional dict mapping scenario index (str) to
                the human-provided reason for rejection.
        """
        print("Regenerating test cases for rejected scenarios...")
        if not self.client:
            raise ValueError("GROQ_API_KEY is missing. Cannot generate test cases.")

        # Build a human-feedback section if reasons were provided
        reason_block = ""
        if rejection_reasons:
            lines = []
            for idx, reason in rejection_reasons.items():
                if reason and reason.strip():
                    lines.append(f"  - SC-{int(idx):03d}: {reason.strip()}")
            if lines:
                reason_block = (
                    "\nHUMAN REVIEWER FEEDBACK (reasons for rejection):\n"
                    + "\n".join(lines)
                    + "\n\nUse this feedback to understand what was wrong and avoid "
                    "repeating the same mistakes.\n"
                )

        prompt = f"""PIPELINE CONTEXT:
A human QA reviewer has REJECTED the scenarios below. Your job is to generate
FUNDAMENTALLY DIFFERENT replacement scenarios — not minor rewordings.

INPUT DATA (Analysis Agent JSON):
{requirements_json[:3000]}

REJECTED SCENARIOS:
{rejected_cases}
{reason_block}
REGENERATION RULES:
1. Analyze each rejected scenario to understand the feature area it targeted.
2. Generate 1-2 REPLACEMENT scenarios per rejected scenario.
3. Each replacement must test the SAME feature area but with a DIFFERENT approach:
   - Different input data, different user flow, different assertion angle.
   - If the original was a happy-path, write a boundary or negative case instead.
   - If the original was too vague, add concrete values, exact error messages.
4. Prefix EVERY replacement title with [REGENERATED].
5. Include a reference to the original scenario being replaced in the title,
   e.g., "Scenario: [REGENERATED] Strict Email Format Validation (replaces SC-005) (ID: SC-xxx)"
6. Apply the same quality standards as initial generation:
   - Concrete test data, exact expected outcomes, one assertion per scenario.
   - At least Given + When + Then in every scenario.

HARD RULES:
- Do NOT re-output the rejected scenarios with cosmetic changes.
- Do NOT produce filler or placeholder scenarios.
- Every Then step must assert a specific, verifiable outcome.
- NO markdown, NO commentary. Output only valid Gherkin.

OUTPUT FORMAT:
Scenario: [REGENERATED] <Descriptive Title> (replaces SC-xxx) (ID: SC-xxx)
    Given <concrete precondition>
    When <concrete action>
    Then <concrete expected outcome>
"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=3000,
        )
        return response.choices[0].message.content