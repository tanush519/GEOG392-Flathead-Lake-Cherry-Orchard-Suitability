"""
Step 20 - Slide-ready slope suitability map. Output: outputs/slope/slope_suitability_map.png
Score bins are for display only.
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Rectangle
from rasterio.plot import plotting_extent

import config as C

OUT = C.ROOT / "outputs" / "slope"
INK, MUTED, LAKE = "#1F2A30", "#5C6870", "#E4EBF0"
ZOOM = (719600, 5300600, 723900, 5312400)
CLASSES = [
    (1, "#F4EBC1", "Low", "0 to 0.24", "steeper than 20%"),
    (2, "#C9DFA0", "Fair", "0.25 to 0.49", ""),
    (3, "#86C08A", "Moderate", "0.50 to 0.74", ""),
    (4, "#3D9A70", "High", "0.75 to 0.99", ""),
    (5, "#0B5D50", "Ideal", "1.00", "4 to 8% slope"),
]

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.edgecolor": "#AEB7BC"})
with rasterio.open(OUT / "slope_score.tif") as s:
    sc = s.read(1)
    extent = plotting_extent(s)
disp = np.zeros(sc.shape, "uint8")
ok = np.isfinite(sc)
disp[ok] = np.digitize(sc[ok], [0.25, 0.5, 0.75, 0.9999]) + 1
share = {k: (disp == k).sum() / ok.sum() * 100 for k in range(1, 6)}
shown = np.ma.masked_equal(disp, 0)
cmap = ListedColormap([c[1] for c in CLASSES])
norm = BoundaryNorm(np.arange(0.5, 6), cmap.N)
lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)
o = gpd.read_file(C.ORCHARDS)
o["geometry"] = o.geometry.make_valid()
o = o.to_crs(C.ANALYSIS_CRS)
cmp = pd.read_csv(OUT / "slope_class_comparison.csv").set_index("slope_class")
auc = pd.read_csv(OUT / "slope_discrimination_auc.csv")
a = auc[auc.model.str.startswith("Primary: ideal")].set_index("background").auc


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
    ax.set_xlabel("")
    ax.set_ylabel("")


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
    "Orchards avoid both the steepest and the flattest shoreline land",
    fontsize=19,
    fontweight="bold",
    va="center",
)
fig.text(
    0.035,
    0.895,
    "Slope suitability, land within 2,000 ft of Flathead Lake, Montana (USGS 3DEP 10 m DEM)",
    fontsize=12.5,
    color=MUTED,
    va="center",
)
gs = GridSpec(
    1, 3, figure=fig, left=0.035, right=0.975, top=0.835, bottom=0.085, width_ratios=[1.3, 0.62, 1.45], wspace=0.07
)
ax = fig.add_subplot(gs[0])
draw(ax)
o.representative_point().plot(ax=ax, color="white", edgecolor=INK, markersize=9, lw=0.55, zorder=4)
ax.add_patch(Rectangle(ZOOM[:2], ZOOM[2] - ZOOM[0], ZOOM[3] - ZOOM[1], fill=False, ec=INK, lw=1.1, zorder=5))
ax.set_title("Whole study area", fontsize=11, loc="left", color=MUTED)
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
la = fig.add_axes([pos.x0 + 0.015, pos.y1 - 0.245, pos.width - 0.015, 0.245])
la.axis("off")
la.set_xlim(0, 1)
la.set_ylim(0, 1)
la.text(0, 0.98, "Slope score", fontsize=11, fontweight="bold", va="top")
la.text(1, 0.98, "Share of zone", fontsize=9, color=MUTED, va="top", ha="right")
for j, k in enumerate([5, 4, 3, 2, 1]):
    _, col, name, rng, note = CLASSES[k - 1]
    y = 0.79 - j * 0.15
    la.add_patch(Rectangle((0, y - 0.045), 0.05, 0.09, color=col, lw=0.4, ec="#AEB7BC"))
    la.text(0.075, y, name, fontsize=9.8, fontweight="bold", va="center")
    la.text(0.27, y, rng + (f"  ({note})" if note else ""), fontsize=9, color=MUTED, va="center")
    la.text(1, y, f"{share[k]:.0f}%", fontsize=9.5, va="center", ha="right")
la.scatter([0.025], [0.04], s=24, c="white", edgecolors=INK, linewidths=0.8, clip_on=False)
la.text(0.075, 0.04, "Orchard", fontsize=9.8, fontweight="bold", va="center")
la.text(0.27, 0.04, "Dot on full map, outline on close-up", fontsize=9, color=MUTED, va="center")

fig.text(
    pos.x0 + 0.015, pos.y0 + 0.45, "Share of land in each slope class", fontsize=11, fontweight="bold", va="center"
)
ba = fig.add_axes([pos.x0 + 0.085, pos.y0 + 0.135, pos.width - 0.1, 0.29])
series = [
    ("orchard land (each orchard equal)", "#0B5D50", "Orchard land"),
    ("all other zone land", "#8C979E", "Other zone land"),
    ("local land within 2 km of an orchard", "#C98716", "Land within 2 km"),
]
cls = list(cmp.index)
yy = np.arange(len(cls))[::-1]
h = 0.26
ba.axhspan(yy[1] - 0.45, yy[1] + 0.45, color="#EEF5F1", zorder=0)
for j, (col_name, colr, lab) in enumerate(series):
    v = cmp[col_name].to_numpy()
    ba.barh(yy + (1 - j) * h, v, height=h - 0.03, color=colr, label=lab, zorder=2)
    if j == 0:
        for yv, val in zip(yy, v):
            ba.text(val + 0.8, yv + h, f"{val:.0f}%", fontsize=7.8, va="center", color=INK)
ba.set_yticks(yy)
ba.set_yticklabels(cls, fontsize=8.6)
ba.text(
    -0.01,
    yy[1] - 0.5,
    "published ideal",
    fontsize=7.2,
    color="#0B5D50",
    ha="right",
    va="center",
    transform=ba.get_yaxis_transform(),
)
ba.set_xlim(0, 42)
ba.tick_params(axis="x", labelsize=8, colors=MUTED, length=2)
ba.tick_params(axis="y", length=0)
ba.xaxis.grid(True, color="#E3E7EA", lw=0.6, zorder=0)
ba.set_axisbelow(True)
for sp in ("top", "right", "left"):
    ba.spines[sp].set_visible(False)
ba.set_xlabel("% of land (percent slope classes)", fontsize=8.2, color=MUTED, labelpad=2)
ba.legend(loc="lower right", fontsize=8, frameon=False, handlelength=1, borderaxespad=0)

na = fig.add_axes([pos.x0 + 0.015, pos.y0, pos.width - 0.015, 0.085])
na.axis("off")
na.text(
    0,
    1,
    f"Slope score vs. orchards: AUC {a['all other zone land']:.2f} lake-wide, "
    f"{a['local land within 2 km of an orchard']:.2f} within 2 km "
    "(0.5 = chance).\nNot validated. 4–8% ideal and 10% machinery limit are published (UVM Extension);\n"
    "the flat-land penalty and the 25% zero point are assumptions.",
    fontsize=8.6,
    va="top",
    linespacing=1.3,
)
fig.text(
    0.035,
    0.038,
    "Slope: Horn method on 10 m DEM in UTM 11N, averaged to 30 m. Score: 1 at 4–8%, 0.75 at 0% and 10%, 0 at 25% and "
    "steeper. "
    "Sources: USGS 3DEP; USGS NHD.",
    fontsize=7.8,
    color=MUTED,
    va="center",
)
fig.text(0.035, 0.012, C.ORCHARD_CREDIT, fontsize=7.2, color=MUTED, va="center")
fig.savefig(OUT / "slope_suitability_map.png", dpi=200, facecolor="white")
print("wrote", OUT / "slope_suitability_map.png", {k: round(v, 1) for k, v in share.items()})
