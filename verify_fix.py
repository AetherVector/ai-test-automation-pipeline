import sys
import os
from pathlib import Path

PROJECT_ROOT = Path(os.getcwd()).resolve()
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    from pipeline import AutomationPipeline
    import inspect
    sig = inspect.signature(AutomationPipeline.generate_script_only)
    print(f"Signature of generate_script_only: {sig}")
    if 'framework' in sig.parameters:
        print("SUCCESS: 'framework' found in signature.")
    else:
        print("FAILURE: 'framework' NOT found in signature.")
except Exception as e:
    print(f"ERROR: {e}")
