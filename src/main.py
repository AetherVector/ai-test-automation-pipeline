import os
from dotenv import load_dotenv

load_dotenv()
from pipeline import AutomationPipeline

def main():
    input_dir = "input"
    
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
    
    print("\nPlease enter the base URL of the application to test:")
    base_url = input("Base URL: ").strip()

    try:
        pipeline = AutomationPipeline()
        result = pipeline.run(input_file, base_url)
        print("\n--- Requirements Analysis ---\n", result.analysis)
        print("\n--- Generated Test Cases ---\n", result.test_cases)
        print(f"\n--- Generated Script saved to {result.script_path} ---")
        print("\n Pipeline completed successfully!")
        print(f" Test script generated at: {result.script_path}")
        print("\nTo run the tests manually, use:")
        print(f"  pytest {result.script_path} --html=report.html --self-contained-html")
    except Exception as e:
        print(f"Error during pipeline execution: {e}")
        return

if __name__ == "__main__":
    main()
