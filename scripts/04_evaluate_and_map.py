"""
Step 4 - Compare the climate score with known orchards, and make maps.

Circularity: the envelope is BUILT from the orchard cells, so "orchards score
high" proves nothing by itself. Two non-circular checks are used instead:
  1. Leave-one-cell-out (LOCO): for each of the native PRISM cells holding
     orchards, rebuild the envelope from the OTHER cells and score the held-out
     one. Cells, not orchards, are held out, because orchards sharing a cell
     share identical climate values.
  2. Selectivity: what share of the study area scores as suitable. A model that
     calls almost everything suitable can't tell orchards from non-orchards,
     however well it scores the orchards.

Outputs (outputs/suitability/): evaluation_loco.csv, evaluation_summary.json,
  map_raw_climate.png, map_suitability_climate.png
"""

import json

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.plot import plotting_extent

import config as C
import scoring

pts, cells = scoring.orchard_cells()
status = "2,000-ft shoreline buffer"

# ---- 1. leave-one-cell-out
rows = []
for i, held in cells.iterrows():
    prm = scoring.envelope(cells.drop(index=i))
    s = {v: float(scoring.score([held[v]], prm[v])[0]) for v in C.WEIGHTS}
    rows.append(
        {
            "prism_cell": int(held.prism_cell),
            "n_orchards": int(held.n_orchards),
            **{f"loco_score_{v}": round(s[v], 3) for v in s},
            "loco_suitability": round(sum(C.WEIGHTS[v] * s[v] for v in s), 3),
        }
    )
loco = pd.DataFrame(rows)
loco.to_csv(C.OUT / "evaluation_loco.csv", index=False)

# ---- 2. selectivity, using native PRISM cells (not 30 m pixels) as the unit
with rasterio.open(C.OUT / "suitability_climate.tif") as s:
    suit = s.read(1)
    ext = plotting_extent(s)
    tr = s.transform
with rasterio.open(C.PROCESSED / "prism_cell_id.tif") as s:
    cid = s.read(1)
valid = ~np.isnan(suit) & (cid >= 0)
per_cell = pd.DataFrame({"cell": cid[valid], "s": suit[valid]}).groupby("cell").s.first()
orch_cells = set(cells.prism_cell)
bg = per_cell[~per_cell.index.isin(orch_cells)]

cut = C.SUITABLE_CUTOFF
summary = {
    "study_area": status,
    "native_prism_cells_in_study_area": int(per_cell.size),
    "orchard_cells": int(len(cells)),
    "orchard_cells_overlapping_study_area": int(per_cell.index.isin(orch_cells).sum()),
    "in_sample": {"orchard_cells_scoring_ge_cutoff": int((per_cell[per_cell.index.isin(orch_cells)] >= cut).sum())},
    "loco": {
        "held_out_cells_scoring_ge_cutoff": int((loco.loco_suitability >= cut).sum()),
        "held_out_cells_scoring_1": int((loco.loco_suitability >= 0.999).sum()),
        "mean_held_out_score": round(float(loco.loco_suitability.mean()), 3),
    },
    "selectivity": {
        "share_of_cells_ge_cutoff": round(float((per_cell >= cut).mean()), 3),
        "share_of_cells_eq_1": round(float((per_cell >= 0.999).mean()), 3),
        "mean_background_score": round(float(bg.mean()), 3),
        "mean_orchard_cell_score": round(float(per_cell[per_cell.index.isin(orch_cells)].mean()), 3),
    },
    "cutoff": cut,
}
# Correlation of the two raw variables across the study area (redundancy check)
with rasterio.open(C.PROCESSED / "prism_ppt_mm_30m.tif") as a, rasterio.open(C.PROCESSED / "prism_tmin_c_30m.tif") as b:
    pa, pb = a.read(1), b.read(1)
ok = (pa != a.nodata) & (pb != b.nodata) & (cid >= 0)
raw = pd.DataFrame({"cell": cid[ok], "ppt": pa[ok], "tmin": pb[ok]}).groupby("cell").first()
summary["ppt_tmin_correlation_across_cells"] = round(float(raw.ppt.corr(raw.tmin)), 3)
(C.OUT / "evaluation_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))

# ---- maps
orch = gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(pts.utm_x, pts.utm_y), crs=C.ANALYSIS_CRS)
study = gpd.read_file(C.PROCESSED / "study_area.gpkg")

lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)


def frame(ax, title):
    """Draw the shared map background (lake, study-area outline, orchards) and title on an axis."""
    lake.plot(ax=ax, color="#e4e4e4", edgecolor="#777777", lw=0.4, zorder=0)
    study.boundary.plot(ax=ax, color="k", lw=0.3)
    orch.plot(ax=ax, color="none", edgecolor="k", markersize=22, lw=0.8, label="Known orchards (66)")
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("UTM 11N easting (m)")
    ax.set_ylabel("northing (m)")
    ax.ticklabel_format(style="plain")
    ax.tick_params(labelsize=7)


fig, axes = plt.subplots(1, 2, figsize=(12, 8.5))
for ax, (var, lab, cmap) in zip(
    axes,
    [("ppt_mm", "Annual precipitation (mm)", "Blues"), ("tmin_c", "Mean daily minimum temperature (°C)", "coolwarm")],
):
    with rasterio.open(C.PROCESSED / f"prism_{var}_30m.tif") as s:
        im = ax.imshow(s.read(1, masked=True), extent=ext, cmap=cmap)
    fig.colorbar(im, ax=ax, shrink=0.6, label=lab)
    frame(ax, f"RAW: {lab}\nPRISM 1991–2020 normals, ~800 m cells shown on 30 m grid")
fig.suptitle(f"Raw climate inputs — {status}", fontsize=11)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.text(0.01, 0.01, C.prism_map_notice(), fontsize=7, color="#555555")
fig.savefig(C.OUT / "map_raw_climate.png", dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 10))
im = ax.imshow(np.ma.masked_invalid(suit), extent=ext, cmap="RdYlGn", vmin=0, vmax=1)
fig.colorbar(im, ax=ax, shrink=0.6, label="Climate suitability score (0–1, unitless)")
frame(ax, "Climate-only suitability (0.5 × tmin score + 0.5 × precip score)")
ax.legend(loc="lower left", fontsize=8)
ax.text(
    0.01,
    0.99,
    (
        f"{status} (USGS NHD shoreline; lake shown in grey)\n"
        "Climate component only; soils and slope are added in the four-factor model\n"
        "Weights and thresholds are modeling assumptions\n"
        f"{summary['selectivity']['share_of_cells_ge_cutoff']:.0%} of PRISM cells score ≥ {cut}"
    ),
    transform=ax.transAxes,
    va="top",
    ha="left",
    fontsize=8,
    bbox=dict(fc="white", alpha=0.85, lw=0),
)
ax.texts[-1].set_position((0.0, -0.06))  # keep the note off the shoreline ring
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.text(0.01, 0.01, C.prism_map_notice(), fontsize=7, color="#555555")
fig.savefig(C.OUT / "map_suitability_climate.png", dpi=150)
plt.close(fig)
print("maps written")
