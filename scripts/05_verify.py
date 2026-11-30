"""
Step 5 - Integrity and alignment checks. Exits with an error if any check fails.
"""

import json
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import xy

import config as C
import scoring

fails = []


def check(name, ok, detail=""):
    """Print a PASS/FAIL line for one check and record failures."""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rasters = [
    C.PROCESSED / "grid_template.tif",
    C.PROCESSED / "prism_cell_id.tif",
    *[C.PROCESSED / f"prism_{k}_30m.tif" for k in C.PRISM],
    *[C.OUT / f"score_{k}.tif" for k in C.WEIGHTS],
    C.OUT / "suitability_climate.tif",
]
check("all rasters exist", all(p.exists() for p in rasters))

with rasterio.open(rasters[0]) as g:
    ref = (g.crs, g.transform, g.shape)
    gmask = g.read(1)
same = []
for p in rasters[1:]:
    with rasterio.open(p) as s:
        same.append((s.crs, s.transform, s.shape) == ref)
check("identical CRS / transform / shape on every raster", all(same), f"{ref[0]}, {ref[2]}, {ref[1].a} m")
check("grid origin snapped to cell size", ref[1].c % C.CELL_SIZE_M == 0 and ref[1].f % C.CELL_SIZE_M == 0)

# Aligned PRISM at orchard points == native PRISM at the same points
pts, cells = scoring.orchard_cells()
for var in C.PRISM:
    with rasterio.open(C.PROCESSED / f"prism_{var}_30m.tif") as s:
        v = np.array([x[0] for x in s.sample(list(zip(pts.utm_x, pts.utm_y)))])
    inside = v != -9999.0  # points outside the study area correctly read NoData
    match = np.isclose(v[inside], pts[var][inside], atol=1e-4)
    check(
        f"aligned {var} equals native PRISM at orchard points inside study area",
        match.mean() >= 0.95,
        f"{match.sum()}/{inside.sum()} exact ({(~inside).sum()} points outside study area read NoData); "
        "any mismatch = 30 m cell on a reprojected 800 m block edge",
    )

# Nearest-neighbour honesty: no new values created by resampling
with rasterio.open(C.PROCESSED / "prism_ppt_mm_30m.tif") as a, rasterio.open(C.PROCESSED / "prism_cell_id.tif") as b:
    ppt, cid = a.read(1), b.read(1)
ok = cid >= 0
per = pd.DataFrame({"c": cid[ok], "v": ppt[ok]}).groupby("c").v.nunique()
check("each native PRISM cell maps to exactly one value (no interpolation)", (per == 1).all())
check(
    "study-area mask, NoData and cell-ID footprints agree",
    np.array_equal(gmask == 1, ppt != a.nodata) and np.array_equal(gmask == 1, ok),
)

# Scores in range and suitability == weighted sum
arrs = {}
for k in list(C.WEIGHTS) + ["suitability_climate"]:
    with rasterio.open(C.OUT / (f"score_{k}.tif" if k in C.WEIGHTS else f"{k}.tif")) as s:
        arrs[k] = s.read(1).astype("float64")
v = arrs["suitability_climate"][~np.isnan(arrs["suitability_climate"])]
check("scores within [0, 1]", all(np.nanmin(a) >= 0 and np.nanmax(a) <= 1 for a in arrs.values()))
recomb = sum(C.WEIGHTS[k] * arrs[k] for k in C.WEIGHTS)
check("suitability = weighted sum of scores", np.nanmax(np.abs(recomb - arrs["suitability_climate"])) < 1e-6)
check("weights sum to 1", abs(sum(C.WEIGHTS.values()) - 1) < 1e-9, str(C.WEIGHTS))

# Verified Nov 13 results untouched
prev = pd.read_csv(C.ROOT / "outputs" / "orchard_climate.csv")
check("original orchard_climate.csv still 66 rows, no NaN", len(prev) == 66 and not prev.isna().any().any())
check("66 orchards in 20 native PRISM cells", len(pts) == 66 and len(cells) == 20, f"{len(pts)} / {len(cells)}")

lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS).dissolve().geometry.iloc[0]
study = gpd.read_file(C.PROCESSED / "study_area.gpkg").geometry.iloc[0]
expect = lake.buffer(C.BUFFER_M).difference(lake)
check(
    "study area = buffer(lake, 609.6 m) - lake",
    study.symmetric_difference(expect).area < 1.0,
    f"{study.area / 1e6:.1f} km2",
)
check("study area does not overlap the lake", study.intersection(lake).area < 1.0)
# Sample 30 m cell centres inside the mask: none in the lake, all within buffer + half a cell diagonal
rr, cc = np.nonzero(gmask)
pick = np.random.default_rng(0).choice(rr.size, size=min(5000, rr.size), replace=False)
xs, ys = xy(ref[1], rr[pick], cc[pick])
cen = gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=C.ANALYSIS_CRS)
dist = cen.distance(lake)
check(
    "sampled study-area cells lie on land within 2,000 ft of shore",
    (dist > 0).all() and (dist <= C.BUFFER_M + C.CELL_SIZE_M * 0.71).all(),
    f"5000 cells: distance {dist.min():.0f}-{dist.max():.0f} m",
)
polys = gpd.read_file(C.ORCHARDS)
polys["geometry"] = polys.geometry.make_valid()
polys = polys.to_crs(C.ANALYSIS_CRS).geometry
check(
    "every orchard polygon intersects the study area",
    polys.intersects(study).all(),
    f"{int(polys.intersects(study).sum())}/66",
)
share = polys.intersection(study).area.sum() / polys.area.sum()
orch = gpd.GeoSeries(gpd.points_from_xy(pts.utm_x, pts.utm_y), crs=C.ANALYSIS_CRS)
out_ids = pts.orchard_id[~orch.within(study).to_numpy()].tolist()
print(
    f"[NOTE] {share:.1%} of total orchard area lies inside the 2,000-ft study area; "
    f"{int((~polys.within(study)).sum())} orchards extend beyond it; representative points "
    f"outside it: orchard_id {out_ids}"
)

summ = json.loads((C.OUT / "evaluation_summary.json").read_text())
check("evaluation summary present", "loco" in summ and "selectivity" in summ)

sys.exit(1 if fails else 0)
