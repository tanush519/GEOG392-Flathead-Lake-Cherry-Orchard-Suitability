"""
Step 23 - Side-by-side map: three-factor model (step 14, R1) vs four-factor model (step 22, F1).
Same display bins as step 12 (display only). Output: outputs/four_factor/four_factor_comparison_map.png
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Rectangle
from matplotlib.transforms import blended_transform_factory
from rasterio.plot import plotting_extent

import config as C

OUT = C.ROOT / "outputs" / "four_factor"
REV = C.ROOT / "outputs" / "revised"
INK, MUTED, LAKE = "#1F2A30", "#5C6870", "#F1F4F6"
ORIGINAL = "R1 Equal: climate 1/3, drainage 1/3, pH 1/3"
REC = "F1 Four-factor: climate, drainage, pH, slope 1/4 each"
CLASSES = [
    (1, "#D3EBDD", "Lower", "Below 0.50"),
    (2, "#8CC9B0", "Moderate", "0.50 to 0.74"),
    (3, "#37917C", "High", "0.75 to 0.89"),
    (4, "#0B5D50", "Highest", "0.90 to 1.00"),
    (5, "#B8352B", "Excluded", "Poorly drained"),
    (6, "#BDBDBD", "Not rated", "Missing soil data"),
]


def classes(score_path, mask):
    """Classify a score raster into display bins (plus excluded / not-rated classes) for mapping."""
    with rasterio.open(score_path) as s:
        sc = s.read(1)
    d = np.zeros(mask.shape, dtype="uint8")
    ok = mask == 1
    d[ok] = np.digitize(sc[ok], [0.5, 0.75, 0.9]) + 1
    d[mask == 2] = 5
    d[mask == 4] = 6
    return np.ma.masked_equal(d, 0)


plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.edgecolor": "#AEB7BC"})
with rasterio.open(REV / "revised_model_mask.tif") as s:
    m_orig = s.read(1)
    extent = plotting_extent(s)
with rasterio.open(OUT / "four_factor_mask.tif") as s:
    m_rev = s.read(1)
maps = [
    ("Before: climate, drainage, pH (1/3 each)", classes(REV / "suitability_revised_equal_thirds.tif", m_orig)),
    ("After: climate, drainage, pH, slope (1/4 each)", classes(OUT / "suitability_four_factor.tif", m_rev)),
]
shares = (
    pd.read_csv(OUT / "score_distribution_comparison.csv")
    .iloc[:6]
    .rename(columns={"three_factor_pct_zone": "original_pct_zone", "four_factor_pct_zone": "recommended_pct_zone"})
)
auc = pd.read_csv(OUT / "four_factor_discrimination_auc.csv")
lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)
o = gpd.read_file(C.ORCHARDS)
o["geometry"] = o.geometry.make_valid()
o = o.to_crs(C.ANALYSIS_CRS)
cmap = ListedColormap([c[1] for c in CLASSES])
norm = BoundaryNorm(np.arange(0.5, 7), cmap.N)

fig = plt.figure(figsize=(13.33, 7.5), dpi=200, facecolor="white")
fig.text(
    0.035,
    0.945,
    "Adding slope separates orchard land from nearby land more clearly",
    fontsize=18,
    fontweight="bold",
    va="center",
)
fig.text(
    0.035,
    0.895,
    "Suitability, land within 2,000 ft of Flathead Lake, Montana. Same colour bins on both maps.",
    fontsize=12,
    color=MUTED,
    va="center",
)
gs = GridSpec(
    1, 3, figure=fig, left=0.035, right=0.975, top=0.835, bottom=0.085, width_ratios=[1, 1, 1.25], wspace=0.05
)
for i, (title, disp) in enumerate(maps):
    ax = fig.add_subplot(gs[i])
    lake.plot(ax=ax, color=LAKE, edgecolor="#9AA7AE", lw=0.35, zorder=1)
    ax.imshow(disp, extent=extent, cmap=cmap, norm=norm, interpolation="nearest", zorder=2)
    o.representative_point().plot(ax=ax, color="white", edgecolor=INK, markersize=8, lw=0.5, zorder=4)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_aspect("equal")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_title(title, fontsize=10.5, loc="left", color=INK if i else MUTED, fontweight="bold" if i else "normal")
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    sx, sy = x0 + 0.07 * (x1 - x0), y0 + 0.04 * (y1 - y0)
    ax.plot([sx, sx + 5000], [sy, sy], color=INK, lw=2.2, solid_capstyle="butt", zorder=6)
    ax.text(sx + 2500, sy + 0.012 * (y1 - y0), "5 km", ha="center", va="bottom", fontsize=8.5, zorder=6)
    if i == 0:
        ax.annotate(
            "N",
            xy=(0.92, 0.97),
            xytext=(0.92, 0.89),
            xycoords="axes fraction",
            ha="center",
            fontsize=10,
            arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.1),
            zorder=6,
        )

pos = gs[2].get_position(fig)
la = fig.add_axes([pos.x0 + 0.02, pos.y1 - 0.3, pos.width - 0.02, 0.3])
la.axis("off")
la.set_xlim(0, 1)
la.set_ylim(0, 1)
la.text(0, 0.98, "Suitability class", fontsize=11, fontweight="bold", va="top")
la.text(0.80, 0.98, "Before", fontsize=9, color=MUTED, va="top", ha="right")
la.text(1, 0.98, "After", fontsize=9, color=MUTED, va="top", ha="right")
for j, k in enumerate([4, 3, 2, 1, 5, 6]):
    _, col, name, desc = CLASSES[k - 1]
    y = 0.82 - j * 0.125
    la.add_patch(Rectangle((0, y - 0.04), 0.05, 0.08, color=col, lw=0))
    la.text(0.075, y, name, fontsize=9.6, fontweight="bold", va="center")
    la.text(0.30, y, desc, fontsize=8.8, color=MUTED, va="center")
    r = shares.iloc[k - 1]
    la.text(0.80, y, f"{r.original_pct_zone:.0f}%", fontsize=9.3, va="center", ha="right", color=MUTED)
    la.text(1, y, f"{r.recommended_pct_zone:.0f}%", fontsize=9.3, va="center", ha="right")
la.scatter([0.025], [0.06], s=22, c="white", edgecolors=INK, linewidths=0.8, clip_on=False)
la.text(0.075, 0.06, "Orchard", fontsize=9.6, fontweight="bold", va="center")

fig.text(
    pos.x0 + 0.02,
    pos.y0 + 0.43,
    "Does it separate orchard land from other land?",
    fontsize=11,
    fontweight="bold",
    va="center",
)
da = fig.add_axes([pos.x0 + 0.17, pos.y0 + 0.165, pos.width - 0.2, 0.235])
rows = [
    ("Climate only", "#5C6870", "o", "Climate only"),
    (ORIGINAL, "#B07A2A", "s", "Before (3 factors)"),
    (REC, "#0B5D50", "D", "After (+ slope)"),
]

tf = blended_transform_factory(fig.transFigure, da.transData)
for bg, head, top in [
    ("all other zone land", "Against all other zone land", 5.1),
    ("local land within 2 km of an orchard", "Against land within 2 km of orchards", 1.75),
]:
    da.text(pos.x0 + 0.02, top + 0.62, head, fontsize=9.2, fontweight="bold", va="center", transform=tf, clip_on=False)
    for j, (m, col, mk, lab) in enumerate(rows):
        r = auc[(auc.model == m) & (auc.background == bg)].iloc[0]
        y = top - j * 0.85
        da.plot([r.auc_ci_low, r.auc_ci_high], [y, y], color=col, lw=1.6, solid_capstyle="round", zorder=2)
        da.scatter(r.heldout_auc, y, s=36, color=col, marker=mk, edgecolor="white", linewidth=0.8, zorder=3)
        da.text(0.955, y, f"{int(r.heldout_auc * 100 + .5 + 1e-9) / 100:.2f}", fontsize=9, va="center", ha="right")
        da.text(pos.x0 + 0.02, y, lab, fontsize=8.7, va="center", ha="left", transform=tf, clip_on=False)
da.axvline(0.5, color="#AEB7BC", lw=0.9, ls=(0, (3, 3)), zorder=1)
da.set_xlim(0.45, 0.96)
da.set_ylim(-0.25, 5.95)
da.set_yticks([])
da.set_xticks([0.5, 0.6, 0.7, 0.8])
da.tick_params(axis="x", labelsize=8, length=2, colors=MUTED)
for sp in ("top", "right", "left"):
    da.spines[sp].set_visible(False)
da.set_xlabel("Held-out AUC, 95% interval (0.5 = chance)", fontsize=8.2, color=MUTED, labelpad=2)

na = fig.add_axes([pos.x0 + 0.02, pos.y0, pos.width - 0.02, 0.1])
na.axis("off")
na.text(
    0,
    1,
    "Not validated: orchards helped define the climate criteria and\nshow where cherries are grown now. Equal weights "
    "are an assumption;\n"
    "slope now drives about 41% of score variation, climate about 9%.",
    fontsize=8.8,
    va="top",
    linespacing=1.3,
)
fig.text(
    0.035,
    0.038,
    "Both maps exclude poorly drained land. Slope: USGS 3DEP 10 m DEM, 1 at 4–8%, 0 at 25%+. Sources: USDA-NRCS "
    "gNATSGO/SSURGO 2020; "
    "PRISM 1991–2020; USGS NHD.",
    fontsize=7.8,
    color=MUTED,
    va="center",
)
fig.text(0.035, 0.012, C.prism_map_notice() + " " + C.ORCHARD_CREDIT, fontsize=7.2, color=MUTED, va="center")
fig.savefig(OUT / "four_factor_comparison_map.png", dpi=200, facecolor="white")
print("wrote", OUT / "four_factor_comparison_map.png")
