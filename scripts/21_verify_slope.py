"""Step 21 - Verify the DEM, slope, alignment, coverage and slope outputs. Exits with an error if a check fails."""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

import config as C

HERE = Path(__file__).parent


def load(f):
    """Import a numbered step script (e.g. 18_slope.py) as a module."""
    spec = importlib.util.spec_from_file_location(f[:2], HERE / f)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


S18, S19 = load("18_slope.py"), load("19_slope_analysis.py")
OUT = S19.OUT
fails = []


def check(name, ok, detail=""):
    """Print a PASS/FAIL line for one check and record failures."""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def rd(p):
    """Read band 1 of a raster and return it with the (closed) dataset for its metadata."""
    with rasterio.open(p) as s:
        return s.read(1), s


# ---- elevation data
dem, ds = rd(S18.DEM)
v = dem[dem != ds.nodata]
check(
    "DEM is NAD83 geographic, ~1/3 arc-second",
    ds.crs.to_epsg() == 4269 and abs(ds.res[0] - 1 / 10800) < 1e-9,
    f"res {ds.res[0]:.3e} deg",
)
with rasterio.open(S18.DEM) as _s:
    tags = _s.tags()
check("DEM tagged metres NAVD88", tags.get("vertical_units") == "metres" and tags.get("vertical_datum") == "NAVD88")
lake = gpd.read_file(C.SHORELINE).to_crs(4269)
lm = rasterize(lake.geometry, out_shape=dem.shape, transform=ds.transform, fill=0) == 1
lake_elev = float(np.median(dem[lm & (dem != ds.nodata)]))
check(
    "elevations are metres: lake surface within 2 m of full pool 881.8 m (2,893 ft)",
    abs(lake_elev - 881.8) < 2,
    f"median {lake_elev:.2f} m",
)
check(
    "elevation range plausible for the area (800-2,200 m)",
    800 < v.min() and v.max() < 2200,
    f"{v.min():.0f}-{v.max():.0f} m",
)
study4269 = gpd.read_file(C.PROCESSED / "study_area.gpkg").to_crs(4269)
orch4269 = gpd.read_file(C.ORCHARDS).to_crs(4269)
cover = (
    rasterize(
        list(study4269.geometry) + list(orch4269.geometry.make_valid()),
        out_shape=dem.shape,
        transform=ds.transform,
        fill=0,
        all_touched=True,
    )
    == 1
)
check("no missing DEM cells under the study area or orchards", int((cover & (dem == ds.nodata)).sum()) == 0)

# ---- slope maths
x = np.arange(50) * 10.0
plane = np.tile(x * 0.10, (50, 1))  # 10% grade, 10 m cells
s = S18.horn_slope_deg(plane, 10)[1:-1, 1:-1]
check(
    "known answer: 10% plane gives 5.711 deg", np.allclose(s, np.degrees(np.arctan(0.10)), atol=1e-9), f"{s.mean():.4f}"
)
d10, s10ds = rd(C.PROCESSED / "dem_10m_utm.tif")
sl10, _ = rd(C.PROCESSED / "slope_deg_10m.tif")
tmp = Path(tempfile.mkdtemp())
try:
    gd = shutil.which("gdaldem") or str(Path(sys.executable).with_name("gdaldem"))
    subprocess.run(
        [gd, "slope", "-q", "-alg", "Horn", str(C.PROCESSED / "dem_10m_utm.tif"), str(tmp / "g.tif")], check=True
    )
    g, _ = rd(tmp / "g.tif")
finally:
    pass
both = np.isfinite(sl10) & np.isfinite(g) & (g > -9000)
diff = np.abs(sl10[both] - g[both])
check(
    "slope matches GDAL gdaldem (Horn) independently",
    np.percentile(diff, 99.9) < 0.01,
    f"99.9th pct diff {np.percentile(diff, 99.9):.2e} deg, {both.sum():,} cells",
)
shutil.rmtree(tmp, ignore_errors=True)
check("10 m DEM and slope in UTM 11N metres", s10ds.crs.to_epsg() == 32611 and s10ds.res == (10.0, 10.0))

# ---- alignment and coverage
tmpl, ts = rd(C.PROCESSED / "grid_template.tif")
z = tmpl == 1
for f in ("slope_deg_30m.tif", "elev_m_30m.tif", "slope_deg_30m_from30mdem.tif"):
    a, s_ = rd(C.PROCESSED / f)
    check(f"{f} on the 30 m analysis grid", s_.crs == ts.crs and s_.transform == ts.transform and s_.shape == ts.shape)
sc, ss = rd(OUT / "slope_score.tif")
check(
    "slope score on the 30 m analysis grid", ss.crs == ts.crs and ss.transform == ts.transform and ss.shape == ts.shape
)
off_x, off_y = (s10ds.transform.c - ts.transform.c) / 30, (s10ds.transform.f - ts.transform.f) / 30
check(
    "10 m grid nests exactly in the 30 m grid (3 x 3 cells)",
    off_x == round(off_x) and off_y == round(off_y),
    f"offset {off_x:.0f}, {off_y:.0f} cells",
)
sl30, _ = rd(C.PROCESSED / "slope_deg_30m.tif")
rng = np.random.default_rng(1)
rr, cc = np.nonzero(z)
pick = rng.choice(rr.size, 500, replace=False)
mc = int(-off_x)
ok = all(
    np.isclose(sl30[r, c], sl10[(mc + r) * 3 : (mc + r) * 3 + 3, (mc + c) * 3 : (mc + c) * 3 + 3].mean(), atol=1e-4)
    for r, c in zip(rr[pick], cc[pick])
)
check("30 m slope = mean of its nine 10 m slopes (500 random cells)", ok)
check(
    "slope complete and within 0-90 deg in the study area",
    np.isfinite(sl30[z]).all() and sl30[z].min() >= 0 and sl30[z].max() < 90,
    f"{sl30[z].min():.2f}-{sl30[z].max():.2f}",
)
check("slope score only inside the study area", np.array_equal(np.isfinite(sc), z))

# ---- scoring
check(
    "score breakpoints: 0%->0.75, 4%->1, 8%->1, 10%->0.75, 25%->0, 40%->0",
    np.allclose(
        S19.slope_score(np.degrees(np.arctan(np.array([0, 4, 8, 10, 25, 40]) / 100))), [0.75, 1, 1, 0.75, 0, 0]
    ),
)
check("score raster = scoring rule applied to saved slope", np.allclose(sc[z], S19.slope_score(sl30[z]), atol=1e-6))

# ---- tables
ost = pd.read_csv(OUT / "orchard_slope_stats.csv")
check(
    "slope statistics for all 66 orchards, none missing",
    len(ost) == 66 and ost.missing.sum() == 0 and ost.mean_deg.notna().all(),
    f"{int(ost.all_touched_fallback.sum())} sliver orchards used touched cells",
)
auc = pd.read_csv(OUT / "slope_discrimination_auc.csv")
check("AUC table complete (6 models x 2 backgrounds)", len(auc) == 12 and auc.auc.between(0, 1).all())
cmp = pd.read_csv(OUT / "slope_class_comparison.csv", index_col=0)
check("slope class shares sum to 100%", np.allclose(cmp.sum(), 100, atol=0.3))
spec = json.loads((OUT / "slope_scoring_spec.json").read_text())
check("slope scoring labelled not independently validated", "not independently validated" in spec["status"])
check("map written", (OUT / "slope_suitability_map.png").stat().st_size > 100_000)
sys.exit(1 if fails else 0)
