"""Rebuild the four-factor model (Task 13), its maps and checks (no internet needed).
Writes only to outputs/four_factor/. Requires the climate, soil, revised and slope outputs to exist."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for step in [
    "22_four_factor_model.py",
    "23_four_factor_map.py",
    "23b_four_factor_single_map.py",
    "24_verify_four_factor.py",
]:
    print(f"\n===== {step} =====", flush=True)
    if subprocess.run([sys.executable, str(HERE / step)], cwd=HERE).returncode:
        sys.exit(f"Stopped: {step} failed")
print("\nFour-factor model steps completed.")
