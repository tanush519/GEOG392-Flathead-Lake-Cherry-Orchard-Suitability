"""Envelope scoring shared by the model (step 3) and the evaluation (step 4)."""

import numpy as np
import pandas as pd
import rasterio

import config as C


def orchard_cells():
    """One row per native PRISM cell that contains >= 1 orchard (n is the real
    number of independent climate values, not 66 orchards)."""
    import geopandas as gpd

    g = gpd.read_file(C.ORCHARDS)
    g["geometry"] = g.geometry.make_valid()
    g["orchard_id"] = range(1, len(g) + 1)
    pts = g.to_crs("EPSG:4269").geometry.representative_point()
    xy = list(zip(pts.x, pts.y))
    df = pd.DataFrame({"orchard_id": g["orchard_id"]})
    for name, path in C.PRISM.items():
        with rasterio.open(path) as src:
            df[name] = [v[0] for v in src.sample(xy)]
            if name == "ppt_mm":
                df["prism_cell"] = [r * src.width + c for r, c in (src.index(x, y) for x, y in xy)]
    df["utm_x"], df["utm_y"] = zip(*[(p.x, p.y) for p in pts.to_crs(C.ANALYSIS_CRS)])
    cells = (
        df.groupby("prism_cell")
        .agg(n_orchards=("orchard_id", "size"), ppt_mm=("ppt_mm", "first"), tmin_c=("tmin_c", "first"))
        .reset_index()
    )
    return df, cells


def envelope(cells):
    """Score parameters from orchard-cell values: core range [min, max] and a
    linear tolerance of TOL_SD standard deviations beyond it."""
    p = {}
    for var, spec in C.ENVELOPE.items():
        v = cells[var].to_numpy(float)
        p[var] = dict(
            lo=float(v.min()),
            hi=float(v.max()),
            tol=float(C.TOL_SD * v.std(ddof=1)),
            sides=spec["sides"],
            n_cells=int(v.size),
        )
    return p


def score(x, prm):
    """0-1 suitability score for raw values x (NaN stays NaN)."""
    x = np.asarray(x, dtype="float64")
    s = np.ones_like(x)
    if prm["sides"] in ("low", "both"):
        s = np.minimum(s, 1 - (prm["lo"] - x) / prm["tol"])
    if prm["sides"] in ("high", "both"):
        s = np.minimum(s, 1 - (x - prm["hi"]) / prm["tol"])
    s = np.clip(s, 0, 1)
    s[np.isnan(x)] = np.nan
    return s


def combine(scores):
    """Weighted linear combination of per-variable scores."""
    assert abs(sum(C.WEIGHTS.values()) - 1) < 1e-9, "weights must sum to 1"
    return sum(C.WEIGHTS[k] * scores[k] for k in C.WEIGHTS)
