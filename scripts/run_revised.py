"""Rebuild the revised (climate-in-score) model, comparison map and checks (no internet needed).
Writes only to outputs/revised/. Requires the climate, soil and combined outputs to exist."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for step in ["14_revised_model.py", "15_comparison_map.py", "16_verify_revised.py"]:
    print(f"\n===== {step} =====", flush=True)
    if subprocess.run([sys.executable, str(HERE / step)], cwd=HERE).returncode:
        sys.exit(f"Stopped: {step} failed")
print("\nRevised model steps completed.")
