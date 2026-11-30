"""
Step 3 - Climate suitability layers and the climate score.

Raw measurements (data/processed/prism_*_30m.tif, real units mm / degC) are
kept separate from suitability SCORES (unitless 0-1, outputs/suitability/).

Annual mean minimum temperature is used as a proxy for the lake-moderated
thermal regime. It is NOT a spring-frost-risk measure.

Outputs (outputs/suitability/):
  orchard_points_climate.csv  - each orchard, its native PRISM cell and values
  orchard_cells_climate.csv   - one row per native PRISM cell holding orchards
  envelope_params.json        - thresholds actually used (for the report)
  score_tmin_c.tif, score_ppt_mm.tif, suitability_climate.tif
"""

import json

import numpy as np
import pandas as pd
import rasterio

import config as C
import scoring

C.ensure_dirs()
pts, cells = scoring.orchard_cells()

# Consistency check against the verified Nov 13 extraction (outputs/orchard_climate.csv)
prev = pd.read_csv(C.ROOT / "outputs" / "orchard_climate.csv")
m = pts.merge(prev, on="orchard_id", suffixes=("", "_prev"))
assert len(m) == 66
assert np.allclose(m.ppt_mm, m.ppt_mm_prev, atol=0.051) and np.allclose(
    m.tmin_c, m.tmin_c_prev, atol=0.0051
), "orchard values no longer match the verified extraction"
print(f"Orchard values match verified orchard_climate.csv ({len(m)} orchards, {len(cells)} PRISM cells)")

pts.to_csv(C.OUT / "orchard_points_climate.csv", index=False)
cells.to_csv(C.OUT / "orchard_cells_climate.csv", index=False)

params = scoring.envelope(cells)
meta = {"method": "orchard climate envelope", "tol_sd": C.TOL_SD, "weights": C.WEIGHTS, "variables": params}
(C.OUT / "envelope_params.json").write_text(json.dumps(meta, indent=2))
for k, p in params.items():
    print(f"{k}: core {p['lo']:.2f}-{p['hi']:.2f}, tolerance {p['tol']:.2f}, sides={p['sides']}")

scores = {}
for var in C.WEIGHTS:
    with rasterio.open(C.PROCESSED / f"prism_{var}_30m.tif") as src:
        raw = src.read(1, masked=True).filled(np.nan).astype("float64")
        prof = src.profile
    scores[var] = scoring.score(raw, params[var])

suit = scoring.combine(scores)
prof.update(dtype="float32", nodata=np.nan)
for name, arr in {**{f"score_{k}": v for k, v in scores.items()}, "suitability_climate": suit}.items():
    with rasterio.open(C.OUT / f"{name}.tif", "w", **prof) as o:
        o.write(arr.astype("float32"), 1)
        o.update_tags(
            units="unitless 0-1 score", status="climate component of the final model; not independently validated"
        )
    v = arr[~np.isnan(arr)]
    print(f"{name}: mean {v.mean():.3f}, share >= {C.SUITABLE_CUTOFF}: {(v >= C.SUITABLE_CUTOFF).mean():.1%}")
