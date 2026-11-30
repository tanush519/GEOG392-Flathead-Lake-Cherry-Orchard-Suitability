"""
Step 10 - Verify the soil layers and stress-test the orchard comparison.
Exits with an error if an integrity check fails. Sensitivity results are written
to outputs/soils/soil_sensitivity.csv (they are findings, not pass/fail checks).
"""

import importlib.util
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

import config as C

spec = importlib.util.spec_from_file_location("soil", Path(__file__).with_name("08_soil_layers.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
SO, OUT = C.DATA / "soils", C.ROOT / "outputs" / "soils"
fails = []


def check(name, ok, detail=""):
    """Print a PASS/FAIL line for one check and record failures."""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


with rasterio.open(C.PROCESSED / "grid_template.tif") as g:
    ref = (g.crs, g.transform, g.shape)
    mask = g.read(1)
    tr = g.transform
read = {}
for key, p in {
    "mukey": C.PROCESSED / "soil_mukey_30m.tif",
    "ph": C.PROCESSED / "soil_ph_0_50cm_30m.tif",
    "code": C.PROCESSED / "soil_drainage_code_30m.tif",
    "sph": OUT / "soil_score_ph.tif",
    "sdr": OUT / "soil_score_drainage.tif",
    "cls": OUT / "soil_screen_class.tif",
}.items():
    with rasterio.open(p) as s:
        assert (s.crs, s.transform, s.shape) == ref, p
        read[key] = s.read(1)
check("all soil rasters on the analysis grid", True)
mk = read["mukey"]
check(
    "every study cell has a map unit, none outside", np.array_equal(mk > 0, mask == 1), f"{int((mk > 0).sum()):,} cells"
)

t = pd.read_csv(OUT / "soil_mapunit_attributes.csv").set_index("mukey")
keys = set(np.loadtxt(SO / "mukeys_in_study_area.txt", dtype=np.int64).tolist())
check(
    "156 map units join to raster and attributes with no duplicates",
    len(keys) == 156 and set(t.index) == keys and t.index.is_unique and set(np.unique(mk[mk > 0])) == keys,
)
leg = pd.read_csv(SO / "soil_legend.csv")
check(
    "all map units come from county/forest SSURGO surveys (no STATSGO)",
    leg.areasymbol.str.startswith("MT").all(),
    ", ".join(leg.areasymbol),
)

# Independent pH recomputation, written differently from step 8
co = pd.read_csv(SO / "soil_component.csv", dtype={"cokey": str})
hz = pd.read_csv(SO / "soil_chorizon.csv", dtype={"cokey": str})
vals = {}
for mu, cs in co.groupby("mukey"):
    num = den = 0.0
    for c in cs.itertuples():
        top = 0.0
        bot = 0.0
        for h in hz[hz.cokey == c.cokey].itertuples():
            if pd.notna(h.ph1to1h2o_r) and pd.notna(h.hzdept_r) and pd.notna(h.hzdepb_r):
                th = max(0, min(h.hzdepb_r, 50) - max(h.hzdept_r, 0))
                top += th * h.ph1to1h2o_r
                bot += th
        if bot > 0 and pd.notna(c.comppct_r):
            num += c.comppct_r * top / bot
            den += c.comppct_r
    vals[mu] = num / den if den > 0 else np.nan
v = pd.Series(vals).reindex(t.index)
check(
    "pH matches an independent recalculation",
    np.allclose(v, t.ph_0_50cm, atol=1e-9, equal_nan=True),
    f"{int(v.notna().sum())} units",
)
check("pH in plausible range", v.min() >= 3.5 and v.max() <= 10, f"{v.min():.2f}-{v.max():.2f}")

rng = np.random.default_rng(0)
rr, cc = np.nonzero(mk)
pick = rng.choice(rr.size, 5000, replace=False)
m = mk[rr[pick], cc[pick]]
check(
    "raster pH and class equal the table at 5,000 random cells",
    np.allclose(read["ph"][rr[pick], cc[pick]], t.ph_0_50cm.reindex(m).to_numpy(), atol=1e-4, equal_nan=True)
    and np.array_equal(read["cls"][rr[pick], cc[pick]], t.screen_class.reindex(m).to_numpy()),
)
check("soil scores within 0-1", all(np.nanmin(read[k]) >= 0 and np.nanmax(read[k]) <= 1 for k in ("sph", "sdr")))
check("pH score reference values", np.allclose(S.ph_score([5, 5.5, 6, 6.5, 7, 7.5, 8]), [0, 0.5, 1, 1, 1, 0.5, 0]))
cmp_df = pd.read_csv(OUT / "soil_orchard_comparison.csv")
check(
    "class shares sum to 100%",
    abs(cmp_df.orchard_area_pct.sum() - 100) < 0.3 and abs(cmp_df.other_shoreline_pct.sum() - 100) < 0.3,
)
env = json.loads((C.OUT / "envelope_params.json").read_text())
check(
    "climate weights and tolerance unchanged", env["weights"] == {"tmin_c": 0.5, "ppt_mm": 0.5} and env["tol_sd"] == 1.0
)

# ---- sensitivity of the headline comparison
o = gpd.read_file(C.ORCHARDS)
o["geometry"] = o.geometry.make_valid()
o = o.to_crs(C.ANALYSIS_CRS)
oid = rasterize(zip(o.geometry, range(1, 67)), out_shape=mk.shape, transform=tr, fill=0, dtype="int32")
inside, other = (oid > 0) & (mk > 0), (oid == 0) & (mk > 0)
cols = np.arange(mk.shape[1])
xs = tr.c + (cols + 0.5) * tr.a
rows_ = np.arange(mk.shape[0])
ys = tr.f + (rows_ + 0.5) * tr.e
X, Y = np.meshgrid(xs, ys)
east = (X >= 719600) & (X <= 723900) & (Y >= 5300600) & (Y <= 5312400)
well = np.isin(read["code"], [S.DRAIN_CODE["Well drained"]])
ph = read["ph"]
res = []


def share(mask_):
    """Percentage of True cells in a boolean mask, rounded to 0.1."""
    return round(float(mask_.mean() * 100), 1)


for lo, hi in [(6.0, 7.0), (6.0, 7.2), (6.0, 7.5), (5.5, 7.5), (6.0, 6.8)]:
    best = well & (ph >= lo) & (ph <= hi)
    res.append(
        {
            "test": f"well drained, pH {lo}-{hi}",
            "orchard_land_pct": share(best[inside]),
            "other_zone_pct": share(best[other]),
            "other_east_shore_window_pct": share(best[other & east]),
        }
    )
res.append(
    {
        "test": "well drained only (any pH)",
        "orchard_land_pct": share(well[inside]),
        "other_zone_pct": share(well[other]),
        "other_east_shore_window_pct": share(well[other & east]),
    }
)
d = pd.DataFrame({"o": oid[inside], "m": mk[inside]}).groupby("o").m.agg(lambda x: x.value_counts().index[0])
top = d.value_counts()
sens = pd.DataFrame(res)
sens.to_csv(OUT / "soil_sensitivity.csv", index=False)
print(sens.to_string(index=False))
print(
    "orchards by dominant map unit (top 4):",
    [(int(k), int(n), t.muname[k][:38], t.drclassdcd[k], round(t.ph_0_50cm[k], 2)) for k, n in top.head(4).items()],
)
sys.exit(1 if fails else 0)
