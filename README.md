# Agentic AI-Powered Test Automation Pipeline

An autonomous, multi-agent AI system designed to transform raw business requirements (BRD) into executable Playwright test scripts. The pipeline operates entirely on collaborative agentic principles: specialized AI agents work together dynamically to interpret context, author structured Gherkin BDD (Behavior-Driven Development) format scenarios (i.e Given, When, Then) and synthesize runnable Python code. The architecture integrates a Human-in-the-Loop (HITL) mechanism where reviewers curate the generated test suite. Rather than static text replacement, rejected scenarios—augmented with human feedback—trigger an intelligent agentic regeneration loop that automatically synthesizes fundamentally different test structures based on deep contextual understanding.

---

## Architecture Block Diagram
<img width="700" height="600" alt="image" src="https://github.com/user-attachments/assets/6ca38643-c00c-43fb-b6ab-9e5c85a95074" />

## Pipeline Flow Diagram
<img width="700" height="700" alt="image" src="https://github.com/user-attachments/assets/56132334-0063-487b-8084-9d4f0fd7a1cd" />

---

## How the Agents Work

The core agentic pipeline is divided into specialized functional layers (as outlined in the architecture diagram) that interact with external models (e.g., Llama 3.1 via Groq, Mistral/LLaVA via Ollama) and external tools (Playwright, LangChain).

### Perception Agent (Implemented via `AnalysisAgent`)

Perception agent takes raw input and extract structured, testable requirements.
 It parse content to focus exclusively on functional logic — business rules, data constraints, if-then workflows, and expected error messages then pass the interpreted data forward as structured JSON containing features, rules, workflows, and failure scenarios.

### Reasoning Agents (Implemented via `TestGenerationAgent`)

This is the core planning engine of the system responsible for **Test Case Scenario Generation**. It receives the interpreted data from the Perception Agent and autonomously authors production-grade draft test cases exclusively in the Gherkin BDD format. Operating as an expert QA architect persona, the agentic reasoning logic ensures high coverage by systematically applying advanced test design techniques:

- **Equivalence Partitioning** — generating valid and invalid input classes with concrete values
- **Boundary Value Analysis** — calculating min-1, min, min+1, max-1, max, max+1 for every constraint
- **Decision Table Testing** — mapping condition combinations via Scenario Outlines with Examples tables
- **State Transition Testing** — mapping valid and invalid state transitions for stateful entities
- **Error Guessing** — injecting edge cases like empty submits, special characters, SQL injection, XSS, and long inputs

The generated scenarios span eight distinct **test case types**: Positive/Happy Path, Negative/Validation, Edge Case/Boundary, Integration/Workflow, Error Handling, Security, Accessibility, and Performance. Each scenario is strictly formatted with concrete data, exact expected outcomes, and a single testable assertion.

These draft test cases are then sent to the Human-in-the-Loop review board. Rejected cases trigger an intelligent **Regeneration** process: the Reasoning Agents receive the rejected scenarios alongside the reviewer's feedback and original context, synthesizing fundamentally different replacement strategies rather than simple cosmetic rewrites.

### Script Generation Agent

Once test cases are approved by the QA Engineer in the HITL interface, the **Scripting Agent** converts accepted Gherkin scenarios into a single executable Python file using Pytest and Playwright's sync API. It automatically handles chunking for large test suites and generates inline fixtures so the code runs standalone.

---

## Project Structure

```
├── streamlit_app.py            # Interactive dashboard
├── config.json                 # Model and timeout configuration
├── requirements.txt
│
├── src/
│   ├── main.py                 # CLI entry point
│   ├── pipeline.py             # Orchestrates the three agents
│   ├── project_manager.py      # Project versioning and state persistence
│   └── agents/
│       ├── analysis_agent.py
│       ├── test_gen_agent.py
│       └── script_gen_agent.py
│
├── input/                      # Drop input documents here
├── output/                     # Generated scripts and project state
└── tests/
```

---

## Setup

**Prerequisites**: Python 3.10+, Ollama (for screenshot analysis), a Groq API key.

```bash
# Clone and set up
git clone https://github.com/<your-username>/ai-test-automation.git
cd ai-test-automation
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
playwright install

# Pull the vision model (only needed for screenshot input)
ollama pull llava-phi3

# Configure API key
echo GROQ_API_KEY=your_key_here > .env
```

---

## Usage

**Dashboard** (recommended):

```bash
streamlit run streamlit_app.py
```

Upload a document, name the project, set the target URL, and click "Start Analysis & Generation". Review scenarios on the board, reject any that need rework, then generate the final script.

**CLI**:

```bash
python src/main.py
```

## Tech Stack

- **Python** — core language
- **Streamlit** — interactive review dashboard
- **Groq API** — cloud LLM inference (Llama 3.1 8B)
- **Ollama** — local vision model inference
- **LangChain** — document loading (PyPDF, Docx2txt)
- **Playwright** — browser automation in generated tests
- **Pytest** — test runner and HTML report generation
- **Pillow** — image compression for vision analysis
