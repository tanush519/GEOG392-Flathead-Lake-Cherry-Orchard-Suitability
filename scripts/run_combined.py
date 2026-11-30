"""Rebuild the earlier (18 Nov) combined model, map and checks (no internet needed).
Writes only to outputs/combined/. Requires the climate and soil outputs to exist."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for step in ["11_combined_model.py", "12_combined_map.py", "13_verify_combined.py"]:
    print(f"\n===== {step} =====", flush=True)
    if subprocess.run([sys.executable, str(HERE / step)], cwd=HERE).returncode:
        sys.exit(f"Stopped: {step} failed")
print("\nCombined model steps completed.")
