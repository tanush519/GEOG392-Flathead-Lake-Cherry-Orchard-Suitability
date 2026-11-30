"""Step 24 - Verify the four-factor model (Task 13). Exits with an error if a check fails."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

import config as C

HERE = Path(__file__).parent
s_ = importlib.util.spec_from_file_location("ff", HERE / "22_four_factor_model.py")
F = importlib.util.module_from_spec(s_)
s_.loader.exec_module(F)
OUT, REV, SOIL = F.OUT, C.ROOT / "outputs" / "revised", C.ROOT / "outputs" / "soils"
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
f1, a = rd(OUT / "suitability_four_factor.tif")
mask, b = rd(OUT / "four_factor_mask.tif")
f2, c = rd(OUT / "sensitivity_exclude_slope_over_25pct.tif")
check("four-factor rasters on the 30 m analysis grid", a == ref and b == ref and c == ref)
rmask, _ = rd(REV / "revised_model_mask.tif")
check(
    "same scored / excluded / not-rated land as the three-factor model",
    np.array_equal(mask, rmask),
    f"scored {int((mask == 1).sum()):,}, poor drainage {int((mask == 2).sum()):,}, not rated "
    f"{int((mask == 4).sum()):,}",
)
ok = mask == 1
check(
    "scores exist only on scored land, within 0-1",
    np.array_equal(np.isfinite(f1), ok) and f1[ok].min() >= 0 and f1[ok].max() <= 1 + 1e-6,
    f"{f1[ok].min():.3f}-{f1[ok].max():.3f}",
)
clim, _ = rd(C.OUT / "suitability_climate.tif")
d, _ = rd(SOIL / "soil_score_drainage.tif")
p, _ = rd(SOIL / "soil_score_ph.tif")
sl, _ = rd(C.ROOT / "outputs" / "slope" / "slope_score.tif")
exp = 0.25 * (clim.astype(float) + d + p + sl)
check(
    "score = 0.25 x (climate + drainage + pH + slope), recomputed from saved rasters",
    np.allclose(f1[ok], exp[ok], atol=1e-5),
    f"max diff {np.abs(f1 - exp)[ok].max():.1e}",
)
r1, _ = rd(REV / "suitability_revised_equal_thirds.tif")
check("four-factor = 3/4 x three-factor + 1/4 x slope", np.allclose(f1[ok], (0.75 * r1 + 0.25 * sl)[ok], atol=1e-5))
sdeg, _ = rd(C.PROCESSED / "slope_deg_30m.tif")
steep = np.tan(np.radians(sdeg)) * 100 >= 25
check(
    "sensitivity raster = four-factor with land >=25% slope removed",
    np.array_equal(np.isfinite(f2), ok & ~steep) and np.allclose(f2[ok & ~steep], f1[ok & ~steep]),
    f"{100 * (ok & steep).sum() / ok.sum():.1f}% of scored land removed",
)
check("all four weights equal and sum to 1", F.W * 4 == 1)
res = pd.read_csv(OUT / "four_factor_discrimination_auc.csv")
old = pd.read_csv(REV / "revised_discrimination_auc.csv")
m = res.merge(old, on=["model", "background"], suffixes=("", "_old"))
check(
    "climate-only and three-factor AUCs reproduce the 19 Nov results exactly",
    len(m) == 4 and np.allclose(m.heldout_auc, m.heldout_auc_old) and np.allclose(m.auc_ci_low, m.auc_ci_low_old),
    "same land, envelopes, backgrounds, bootstrap",
)
check("AUC table complete: 5 models x 2 backgrounds", len(res) == 10 and res.heldout_auc.between(0, 1).all())
three = res[res.model == F.THREE].set_index("background").heldout_auc
four = res[res.model == F.FOUR].set_index("background")
check(
    "paired difference vs three-factor equals difference of AUCs",
    np.allclose(four.diff_vs_three_factor, (four.heldout_auc - three).round(3), atol=0.0015),
)
inf = pd.read_csv(OUT / "factor_influence.csv")
check(
    "factor influence shares sum to 100%",
    np.isclose(inf.influence_weight_x_sd_pct.sum(), 100, atol=0.01)
    and np.isclose(inf.influence_variance_share_pct.sum(), 100, atol=0.01),
)
dist = pd.read_csv(OUT / "score_distribution_comparison.csv")
check("score distribution columns each sum to 100%", np.allclose(dist.iloc[:, 1:].sum(), 100, atol=0.3))
env = json.loads((C.OUT / "envelope_params.json").read_text())
slope_spec = json.loads((C.ROOT / "outputs" / "slope" / "slope_scoring_spec.json").read_text())
check(
    "climate criteria and slope scoring unchanged",
    env["weights"] == {"tmin_c": 0.5, "ppt_mm": 0.5}
    and env["tol_sd"] == 1.0
    and slope_spec["breakpoints_percent_to_score"] == [list(x) for x in F.SL.SCORING],
)
spec = json.loads((OUT / "four_factor_spec.json").read_text())
check(
    "model labelled as equal-weight modeling assumption and not validated",
    "modeling assumption" in spec["status"] and "not independently validated" in spec["status"],
)
check(
    "both maps written",
    all(
        (OUT / f).stat().st_size > 100_000
        for f in ("four_factor_comparison_map.png", "four_factor_suitability_map.png")
    ),
)
sys.exit(1 if fails else 0)
