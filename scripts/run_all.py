"""Run the full suitability workflow in order and stop at the first failure.

    conda activate geog392
    python scripts/run_all.py
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    "01_study_area_grid.py",
    "02_align_prism.py",
    "03_climate_suitability.py",
    "04_evaluate_and_map.py",
    "05_verify.py",
]

for step in STEPS:
    print(f"\n===== {step} =====", flush=True)
    r = subprocess.run([sys.executable, str(HERE / step)], cwd=HERE)
    if r.returncode != 0:
        sys.exit(f"Stopped: {step} failed (exit {r.returncode})")
print("\nAll steps completed.")
