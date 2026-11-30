"""Rebuild the slope analysis. Step 17 downloads the DEM (internet) only if data/dem/ has no DEM yet;
steps 18-21 run offline. Writes data/dem/, slope rasters in data/processed/, and outputs/slope/."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
steps = ["18_slope.py", "19_slope_analysis.py", "20_slope_map.py", "21_verify_slope.py"]
if not (HERE.parent / "data" / "dem" / "usgs_3dep_13as_flathead.tif").exists():
    steps.insert(0, "17_fetch_dem.py")
for step in steps:
    print(f"\n===== {step} =====", flush=True)
    if subprocess.run([sys.executable, str(HERE / step)], cwd=HERE).returncode:
        sys.exit(f"Stopped: {step} failed")
print("\nSlope steps completed.")
