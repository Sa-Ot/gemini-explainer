import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).parent.parent
SCRIPT = PROJECT_DIR / "explainer" / "main.py"
DEMO_PPTX = Path(__file__).parent / "demo.pptx"
OUTPUT_JSON = DEMO_PPTX.with_suffix(".json")


def test_script_creates_output_json():
    OUTPUT_JSON.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, str(SCRIPT), str(DEMO_PPTX)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert OUTPUT_JSON.exists()
