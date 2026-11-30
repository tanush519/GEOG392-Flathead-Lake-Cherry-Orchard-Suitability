"""
Step 23b - Slide-ready map of the four-factor model (climate, drainage, pH, slope at 1/4 each).
Score bins are for display only. Output: outputs/four_factor/four_factor_suitability_map.png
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
INK, MUTED, LAKE = "#1F2A30", "#5C6870", "#F1F4F6"
ZOOM = (719600, 5300600, 723900, 5312400)
PRIMARY = "F1 Four-factor: climate, drainage, pH, slope 1/4 each"
BLEND = "R1 Equal: climate 1/3, drainage 1/3, pH 1/3"
CLASSES = [
    (1, "#D3EBDD", "Lower", "Score below 0.50"),
    (2, "#8CC9B0", "Moderate", "0.50 to 0.74"),
    (3, "#37917C", "High", "0.75 to 0.89"),
    (4, "#0B5D50", "Highest", "0.90 to 1.00"),
    (5, "#B8352B", "Excluded", "Poorly or very poorly drained"),
    (6, "#BDBDBD", "Not rated", "Missing drainage or pH"),
]

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.edgecolor": "#AEB7BC"})
with rasterio.open(OUT / "suitability_four_factor.tif") as s:
    score = s.read(1)
    extent = plotting_extent(s)
with rasterio.open(OUT / "four_factor_mask.tif") as s:
    mask = s.read(1)
disp = np.zeros(mask.shape, dtype="uint8")
ok = mask == 1
disp[ok] = np.digitize(score[ok], [0.5, 0.75, 0.9]) + 1
disp[mask == 2] = 5
disp[mask == 4] = 6
area = {k: (disp == k).sum() / (disp > 0).sum() * 100 for k in range(1, 7)}
auc = pd.read_csv(OUT / "four_factor_discrimination_auc.csv")
lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)
o = gpd.read_file(C.ORCHARDS)
o["geometry"] = o.geometry.make_valid()
o = o.to_crs(C.ANALYSIS_CRS)
cmap = ListedColormap([c[1] for c in CLASSES])
norm = BoundaryNorm(np.arange(0.5, 7), cmap.N)
shown = np.ma.masked_equal(disp, 0)


def draw(ax, b=None):
    """Draw the lake and classified raster on an axis; zoom to (xmin, ymin, xmax, ymax) if given."""
    lake.plot(ax=ax, color=LAKE, edgecolor="#9AA7AE", lw=0.35, zorder=1)
    ax.imshow(shown, extent=extent, cmap=cmap, norm=norm, interpolation="nearest", zorder=2)
    if b:
        ax.set_xlim(b[0], b[2])
        ax.set_ylim(b[1], b[3])
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_aspect("equal")


def scalebar(ax, km):
    """Draw a scale bar of `km` kilometres in the lower-left corner of a map axis."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    sx, sy = x0 + 0.07 * (x1 - x0), y0 + 0.04 * (y1 - y0)
    ax.plot([sx, sx + km * 1000], [sy, sy], color=INK, lw=2.2, solid_capstyle="butt", zorder=6)
    ax.text(sx + km * 500, sy + 0.012 * (y1 - y0), f"{km} km", ha="center", va="bottom", fontsize=8.5, zorder=6)


fig = plt.figure(figsize=(13.33, 7.5), dpi=200, facecolor="white")
fig.text(
    0.035,
    0.945,
    "Four-factor suitability: climate, soil drainage, soil pH and slope",
    fontsize=19,
    fontweight="bold",
    va="center",
)
fig.text(
    0.035,
    0.895,
    "Equal weights (25% each, a modeling assumption), land within 2,000 ft of Flathead Lake, Montana",
    fontsize=12.5,
    color=MUTED,
    va="center",
)
gs = GridSpec(
    1, 3, figure=fig, left=0.035, right=0.975, top=0.835, bottom=0.085, width_ratios=[1.32, 0.62, 1.42], wspace=0.07
)
ax = fig.add_subplot(gs[0])
draw(ax)
o.representative_point().plot(ax=ax, color="white", edgecolor=INK, markersize=9, lw=0.55, zorder=4)
ax.add_patch(Rectangle(ZOOM[:2], ZOOM[2] - ZOOM[0], ZOOM[3] - ZOOM[1], fill=False, ec=INK, lw=1.1, zorder=5))
ax.set_title("Whole study area", fontsize=11, loc="left", color=MUTED)
ax.text(
    712800, 5320500, "Flathead\nLake", ha="center", va="center", fontsize=11, style="italic", color="#6D7D86", zorder=3
)
scalebar(ax, 5)
ax.annotate(
    "N",
    xy=(0.93, 0.97),
    xytext=(0.93, 0.89),
    xycoords="axes fraction",
    ha="center",
    fontsize=10,
    arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.1),
    zorder=6,
)
az = fig.add_subplot(gs[1])
draw(az, ZOOM)
o.boundary.plot(ax=az, color=INK, lw=0.7, zorder=4)
az.set_title("East-shore orchards", fontsize=11, loc="left", color=MUTED)
scalebar(az, 1)
for p in (ax, az):
    p.set_xlabel("")
    p.set_ylabel("")

pos = gs[2].get_position(fig)
la = fig.add_axes([pos.x0 + 0.015, pos.y1 - 0.265, pos.width - 0.015, 0.265])
la.axis("off")
la.set_xlim(0, 1)
la.set_ylim(0, 1)
la.text(0, 0.98, "Suitability", fontsize=11, fontweight="bold", va="top")
la.text(1, 0.98, "Share of zone", fontsize=9, color=MUTED, va="top", ha="right")
order = [4, 3, 2, 1, 5, 6]
lookup = {c[0]: c for c in CLASSES}
for i, k in enumerate(order):
    _, col, name, desc = lookup[k]
    y = 0.81 - i * 0.135
    la.add_patch(Rectangle((0, y - 0.04), 0.05, 0.08, color=col, lw=0))
    la.text(0.075, y, name, fontsize=9.8, fontweight="bold", va="center")
    la.text(0.27, y, desc, fontsize=9, color=MUTED, va="center")
    la.text(1, y, f"{area[k]:.0f}%", fontsize=9.5, va="center", ha="right")
la.scatter([0.025], [0.0], s=24, c="white", edgecolors=INK, linewidths=0.8, clip_on=False)
la.text(0.075, 0, "Orchard", fontsize=9.8, fontweight="bold", va="center")
la.text(0.27, 0, "Dot on full map, outline on close-up", fontsize=9, color=MUTED, va="center")

da = fig.add_axes([pos.x0 + 0.135, pos.y0 + 0.178, pos.width - 0.165, 0.212])
head_tf = blended_transform_factory(fig.transFigure, da.transData)
rows = [
    ("Climate only", "#5C6870", "o", "Climate only"),
    (BLEND, "#C98716", "s", "3 factors (previous)"),
    (PRIMARY, "#0B6E5F", "D", "4 factors (mapped)"),
]
heads = [
    ("all other zone land", "Against all other zone land", 5.1),
    ("local land within 2 km of an orchard", "Against land within 2 km of orchards", 1.75),
]
for bg, head, top in heads:
    da.text(
        pos.x0 + 0.015,
        top + 0.62,
        head,
        fontsize=9.3,
        fontweight="bold",
        va="center",
        clip_on=False,
        transform=head_tf,
        ha="left",
    )
    for j, (m, col, mk, lab) in enumerate(rows):
        r = auc[(auc.model == m) & (auc.background == bg)].iloc[0]
        y = top - j * 0.85
        da.plot([r.auc_ci_low, r.auc_ci_high], [y, y], color=col, lw=1.6, solid_capstyle="round", zorder=2)
        da.scatter(r.heldout_auc, y, s=38, color=col, marker=mk, edgecolor="white", linewidth=0.8, zorder=3)
        da.text(0.895, y, f"{int(r.heldout_auc * 100 + .5 + 1e-9) / 100:.2f}", fontsize=9.2, va="center", ha="right")
        da.text(0.435, y, lab, fontsize=8.8, va="center", ha="right", clip_on=False)
da.axvline(0.5, color="#AEB7BC", lw=0.9, ls=(0, (3, 3)), zorder=1)
da.set_xlim(0.45, 0.9)
da.set_ylim(-0.25, 5.95)
da.set_yticks([])
da.set_xticks([0.5, 0.6, 0.7, 0.8])
da.tick_params(axis="x", labelsize=8, length=2, colors=MUTED)
for sp in ("top", "right", "left"):
    da.spines[sp].set_visible(False)
da.set_xlabel("Held-out AUC with 95% interval (0.5 = no better than chance)", fontsize=8.3, color=MUTED, labelpad=2)
fig.text(
    pos.x0 + 0.015,
    pos.y0 + 0.425,
    "Does it separate orchard land from other land?",
    fontsize=11,
    fontweight="bold",
    va="center",
)

na = fig.add_axes([pos.x0 + 0.015, pos.y0, pos.width - 0.015, 0.105])
na.axis("off")
na.text(
    0,
    1,
    "Not validated: orchards help define the climate criteria and show\nonly where cherries are grown now, not every "
    "suitable site.\n"
    "Equal weights are an assumption; slope drives ~41% of variation.",
    fontsize=9,
    va="top",
    linespacing=1.32,
)
fig.text(
    0.035,
    0.038,
    "Mapped score: 25% each climate, drainage, pH, slope; poorly drained land excluded. Sources: USDA-NRCS "
    "gNATSGO/SSURGO 2020; USGS 3DEP; "
    "PRISM 1991–2020; USGS NHD. UTM 11N.",
    fontsize=7.8,
    color=MUTED,
    va="center",
)
fig.text(0.035, 0.012, C.prism_map_notice() + " " + C.ORCHARD_CREDIT, fontsize=7.2, color=MUTED, va="center")
fig.savefig(OUT / "four_factor_suitability_map.png", dpi=200, facecolor="white")
print("wrote", OUT / "four_factor_suitability_map.png")
