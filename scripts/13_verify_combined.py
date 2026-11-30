"""Step 13 - Verify the earlier combined model. Exits with an error if a check fails."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

import config as C

spec = importlib.util.spec_from_file_location("m", Path(__file__).with_name("11_combined_model.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
OUT, SO = M.OUT, M.SOIL_OUT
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
score, a = rd(OUT / "suitability_combined.tif")
mask, b = rd(OUT / "combined_model_mask.tif")
check("combined rasters on the analysis grid", a == ref and b == ref)
check(
    "every study cell has exactly one model class",
    np.array_equal(mask > 0, tmpl == 1) and set(np.unique(mask[mask > 0])) <= {1, 2, 3, 4},
)
check(
    "scores exist only on scored land",
    np.array_equal(np.isfinite(score), mask == 1),
    f"{int((mask == 1).sum()):,} cells",
)
check(
    "scores within 0-1",
    score[mask == 1].min() >= 0 and score[mask == 1].max() <= 1,
    f"{score[mask == 1].min():.3f}-{score[mask == 1].max():.3f}",
)
code, _ = rd(C.PROCESSED / "soil_drainage_code_30m.tif")
poor_codes = [M.SOIL.DRAIN_CODE[k] for k in M.POOR]
check(
    "exclusions are exactly poorly and very poorly drained land", np.array_equal(mask == 2, np.isin(code, poor_codes))
)
d, _ = rd(SO / "soil_score_drainage.tif")
p, _ = rd(SO / "soil_score_ph.tif")
expected = 0.5 * d.astype(float) + 0.5 * p.astype(float)
check(
    "score = 0.5 drainage + 0.5 pH, recomputed from saved rasters",
    np.allclose(score[mask == 1], expected[mask == 1], atol=1e-6),
)
clim, _ = rd(C.OUT / "suitability_climate.tif")
check(
    "all scored land passes the climate gate",
    clim[mask == 1].min() >= M.CLIMATE_GATE - 1e-6,
    f"minimum {clim[mask == 1].min():.3f}",
)
acct = pd.read_csv(OUT / "land_accounting.csv")
check(
    "land accounting sums to the study area", acct.cells.sum() == int((tmpl == 1).sum()), f"{acct.cells.sum():,} cells"
)

# AUC calculation: known answer, then brute force on real model scores
t = pd.DataFrame({"oid": [1, 1, 0, 0, 0], "n": [1, 1, 1, 1, 2]})
check(
    "AUC known-answer test",
    np.isclose(M.orchard_auc(t, np.array([0.9, 0.5, 0.9, 0.5, 0.1]), t.oid.to_numpy() == 0).iloc[0], 0.75),
)
px, *_ = M.load_pixels()
pts, cells = M.scoring.orchard_cells()
full = M.scoring.envelope(cells)
px = px[~((px.drain_score.isna() | px.ph.isna()) & ~px.poor)]
r = (
    px.groupby(["oid", "cid", "mukey", "ppt_mm", "tmin_c", "local"], dropna=False)
    .agg(n=("r", "size"), ph=("ph", "first"), drain_score=("drain_score", "first"), poor=("poor", "first"))
    .reset_index()
)
s = np.round(M.model_score(r, M.PRIMARY, full), 6)
bg = (r.oid == 0).to_numpy()
vals = []
for oid, g in r[r.oid > 0].groupby("oid"):
    ss = s[g.index]
    tot = 0
    for v, n in zip(ss, g.n):
        tot += n * (r.n[bg][s[bg] < v].sum() + 0.5 * r.n[bg][s[bg] == v].sum()) / r.n[bg].sum()
    vals.append(tot / g.n.sum())
res = pd.read_csv(OUT / "discrimination_auc.csv")
row = res[(res.model == M.PRIMARY) & (res.background == "all other zone land")].iloc[0]
check(
    "published apparent AUC matches a brute-force calculation",
    abs(np.mean(vals) - row.apparent_auc) < 0.0006,
    f"{np.mean(vals):.3f}",
)
check("every model has results for both backgrounds", len(res) == 2 * len(M.MODELS) and res.heldout_auc.notna().all())
spec_j = json.loads((OUT / "model_spec.json").read_text())
check(
    "earlier model labelled superseded and not validated",
    "superseded" in spec_j["status"] and "not validated" in spec_j["status"],
)
env = json.loads((C.OUT / "envelope_params.json").read_text())
check("climate criteria unchanged", env["weights"] == {"tmin_c": 0.5, "ppt_mm": 0.5} and env["tol_sd"] == 1.0)
sys.exit(1 if fails else 0)
