"""
Step 19 - Slope at orchards vs. other study-area land, and slope scoring.

The scoring rules (SCORING, VARIANTS) were written from published guidance BEFORE any orchard
slope values were computed, so the orchard comparison is not used to set them.

Published guidance (verified wording):
  * University of Vermont Extension, "Site Selection and Preparation in Vermont Apple Orchards"
    (commercial apple): "A 4% to 8% slope is ideal, while a slope steeper than 10% may make it
    difficult to operate machinery."
  * Penn State Extension apple and beginning-grower guides reportedly give the same 4-8% and
    10% figures (pages block automated reading; not directly verified).
  * Virginia Cooperative Extension 422-018 (cherries): plant on sites higher than surrounding
    land so cold air drains away; no numeric slope.
Assumptions (not from sources): the score on flat land (0.75), the decline from 8% to 10%,
and where the score reaches 0 (25%). Sensitivity variants test the assumptions.

Slope classes are evaluated in percent (the units of the guidance); slope rasters are degrees.
Outputs: outputs/slope/
"""

import importlib.util
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

import config as C
import scoring

spec = importlib.util.spec_from_file_location("m", Path(__file__).with_name("11_combined_model.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

OUT = C.ROOT / "outputs" / "slope"
# (percent slope, score) breakpoints, linear between, flat beyond the last point
SCORING = [(0, 0.75), (4, 1), (8, 1), (10, 0.75), (25, 0)]
VARIANTS = {
    "Primary: ideal 4-8%, zero at 25%": (SCORING, "slope_deg_30m.tif"),
    "Stricter: zero at 20%": ([(0, 0.75), (4, 1), (8, 1), (10, 0.75), (20, 0)], "slope_deg_30m.tif"),
    "Looser: zero at 35%": ([(0, 0.75), (4, 1), (8, 1), (10, 0.75), (35, 0)], "slope_deg_30m.tif"),
    "No flat-land penalty": ([(0, 1), (8, 1), (10, 0.75), (25, 0)], "slope_deg_30m.tif"),
    "Primary rule, slope from 30 m DEM": (SCORING, "slope_deg_30m_from30mdem.tif"),
}
PRIMARY = next(iter(VARIANTS))
CLASS_EDGES = [0, 4, 8, 10, 15, 25, 1e9]
CLASS_NAMES = ["0-4%", "4-8%", "8-10%", "10-15%", "15-25%", ">25%"]


def pct(deg):
    """Convert slope in degrees to percent slope (rise / run x 100)."""
    return np.tan(np.radians(deg)) * 100


def slope_score(deg, pts=SCORING):
    """Score slope in degrees 0-1 by linear interpolation between (percent, score) breakpoints."""
    x, y = zip(*pts)
    s = np.interp(pct(np.asarray(deg, float)), x, y)
    return np.where(np.isnan(deg), np.nan, s)


def read(name):
    """Read band 1 and the profile of a raster in data/processed/."""
    with rasterio.open(C.PROCESSED / name) as s:
        return s.read(1), s.profile


def class_shares(p, w=None):
    """Percent of land (optionally weighted) in each percent-slope class."""
    c = pd.cut(p, CLASS_EDGES, right=False, labels=CLASS_NAMES)
    return (
        pd.Series(w if w is not None else np.ones(len(p))).groupby(c, observed=False).sum()
        / (np.sum(w) if w is not None else len(p))
        * 100
    ).round(1)


def main():
    """Write the slope score, orchard slope statistics, comparison tables and AUC results."""
    OUT.mkdir(parents=True, exist_ok=True)
    slope, prof = read("slope_deg_30m.tif")
    tmpl, _ = read("grid_template.tif")
    z = tmpl == 1

    # ---- score raster (primary)
    sc = np.where(z, slope_score(slope), np.nan).astype("float32")
    with rasterio.open(OUT / "slope_score.tif", "w", **{**prof, "dtype": "float32", "nodata": np.nan}) as o:
        o.write(sc, 1)
        o.update_tags(
            status="slope score (final criteria); not independently validated", breakpoints_pct=json.dumps(SCORING)
        )
    (OUT / "slope_scoring_spec.json").write_text(
        json.dumps(
            {
                "status": "final slope criteria, written before orchard slopes were examined; "
                "not independently validated",
                "input": "data/processed/slope_deg_30m.tif (mean of 10 m Horn slope, degrees), converted to percent = "
                "tan(deg) x 100",
                "breakpoints_percent_to_score": SCORING,
                "breakpoints_degrees": [(round(float(np.degrees(np.arctan(p / 100))), 2), s) for p, s in SCORING],
                "published": {
                    "ideal 4-8%": "UVM Extension apple guide (verified); Penn State Extension (reported, not verified)",
                    "machinery difficult above 10%": "UVM Extension apple guide (verified); Penn State (reported)",
                    "avoid low ground, allow cold-air drainage": "Virginia Cooperative Extension 422-018 (verified, "
                    "no number)",
                },
                "assumptions": {
                    "flat land 0%": "0.75 (workable; weaker cold-air drainage; lake moderates frost)",
                    "8-10%": "declines 1.0 to 0.75",
                    "10-25%": "declines 0.75 to 0; 25% (14.0 deg) as zero is an assumption",
                },
                "variants": {k: v[0] for k, v in VARIANTS.items()},
            },
            indent=2,
        )
    )

    # ---- orchards: whole polygons at 10 m, and zone part at 30 m
    o = gpd.read_file(C.ORCHARDS)
    o["geometry"] = o.geometry.make_valid()
    o = o.to_crs(C.ANALYSIS_CRS)
    o["orchard_id"] = range(1, len(o) + 1)
    with rasterio.open(C.PROCESSED / "slope_deg_10m.tif") as s:
        s10 = s.read(1)
        t10 = s.transform
    oid10 = rasterize(zip(o.geometry, o.orchard_id), out_shape=s10.shape, transform=t10, fill=0, dtype="int32")
    rows = []
    for i, geom in zip(o.orchard_id, o.geometry):
        v = s10[oid10 == i]
        touched = v.size == 0  # sliver polygons with no 10 m cell centre: use cells they touch
        if touched:
            v = s10[
                rasterize([(geom, 1)], out_shape=s10.shape, transform=t10, fill=0, all_touched=True, dtype="uint8") == 1
            ]
        p = pct(v)
        rows.append(
            {
                "orchard_id": i,
                "cells_10m": v.size,
                "all_touched_fallback": touched,
                "missing": int(np.isnan(v).sum()),
                "mean_deg": np.nanmean(v),
                "median_deg": np.nanmedian(v),
                "p90_deg": np.nanpercentile(v, 90),
                "mean_pct": np.nanmean(p),
                "pct_area_4_to_8": 100 * np.mean((p >= 4) & (p < 8)),
                "pct_area_over_10": 100 * np.mean(p >= 10),
                "pct_area_over_25": 100 * np.mean(p >= 25),
                "mean_score_10m": np.nanmean(slope_score(v)),
            }
        )
    ost = pd.DataFrame(rows).round(2)
    ost.to_csv(OUT / "orchard_slope_stats.csv", index=False)

    # ---- comparison on the 30 m study grid (same land and backgrounds as the climate/soil evaluation)
    px, *_ = M.load_pixels()
    px["slope"] = slope[px.r, px.c]
    pts, _ = scoring.orchard_cells()
    groups = pts.set_index("orchard_id").prism_cell
    bgs = {
        "all other zone land": px.oid.to_numpy() == 0,
        "local land within 2 km of an orchard": (px.oid.to_numpy() == 0) & px.local.to_numpy(),
    }
    orc = px[px.oid > 0]
    w = 1 / orc.groupby("oid").oid.transform("size")  # each orchard counts once
    cmp = {
        "orchard land (each orchard equal)": class_shares(pct(orc.slope.to_numpy()), w.to_numpy()),
        "orchard land (by area)": class_shares(pct(orc.slope.to_numpy())),
    }
    for b, m in bgs.items():
        cmp[b] = class_shares(pct(px.slope[m].to_numpy()))
    cmp = pd.DataFrame(cmp)
    cmp.index.name = "slope_class"
    cmp.to_csv(OUT / "slope_class_comparison.csv")
    summ = pd.DataFrame(
        {
            k: pd.Series(pct(v)).describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
            for k, v in {
                "orchard land": orc.slope.to_numpy(),
                **{b: px.slope[m].to_numpy() for b, m in bgs.items()},
            }.items()
        }
    ).round(2)
    summ.to_csv(OUT / "slope_percent_summary.csv")

    # ---- discrimination: AUC with bootstrap over orchard PRISM-cell groups (same method as before)
    present = sorted(px.oid[px.oid > 0].unique())
    rr = px[["oid"]].assign(n=1).reset_index(drop=True)
    gv = groups.reindex(present).to_numpy()
    uniq = np.unique(gv)
    idx = {g: np.nonzero(gv == g)[0] for g in uniq}
    rng = np.random.default_rng(392)
    draws = [np.concatenate([idx[g] for g in rng.choice(uniq, uniq.size)]) for _ in range(M.BOOT)]
    models = {name: slope_score(read(f)[0][px.r, px.c], pts_) for name, (pts_, f) in VARIANTS.items()}
    models["Reference: flatter is better (raw slope, no scoring)"] = -px.slope.to_numpy()
    res = []
    for name, s in models.items():
        for b, m in bgs.items():
            a = M.orchard_auc(rr, s, m).reindex(present).to_numpy()
            ba = [a[i].mean() for i in draws]
            res.append(
                {
                    "model": name,
                    "background": b,
                    "auc": a.mean(),
                    "ci_low": np.percentile(ba, 2.5),
                    "ci_high": np.percentile(ba, 97.5),
                }
            )
    res = pd.DataFrame(res).round(3)
    res.to_csv(OUT / "slope_discrimination_auc.csv", index=False)

    # ---- land in score bins and in steep classes
    zs = sc[z]
    bins = (
        pd.Series(
            pd.cut(
                zs, [-0.001, 0.25, 0.5, 0.75, 0.999, 1.001], labels=["0-0.25", "0.25-0.5", "0.5-0.75", "0.75-<1", "1.0"]
            )
        )
        .value_counts(normalize=True, sort=False)
        .mul(100)
        .round(1)
    )
    bins.rename("pct_of_study_area").to_csv(OUT / "slope_score_distribution.csv")
    summary = {
        "study_cells": int(z.sum()),
        "slope_missing_in_study": int(np.isnan(slope[z]).sum()),
        "orchards_with_zone_cells": len(present),
        "orchards_total": len(o),
        "orchard_10m_cells_missing_slope": int(ost.missing.sum()),
        "study_mean_deg": float(np.nanmean(slope[z])),
        "study_median_deg": float(np.nanmedian(slope[z])),
        "orchard_median_of_means_deg": float(ost.mean_deg.median()),
        "pct_study_over_25pct_slope": float(100 * np.mean(pct(slope[z]) >= 25)),
        "pct_study_over_10pct_slope": float(100 * np.mean(pct(slope[z]) >= 10)),
        "bootstrap_draws": M.BOOT,
    }
    (OUT / "slope_summary.json").write_text(json.dumps(summary, indent=2))

    pd.set_option("display.width", 200)
    print(cmp.to_string())
    print(summ.to_string())
    print(res.to_string(index=False))
    print(bins.to_string())
    print(json.dumps(summary, indent=1))
    print(ost.describe().round(2).to_string())
    print(ost.sort_values("mean_deg", ascending=False).head(8).to_string(index=False))


if __name__ == "__main__":
    main()
