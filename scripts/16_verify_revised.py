"""Step 16 - Verify the revised (climate-in-score) model. Exits with an error if a check fails."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

import config as C

spec = importlib.util.spec_from_file_location("r", Path(__file__).with_name("14_revised_model.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
M, OUT = R.M, R.OUT
fails = []


def check(name, ok, detail=""):
    """Print a PASS/FAIL line for one check and record failures."""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def rd(p):
    """Read band 1 of a raster and return it with its grid (CRS, transform, shape)."""
    with rasterio.open(p) as s:
        return s.read(1), (s.crs, s.transform, s.shape)


tmpl, ref = rd(C.PROCESSED / "grid_template.tif")
score, a = rd(OUT / "suitability_revised_equal_thirds.tif")
mask, b = rd(OUT / "revised_model_mask.tif")
omask, _ = rd(C.ROOT / "outputs" / "combined" / "combined_model_mask.tif")
check("revised rasters on the analysis grid", a == ref and b == ref)
check("same scored / excluded / unrated land as the original model", np.array_equal(mask, omask))
check("scores exist only on scored land", np.array_equal(np.isfinite(score), mask == 1))
check(
    "scores within 0-1",
    score[mask == 1].min() >= 0 and score[mask == 1].max() <= 1 + 1e-6,
    f"{score[mask == 1].min():.3f}-{score[mask == 1].max():.3f}",
)
check(
    "every scenario's weights sum to 1",
    all(abs(sum(w) - 1) < 1e-9 for w in R.SCENARIOS.values()) and all(abs(sum(w) - 1) < 1e-9 for w in R.SWEEP),
)
clim, _ = rd(C.OUT / "suitability_climate.tif")
d, _ = rd(M.SOIL_OUT / "soil_score_drainage.tif")
p, _ = rd(M.SOIL_OUT / "soil_score_ph.tif")
exp = (clim.astype(float) + d.astype(float) + p.astype(float)) / 3
check(
    "R1 = (climate + drainage + pH) / 3, recomputed from saved step-3 and soil rasters",
    np.allclose(score[mask == 1], exp[mask == 1], atol=1e-5),
    f"max diff {np.abs(score - exp)[mask == 1].max():.2e}",
)
orig, _ = rd(C.ROOT / "outputs" / "combined" / "suitability_combined.tif")
check(
    "R1 minus original = (climate - (drainage + pH)/2) / 3 on scored land",
    np.allclose((score - orig)[mask == 1], ((clim - (d.astype(float) + p) / 2) / 3)[mask == 1], atol=1e-5),
)
res = pd.read_csv(OUT / "revised_discrimination_auc.csv")
old = pd.read_csv(C.ROOT / "outputs" / "combined" / "discrimination_auc.csv")
mrg = res.merge(old, on=["model", "background"], suffixes=("", "_old"))
check(
    "climate-only and original model AUCs reproduce step 11 exactly",
    len(mrg) == 4
    and np.allclose(mrg.heldout_auc, mrg.heldout_auc_old)
    and np.allclose(mrg.auc_ci_low, mrg.auc_ci_low_old),
)
r1 = res[res.model == R.RECOMMENDED].set_index("background").heldout_auc
o1 = old[old.model == "Climate 1/3, drainage 1/3, pH 1/3"].set_index("background").heldout_auc
check(
    "R1 matches the equal-thirds sensitivity variant from step 11 (independent code path)",
    np.allclose(r1.sort_index(), o1.sort_index(), atol=0.0015),
    f"{r1.round(3).to_dict()}",
)
sw = pd.read_csv(OUT / "weight_sensitivity.csv")
check("weight sweep complete", len(sw) == len(R.SWEEP) and sw.notna().all().all(), f"{len(sw)} weightings")
sh = pd.read_csv(OUT / "map_class_shares.csv")
check(
    "map class shares sum to 100%",
    np.allclose(sh.original_pct_zone.sum(), 100, atol=0.3)
    and np.allclose(sh.recommended_pct_zone.sum(), 100, atol=0.3),
)
env = json.loads((C.OUT / "envelope_params.json").read_text())
check("climate criteria unchanged", env["weights"] == {"tmin_c": 0.5, "ppt_mm": 0.5} and env["tol_sd"] == 1.0)
spec_j = json.loads((OUT / "revised_model_spec.json").read_text())
check(
    "three-factor model labelled superseded and not validated",
    "superseded" in spec_j["status"] and "not validated" in spec_j["status"],
)
sys.exit(1 if fails else 0)
