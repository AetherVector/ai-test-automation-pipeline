import os
from dotenv import load_dotenv

load_dotenv()
from agents.analysis_agent import AnalysisAgent
from agents.test_gen_agent import TestGenerationAgent
from agents.script_gen_agent import ScriptGenerationAgent

def main():
    # 1. Setup
    input_dir = "input"
    output_dir = "output"
    os.makedirs(output_dir, exist_ok=True)
    
    # Ask for input file
    print("Please enter the path to your input file (screenshot, PDF, DOCX, or TXT):")
    user_input = input("Input Path: ").strip().strip('"').strip("'")
    
    # Handle both absolute paths and paths relative to input_dir
    if os.path.exists(user_input):
        input_file = user_input
    elif os.path.exists(os.path.join(input_dir, user_input)):
        input_file = os.path.join(input_dir, user_input)
    else:
        print(f"Error: File not found: {user_input}")
        return

    print(f"Starting pipeline for: {input_file}")
    
    # Ask for base URL
    print("\nPlease enter the base URL of the application to test (e.g., https://example.com):")
    base_url = input("Base URL: ").strip()
    
    if not base_url:
        print("Warning: No base URL provided. Using placeholder.")
        base_url = "https://example.com"

    # 2. Initialize Agents
    try:
        analyst = AnalysisAgent()
        qa_engineer = TestGenerationAgent()
        automation_engineer = ScriptGenerationAgent()
    except Exception as e:
        print(f"Error initializing agents: {e}")
        return

    # 3. Pipeline Execution
    
    # Step 1: Analysis
    try:
        requirements = analyst.analyze_input(input_file)
        print("\n--- Requirements Analysis ---\n", requirements)
    except Exception as e:
        print(f"Error during analysis: {e}")
        return
    
    # Step 2: Test Generation
    try:
        test_cases = qa_engineer.generate_test_cases(requirements)
        print("\n--- Generated Test Cases ---\n", test_cases)
    except Exception as e:
        print(f"Error during test generation: {e}")
        return
    
    # Step 3: Script Generation
    try:
        script_content = automation_engineer.generate_script(test_cases, base_url)
        script_path = os.path.join(output_dir, "test_generated.py")
        with open(script_path, "w") as f:
            f.write(script_content)
        print(f"\n--- Generated Script saved to {script_path} ---")
        print("\n Pipeline completed successfully!")
        print(f" Test script generated at: {script_path}")
        print("\nTo run the tests manually, use:")
        print(f"  pytest {script_path} --html=report.html --self-contained-html")
    except Exception as e:
        print(f"Error during script generation: {e}")
        return

if __name__ == "__main__":
    main()
