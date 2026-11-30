"""
Step 11 - Earlier combined climate + soil model (18 Nov) and evaluation.

Superseded by the four-factor model (step 22); kept for comparison.

Model (see MODEL_SPEC, written to outputs/combined/model_spec.json)
  1. Not rated  : map units lacking drainage or pH, unless already poorly drained.
  2. Exclusion  : poorly / very poorly drained land.
  3. Climate gate: climate score >= 0.5.
  4. Score      : 0.5 x drainage score + 0.5 x pH score, for land passing 2 and 3.

Evaluation (does soil improve discrimination over climate alone?)
  * AUC = chance that a random location in an orchard outscores a random background
    location (0.5 = no discrimination; ties count half). Each orchard counts once.
  * Two backgrounds: all other zone land, and LOCAL land within 2 km of an orchard.
  * Climate criteria are built FROM orchards, so held-out AUC rebuilds them without
    the orchard's PRISM cell. "Apparent" AUC is reported only for transparency.
  * Uncertainty: bootstrap of the orchard PRISM-cell groups, because neighbouring
    orchards are not independent.
  This measures agreement with where orchards are. It does not validate suitability.

Outputs: outputs/combined/  (nothing outside this folder is written)
"""

import importlib.util
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt

import config as C
import scoring

spec = importlib.util.spec_from_file_location("soil", Path(__file__).with_name("08_soil_layers.py"))
SOIL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SOIL)

OUT = C.ROOT / "outputs" / "combined"
SOIL_OUT = C.ROOT / "outputs" / "soils"
POOR = ("Poorly drained", "Very poorly drained")
CLIMATE_GATE = 0.5
LOCAL_M = 2000
BOOT = 2000
PH = SOIL.CRITERIA["ph"]
BASE_PH = (PH["ideal_low"], PH["ideal_high"], PH["zero_low"], PH["zero_high"])
MASK_CLASSES = {
    1: "scored",
    2: "excluded: poorly or very poorly drained",
    3: "excluded: fails climate gate",
    4: "not rated: missing drainage or pH",
}

PRIMARY = "Combined: drainage 50 / pH 50"
MODELS = {
    "Climate only": {"kind": "climate"},
    PRIMARY: {"d": 0.5, "p": 0.5},
    "Drainage only + exclusion": {"d": 1, "p": 0},
    "pH only + exclusion": {"d": 0, "p": 1},
    "Drainage 70 / pH 30": {"d": 0.7, "p": 0.3},
    "Drainage 30 / pH 70": {"d": 0.3, "p": 0.7},
    "Lowest of drainage and pH": {"method": "min"},
    "Climate 1/3, drainage 1/3, pH 1/3": {"c": 1 / 3, "d": 1 / 3, "p": 1 / 3},
    "Climate 50, drainage 25, pH 25": {"c": 0.5, "d": 0.25, "p": 0.25},
    "No drainage exclusion": {"d": 0.5, "p": 0.5, "exclude": False},
    "pH ideal widened to 6.0-7.5": {"d": 0.5, "p": 0.5, "ph": (6.0, 7.5, 5.0, 8.5)},
}
MODEL_SPEC = {
    "status": "EARLIER MODEL (18 Nov), superseded by the four-factor model; not validated",
    "study_area": "land within 2,000 ft (609.6 m) of the USGS NHD Flathead Lake shoreline, 30 m grid, EPSG:32611",
    "order_of_rules": [
        "not rated if drainage or pH is missing (unless poorly drained)",
        "exclude poorly and very poorly drained land",
        f"exclude land with climate score < {CLIMATE_GATE}",
        "score remaining land = 0.5 x drainage score + 0.5 x pH score",
    ],
    "weights_primary_score": {"drainage": 0.5, "pH": 0.5, "climate": "0 (used as a pass/fail gate)"},
    "normalization": {
        "pH": {
            "method": "trapezoid on 0-50 cm pH",
            **PH,
            "source": "ideal 6.0-7.0: OSU PNW 642; tolerance: assumption",
        },
        "drainage": {
            "method": "ordinal lookup",
            "scores": SOIL.CRITERIA["drainage"],
            "source": "well-drained and poorly-drained ends: extension sources; middle values: assumption",
        },
        "climate": "orchard envelope, unchanged: 0.5 x tmin score + 0.5 x precipitation score "
        "(outputs/suitability/envelope_params.json)",
    },
    "equal_soil_weights_note": "No source supports a specific drainage:pH ratio. 50/50 is a neutral assumption, "
    "tested in sensitivity runs.",
}


def ph_score(ph, p=BASE_PH):
    """Trapezoid pH score: 1 between ideal limits, linear to 0 at the zero points (lo, hi, z0, z1)."""
    lo, hi, z0, z1 = p
    ph = np.asarray(ph, dtype="float64")
    return np.clip(np.minimum.reduce([np.ones_like(ph), (ph - z0) / (lo - z0), (z1 - ph) / (z1 - hi)]), 0, 1)


def climate_score(d, prm):
    """Climate score: 0.5 x minimum-temperature score + 0.5 x precipitation score."""
    return 0.5 * scoring.score(d.tmin_c.to_numpy(), prm["tmin_c"]) + 0.5 * scoring.score(
        d.ppt_mm.to_numpy(), prm["ppt_mm"]
    )


def model_score(d, name, prm):
    """Scores for every row. NaN only for unrated land; excluded land scores 0."""
    m = MODELS[name]
    clim = climate_score(d, prm)
    if m.get("kind") == "climate":
        return clim
    D, P = d.drain_score.to_numpy(float), ph_score(d.ph.to_numpy(float), m.get("ph", BASE_PH))
    if m.get("method") == "min":
        s = np.minimum(D, P)
    else:
        s = m.get("c", 0) * clim + m["d"] * D + m["p"] * P
    poor = d.poor.to_numpy(bool)
    s = np.where(poor & np.isnan(s), 0, s)  # poor land with no pH still has a known drainage limit
    if m.get("exclude", True):
        s = np.where(poor, 0, s)
    return np.where(clim < CLIMATE_GATE - 1e-9, 0, s) if not np.isnan(s).all() else s


def orchard_auc(rows, scores, bg_mask):
    """Each orchard's mean probability of outscoring background (ties = 1/2)."""
    s = np.round(scores, 6)
    order = np.argsort(s[bg_mask])
    bs, bn = s[bg_mask][order], rows.n.to_numpy()[bg_mask][order]
    cum = np.concatenate([[0], np.cumsum(bn)])
    pres = rows.oid.to_numpy() > 0
    lo, hi = np.searchsorted(bs, s[pres], "left"), np.searchsorted(bs, s[pres], "right")
    p = (cum[lo] + 0.5 * (cum[hi] - cum[lo])) / cum[-1]
    d = pd.DataFrame({"oid": rows.oid.to_numpy()[pres], "p": p, "n": rows.n.to_numpy()[pres]})
    return d.groupby("oid").apply(lambda g: np.average(g.p, weights=g.n), include_groups=False)


def load_pixels():
    """Load every study-area cell with its soil, climate, PRISM-cell, orchard and 2 km-zone attributes."""
    with rasterio.open(C.PROCESSED / "soil_mukey_30m.tif") as s:
        mk, prof = s.read(1), s.profile

    def read(p):
        """Read band 1 of a raster."""
        return rasterio.open(p).read(1)

    cid, ppt, tmin = (
        read(C.PROCESSED / f) for f in ("prism_cell_id.tif", "prism_ppt_mm_30m.tif", "prism_tmin_c_30m.tif")
    )
    o = gpd.read_file(C.ORCHARDS)
    o["geometry"] = o.geometry.make_valid()
    o = o.to_crs(C.ANALYSIS_CRS)
    oid = rasterize(
        zip(o.geometry, range(1, 67)), out_shape=mk.shape, transform=prof["transform"], fill=0, dtype="int32"
    )
    dist = distance_transform_edt(oid == 0) * C.CELL_SIZE_M
    t = pd.read_csv(SOIL_OUT / "soil_mapunit_attributes.csv").set_index("mukey")
    z = mk > 0
    d = pd.DataFrame(
        {
            "r": np.nonzero(z)[0],
            "c": np.nonzero(z)[1],
            "mukey": mk[z],
            "cid": cid[z],
            "ppt_mm": ppt[z].astype(float),
            "tmin_c": tmin[z].astype(float),
            "oid": oid[z],
            "local": dist[z] <= LOCAL_M,
        }
    )
    d["ph"] = d.mukey.map(t.ph_0_50cm)
    d["drain"] = d.mukey.map(t.drclassdcd)
    d["drain_score"] = d.mukey.map(t.score_drainage)
    d["poor"] = d.drain.isin(POOR)
    return d, mk.shape, prof


def main():
    """Build the 18 Nov combined model rasters and evaluate it against orchards."""
    OUT.mkdir(parents=True, exist_ok=True)
    px, shape, prof = load_pixels()
    pts, cells = scoring.orchard_cells()
    full = scoring.envelope(cells)

    # ---- map layers (primary model)
    px["climate"] = climate_score(px, full)
    px["score"] = model_score(px, PRIMARY, full)
    unrated = (px.drain_score.isna() | px.ph.isna()) & ~px.poor
    cls = np.select([unrated, px.poor, px.climate < CLIMATE_GATE - 1e-9], [4, 2, 3], 1)
    score = np.full(shape, np.nan, dtype="float32")
    mask = np.zeros(shape, dtype="uint8")
    score[px.r, px.c] = np.where(cls == 1, px.score, np.nan)
    mask[px.r, px.c] = cls
    with rasterio.open(OUT / "suitability_combined.tif", "w", **{**prof, "dtype": "float32", "nodata": np.nan}) as o:
        o.write(score, 1)
        o.update_tags(status=MODEL_SPEC["status"], units="unitless 0-1 score")
    with rasterio.open(OUT / "combined_model_mask.tif", "w", **{**prof, "dtype": "uint8", "nodata": 0}) as o:
        o.write(mask, 1)
        o.update_tags(classes=json.dumps(MASK_CLASSES))
    (OUT / "model_spec.json").write_text(json.dumps(MODEL_SPEC, indent=2))

    # ---- evaluation on identical land for every model: all rated land, including exclusions
    rated = px[cls != 4].copy()
    rows = (
        rated.groupby(["oid", "cid", "mukey", "ppt_mm", "tmin_c", "local"], dropna=False)
        .agg(n=("r", "size"), ph=("ph", "first"), drain_score=("drain_score", "first"), poor=("poor", "first"))
        .reset_index()
    )
    groups = pts.set_index("orchard_id").prism_cell
    present = sorted(set(rows.oid[rows.oid > 0]))
    bgs = {
        "all other zone land": rows.oid.to_numpy() == 0,
        "local land within 2 km of an orchard": (rows.oid.to_numpy() == 0) & rows.local.to_numpy(),
    }
    results, heldout = [], {}
    for name in MODELS:
        for bg_name, bg in bgs.items():
            app = orchard_auc(rows, model_score(rows, name, full), bg).reindex(present)
            parts = []
            for g in sorted(set(groups.reindex(present))):
                prm = scoring.envelope(cells[cells.prism_cell != g])
                a = orchard_auc(rows, model_score(rows, name, prm), bg)
                parts.append(a.reindex([i for i in present if groups[i] == g]))
            ho = pd.concat(parts).reindex(present)
            heldout[(name, bg_name)] = ho
            results.append({"model": name, "background": bg_name, "apparent_auc": app.mean(), "heldout_auc": ho.mean()})
    res = pd.DataFrame(results)

    # Bootstrap difference from climate only, resampling orchard PRISM-cell groups
    rng = np.random.default_rng(392)
    gv = groups.reindex(present).to_numpy()
    uniq = np.unique(gv)
    idx = {g: np.nonzero(gv == g)[0] for g in uniq}
    draws = [np.concatenate([idx[g] for g in rng.choice(uniq, uniq.size)]) for _ in range(BOOT)]
    cols = {k: [] for k in ("auc_ci_low", "auc_ci_high", "diff_vs_climate", "diff_ci_low", "diff_ci_high")}
    for r in res.itertuples():
        a, b = heldout[(r.model, r.background)].to_numpy(), heldout[("Climate only", r.background)].to_numpy()
        ba = np.array([a[i].mean() for i in draws])
        bd = np.array([(a[i] - b[i]).mean() for i in draws])
        cols["auc_ci_low"].append(np.percentile(ba, 2.5))
        cols["auc_ci_high"].append(np.percentile(ba, 97.5))
        cols["diff_vs_climate"].append((a - b).mean())
        cols["diff_ci_low"].append(np.percentile(bd, 2.5))
        cols["diff_ci_high"].append(np.percentile(bd, 97.5))
    res = res.assign(**cols).round(3)
    res.to_csv(OUT / "discrimination_auc.csv", index=False)

    # ---- how much land a cutoff selects, and how much orchard land it captures
    r0 = rows.assign(clim=model_score(rows, "Climate only", full), comb=model_score(rows, PRIMARY, full))
    w = r0[r0.oid > 0].copy()
    w["wt"] = w.n / w.groupby("oid").n.transform("sum")
    hit = []
    for name, col in [("Climate only", "clim"), (PRIMARY, "comb")]:
        for cut in (0.5, 0.7, 0.85, 0.95):
            for bg_name, bg in bgs.items():
                hit.append(
                    {
                        "model": name,
                        "score_at_least": cut,
                        "background": bg_name,
                        "orchard_pct": round(w.wt[w[col] >= cut - 1e-9].sum() / w.oid.nunique() * 100, 1),
                        "background_pct": round(r0.n[bg & (r0[col] >= cut - 1e-9)].sum() / r0.n[bg].sum() * 100, 1),
                    }
                )
    pd.DataFrame(hit).to_csv(OUT / "selectivity_by_cutoff.csv", index=False)

    # ---- per-orchard table and land accounting
    op = (
        px[px.oid > 0]
        .groupby("oid")
        .agg(
            cells_in_zone=("r", "size"),
            mean_climate=("climate", "mean"),
            mean_combined=("score", "mean"),
            pct_excluded_poor=("poor", lambda x: 100 * x.mean()),
        )
        .round(3)
    )
    op.index.name = "orchard_id"
    op.to_csv(OUT / "orchard_scores.csv")
    acct = pd.DataFrame(
        [
            {
                "class": k,
                "name": v,
                "cells": int((cls == k).sum()),
                "km2": round((cls == k).sum() * 900 / 1e6, 2),
                "pct_zone": round((cls == k).mean() * 100, 2),
            }
            for k, v in MASK_CLASSES.items()
        ]
    )
    acct.to_csv(OUT / "land_accounting.csv", index=False)
    s = px.score[cls == 1]
    bins = (
        pd.cut(s, [0, 0.5, 0.75, 0.9, 1.0001], right=False).value_counts(normalize=True, sort=False).mul(100).round(1)
    )
    bins.rename("pct_of_scored_land").to_csv(OUT / "score_distribution.csv")
    weak = int(((scoring.score(px.tmin_c.to_numpy(), full["tmin_c"]) == 0) & (px.climate >= CLIMATE_GATE - 1e-9)).sum())
    summary = {
        "orchards_evaluated": len(present),
        "orchard_prism_groups": int(uniq.size),
        "rated_cells_evaluated": int(rows.n.sum()),
        "local_background_cells": int(rows.n[bgs["local land within 2 km of an orchard"]].sum()),
        "cells_with_zero_tmin_score_that_pass_climate_gate": weak,
        "bootstrap_draws": BOOT,
    }
    (OUT / "evaluation_summary.json").write_text(json.dumps(summary, indent=2))

    pd.set_option("display.width", 200)
    print(acct.drop(columns="class").to_string(index=False))
    print(bins.to_string())
    print(summary)
    print(res.to_string(index=False))
    print(pd.DataFrame(hit).to_string(index=False))


if __name__ == "__main__":
    main()
