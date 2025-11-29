import sys
import os
sys.path.append(os.path.join(os.getcwd(), 'src'))
from agents.test_gen_agent import TestGenerationAgent

dummy_requirements = """
{
    "elements": [
        {"type": "input", "label": "Username", "id_suggestion": "username"},
        {"type": "input", "label": "Password", "id_suggestion": "password"},
        {"type": "button", "label": "Login", "id_suggestion": "login_btn"}
    ],
    "functionality": "Login page for user authentication."
}
"""

try:
    agent = TestGenerationAgent()
    print("Generating tests...")
    result = agent.generate_test_cases(dummy_requirements)
    print("\n--- Result Preview ---")
    print(result[:500])
    print("\n--- Length Check ---")
    print(f"Length: {len(result)} chars")
    if len(result) > 5000:
        print("FAIL: Output too long!")
    else:
        print("SUCCESS: Output length is reasonable.")
except Exception as e:
    print(f"Error: {e}")
