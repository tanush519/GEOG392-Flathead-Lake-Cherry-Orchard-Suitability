"""
Step 8 - Soil drainage and pH layers, soil scores, and orchard comparison.

The soil scores are combined with climate and slope later (steps 11, 14, 22).

Raw attributes per map unit
  drainage : muaggatt.drclassdcd (drainage class of the dominant condition)
  pH       : chorizon.ph1to1h2o_r (1:1 water), thickness-weighted over 0-50 cm
             within each component, then weighted by comppct_r across the
             components of the map unit that have pH data.

Soil scoring criteria (see CRITERIA below and docs/soil_criteria.md)
  pH 6.0-7.0 ideal range: Long et al., OSU Extension PNW 642.
  Well-drained requirement: PNW 642; Univ. Kentucky sweet cherry profile; MSU EB0222.
  The intermediate values are modeling assumptions and are labelled as such.

Outputs
  data/processed/soil_ph_0_50cm_30m.tif, soil_drainage_code_30m.tif   (raw)
  outputs/soils/soil_score_ph.tif, soil_score_drainage.tif,
                soil_screen_class.tif, soil_mapunit_attributes.csv,
                soil_join_check.csv, soil_orchard_comparison.csv, soil_summary.json
"""

import json

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

import config as C

SOILS = C.DATA / "soils"
OUT = C.ROOT / "outputs" / "soils"
OUT.mkdir(parents=True, exist_ok=True)

PH_DEPTH_CM = (0, 50)

# Final soil criteria. Endpoints come from the sources above; values marked
# "judgement" are modeling assumptions.
CRITERIA = {
    "ph": {
        "ideal_low": 6.0,
        "ideal_high": 7.0,  # PNW 642
        "zero_low": 5.0,
        "zero_high": 8.0,
    },  # judgement: 1 pH unit tolerance
    "drainage": {
        "Well drained": 1.0,  # sources: required/preferred
        "Moderately well drained": 0.7,  # judgement
        "Somewhat excessively drained": 0.7,  # judgement: light soil, irrigable
        "Excessively drained": 0.4,  # judgement: droughty
        "Somewhat poorly drained": 0.2,  # judgement
        "Poorly drained": 0.0,  # sources: trees generally fail
        "Very poorly drained": 0.0,  # sources: trees generally fail
    },
}
DRAIN_CODE = {k: i + 1 for i, k in enumerate(CRITERIA["drainage"])}
CLASSES = {
    1: "Best match: well drained, pH 6.0–7.0",
    2: "Workable: adequate drainage, pH outside ideal",
    3: "Limited: drainage or pH marginal",
    4: "Poorly drained",
    5: "Not rated (water, fill, no data)",
}


def ph_score(ph):
    """Score soil pH 0-1: 1 inside the ideal range, falling linearly to 0 at the zero points."""
    p = CRITERIA["ph"]
    ph = np.asarray(ph, dtype="float64")
    s = np.minimum.reduce(
        [
            np.ones_like(ph),
            (ph - p["zero_low"]) / (p["ideal_low"] - p["zero_low"]),
            (p["zero_high"] - ph) / (p["zero_high"] - p["ideal_high"]),
        ]
    )
    s = np.clip(s, 0, 1)
    s[np.isnan(ph)] = np.nan
    return s


def screen_class(drain, ph):
    """Assign a map unit to a soil screening class from its drainage class and pH."""
    if drain in ("Poorly drained", "Very poorly drained"):
        return 4
    if pd.isna(drain) or pd.isna(ph):
        return 5
    p = CRITERIA["ph"]
    if drain in ("Excessively drained", "Somewhat poorly drained") or not p["zero_low"] < ph < p["zero_high"]:
        return 3
    if drain == "Well drained" and p["ideal_low"] <= ph <= p["ideal_high"]:
        return 1
    return 2


def mapunit_table():
    """Build one row per map unit with drainage class and component-weighted 0-50 cm pH, plus scores."""
    str_key = {"cokey": str}
    ma = pd.read_csv(SOILS / "soil_muaggatt.csv")
    co = pd.read_csv(SOILS / "soil_component.csv", dtype=str_key)
    hz = pd.read_csv(SOILS / "soil_chorizon.csv", dtype=str_key)
    d0, d1 = PH_DEPTH_CM
    h = hz.dropna(subset=["ph1to1h2o_r", "hzdept_r", "hzdepb_r"]).copy()
    h["t"] = (h.hzdepb_r.clip(upper=d1) - h.hzdept_r.clip(lower=d0)).clip(lower=0)
    h = h[h.t > 0]
    h["pt"] = h.ph1to1h2o_r * h.t
    cp = h.groupby("cokey")[["pt", "t"]].sum()
    cp["comp_ph"] = cp.pt / cp.t
    c = co.merge(cp[["comp_ph"]], left_on="cokey", right_index=True, how="left")
    c["w"] = c.comppct_r.where(c.comp_ph.notna(), 0).fillna(0)
    c["wp"] = c.w * c.comp_ph.fillna(0)
    g = c.groupby("mukey")[["w", "wp"]].sum()
    g["ph_0_50cm"] = (g.wp / g.w).where(g.w > 0)
    g = g.rename(columns={"w": "pct_of_unit_with_ph"})[["ph_0_50cm", "pct_of_unit_with_ph"]]
    t = ma.set_index("mukey")[["muname", "drclassdcd", "drclasswettest", "hydgrpdcd"]].join(g)
    t["score_ph"] = ph_score(t.ph_0_50cm)
    t["score_drainage"] = t.drclassdcd.map(CRITERIA["drainage"])
    t["drain_code"] = t.drclassdcd.map(DRAIN_CODE).fillna(0).astype(int)
    t["screen_class"] = [screen_class(d, p) for d, p in zip(t.drclassdcd, t.ph_0_50cm)]
    return t


def lookup(mukey_arr, series, fill):
    """Map an array of map-unit keys to values from a Series indexed by key; `fill` where missing."""
    keys = series.index.to_numpy()
    order = np.argsort(keys)
    keys, vals = keys[order], series.to_numpy()[order]
    out = np.full(mukey_arr.shape, fill, dtype=vals.dtype)
    on = mukey_arr > 0
    out[on] = vals[np.searchsorted(keys, mukey_arr[on])]
    return out


def main():
    """Write the soil attribute rasters, scores, join checks and orchard comparison tables."""
    t = mapunit_table()
    with rasterio.open(C.PROCESSED / "soil_mukey_30m.tif") as s:
        mk = s.read(1)
        prof = s.profile
    u, n = np.unique(mk[mk > 0], return_counts=True)
    assert set(u) == set(t.index), "raster map units and attribute table differ"
    t["cells"] = pd.Series(n, index=u)
    t["pct_study_area"] = (t.cells / n.sum() * 100).round(3)
    t.sort_values("cells", ascending=False).to_csv(OUT / "soil_mapunit_attributes.csv")

    fprof = {**prof, "dtype": "float32", "nodata": np.nan}
    bprof = {**prof, "dtype": "uint8", "nodata": 0}
    layers = [
        (
            C.PROCESSED / "soil_ph_0_50cm_30m.tif",
            lookup(mk, t.ph_0_50cm.astype("float64"), np.nan),
            fprof,
            "pH (1:1 water), raw",
        ),
        (
            OUT / "soil_score_ph.tif",
            lookup(mk, t.score_ph.astype("float64"), np.nan),
            fprof,
            "soil 0-1 score (final criteria)",
        ),
        (
            OUT / "soil_score_drainage.tif",
            lookup(mk, t.score_drainage.astype("float64"), np.nan),
            fprof,
            "soil 0-1 score (final criteria)",
        ),
        (
            C.PROCESSED / "soil_drainage_code_30m.tif",
            lookup(mk, t.drain_code.astype("uint8"), 0),
            bprof,
            json.dumps(DRAIN_CODE),
        ),
        (OUT / "soil_screen_class.tif", lookup(mk, t.screen_class.astype("uint8"), 0), bprof, json.dumps(CLASSES)),
    ]
    for path, arr, p, note in layers:
        with rasterio.open(path, "w", **p) as o:
            o.write(arr.astype(p["dtype"]), 1)
            o.update_tags(note=note)

    # Join and missing-value report, by map units and by study-area share
    A = t.cells.sum()
    rows = [("map units in raster", len(u), 100.0)]
    for label, mask in [
        ("with drainage class", t.drclassdcd.notna()),
        ("missing drainage class", t.drclassdcd.isna()),
        ("with pH", t.ph_0_50cm.notna()),
        ("missing pH", t.ph_0_50cm.isna()),
        ("with both", t.drclassdcd.notna() & t.ph_0_50cm.notna()),
        ("pH from <50% of the unit", t.ph_0_50cm.notna() & (t.pct_of_unit_with_ph < 50)),
    ]:
        rows.append((label, int(mask.sum()), round(t.cells[mask].sum() / A * 100, 2)))
    pd.DataFrame(rows, columns=["check", "map_units", "pct_study_area"]).to_csv(
        OUT / "soil_join_check.csv", index=False
    )

    # Orchards vs the rest of the shoreline zone (criteria come from the literature,
    # not from the orchards, so this comparison is not circular)
    o = gpd.read_file(C.ORCHARDS)
    o["geometry"] = o.geometry.make_valid()
    o["orchard_id"] = range(1, len(o) + 1)
    o = o.to_crs(C.ANALYSIS_CRS)
    oid = rasterize(
        zip(o.geometry, o.orchard_id), out_shape=mk.shape, transform=prof["transform"], fill=0, dtype="int32"
    )
    cls = layers[4][1]
    in_o, rest = (oid > 0) & (mk > 0), (oid == 0) & (mk > 0)
    dom = pd.DataFrame({"o": oid[in_o], "m": mk[in_o]}).groupby("o").m.agg(lambda x: x.value_counts().index[0])
    cmp_rows = []
    for k, name in CLASSES.items():
        cmp_rows.append(
            {
                "class": k,
                "name": name,
                "orchard_area_pct": round(float((cls[in_o] == k).mean() * 100), 1),
                "other_shoreline_pct": round(float((cls[rest] == k).mean() * 100), 1),
                "orchards_dominant_class_n": int((t.screen_class.reindex(dom).to_numpy() == k).sum()),
            }
        )
    cmp_df = pd.DataFrame(cmp_rows)
    cmp_df.to_csv(OUT / "soil_orchard_comparison.csv", index=False)

    ph_all = layers[0][1]
    summ = {
        "status": "final soil criteria; scores combined with climate and slope in the four-factor model",
        "orchard_cells_30m": int(in_o.sum()),
        "orchards_with_soil_cells": int(dom.size),
        "distinct_dominant_map_units_at_orchards": int(dom.nunique()),
        "median_ph_orchard_cells": round(float(np.nanmedian(ph_all[in_o])), 2),
        "median_ph_other_shoreline": round(float(np.nanmedian(ph_all[rest])), 2),
        "study_area_km2_rated": round(float((mk > 0).sum() * 900 / 1e6), 1),
        "criteria": CRITERIA,
    }
    (OUT / "soil_summary.json").write_text(json.dumps(summ, indent=2))
    print(pd.DataFrame(rows, columns=["check", "map_units", "pct_study_area"]).to_string(index=False))
    print(cmp_df.drop(columns="class").to_string(index=False))
    print({k: v for k, v in summ.items() if k not in ("criteria", "status")})


if __name__ == "__main__":
    main()
