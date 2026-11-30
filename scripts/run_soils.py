"""Rebuild soil layers, group map and checks from the saved soil tables (no internet needed).
Climate outputs are not touched. To re-download soil data run 06 then 07 first."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for step in ["08_soil_layers.py", "09_group_map.py", "10_verify_soils.py"]:
    print(f"\n===== {step} =====", flush=True)
    if subprocess.run([sys.executable, str(HERE / step)], cwd=HERE).returncode:
        sys.exit(f"Stopped: {step} failed")
print("\nSoil steps completed.")
