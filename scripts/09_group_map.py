"""
Step 9 - Slide-ready soil screen map (16:9).

Shows the soil screen (drainage + pH classes) in the 2,000-ft shoreline
zone with the known orchards. It is a screening of published criteria, not a
weighted suitability model; no weights are applied.

Output: outputs/group_map/soil_screen_map.png
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Rectangle
from rasterio.features import rasterize
from rasterio.plot import plotting_extent

import config as C

SOIL_OUT = C.ROOT / "outputs" / "soils"
OUT = C.ROOT / "outputs" / "group_map"
OUT.mkdir(parents=True, exist_ok=True)

COLORS = {1: "#0B6E5F", 2: "#74B9A0", 3: "#E0A030", 4: "#B8352B", 5: "#C9C9C9"}
INK, MUTED, LAKE = "#1F2A30", "#5C6870", "#E9EEF1"
SHORT = {1: "Best match", 2: "Workable", 3: "Limited", 4: "Poorly drained", 5: "Not rated"}
LONG = {
    1: "Well drained and pH 6.0–7.0",
    2: "Adequate drainage, pH outside 6.0–7.0",
    3: "Marginal drainage or pH",
    4: "Poorly or very poorly drained",
    5: "Water, fill or no data",
}
ZOOM = (719600, 5300600, 723900, 5312400)  # east-shore orchard cluster (UTM 11N, m)

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.edgecolor": "#AEB7BC"})

with rasterio.open(SOIL_OUT / "soil_screen_class.tif") as s:
    cls = s.read(1)
    extent = plotting_extent(s)
cmp_df = pd.read_csv(SOIL_OUT / "soil_orchard_comparison.csv").set_index("class")
lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)
o = gpd.read_file(C.ORCHARDS)
o["geometry"] = o.geometry.make_valid()
o = o.to_crs(C.ANALYSIS_CRS)

# Class shares for non-orchard land inside the east-shore close-up window
with rasterio.open(SOIL_OUT / "soil_screen_class.tif") as s:
    tr = s.transform
orch_mask = rasterize(o.geometry, out_shape=cls.shape, transform=tr, fill=0, default_value=1, dtype="uint8")
X, Y = np.meshgrid(tr.c + (np.arange(cls.shape[1]) + 0.5) * tr.a, tr.f + (np.arange(cls.shape[0]) + 0.5) * tr.e)
near = (cls > 0) & (orch_mask == 0) & (X >= ZOOM[0]) & (X <= ZOOM[2]) & (Y >= ZOOM[1]) & (Y <= ZOOM[3])
cmp_df["east_shore_pct"] = [float((cls[near] == k).mean() * 100) for k in cmp_df.index]
EAST_BEST = cmp_df.loc[1, "east_shore_pct"]

cmap = ListedColormap([COLORS[k] for k in range(1, 6)])
norm = BoundaryNorm(np.arange(0.5, 6), cmap.N)
shown = np.ma.masked_equal(cls, 0)


def draw(ax, bounds=None):
    """Draw the lake and classified raster on an axis; zoom to (xmin, ymin, xmax, ymax) if given."""
    lake.plot(ax=ax, color=LAKE, edgecolor="#9AA7AE", lw=0.35, zorder=1)
    ax.imshow(shown, extent=extent, cmap=cmap, norm=norm, interpolation="nearest", zorder=2)
    if bounds:
        ax.set_xlim(bounds[0], bounds[2])
        ax.set_ylim(bounds[1], bounds[3])
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_aspect("equal")


def scalebar(ax, km, x=0.07, y=0.04):
    """Draw a scale bar of `km` kilometres in the lower-left corner of a map axis."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    sx, sy = x0 + x * (x1 - x0), y0 + y * (y1 - y0)
    ax.plot([sx, sx + km * 1000], [sy, sy], color=INK, lw=2.2, solid_capstyle="butt", zorder=6)
    ax.text(sx + km * 500, sy + 0.012 * (y1 - y0), f"{km} km", ha="center", va="bottom", fontsize=8.5, zorder=6)


fig = plt.figure(figsize=(13.33, 7.5), dpi=200, facecolor="white")
fig.text(
    0.035,
    0.945,
    "Orchards sit mostly on the best-matching soils, as does much of the east shore",
    fontsize=19,
    fontweight="bold",
    va="center",
)
fig.text(
    0.035,
    0.895,
    "Soil screen of land within 2,000 ft of Flathead Lake, Montana",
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
scalebar(az, 1, x=0.08)

for panel in (ax, az):  # plotting helpers add CRS axis labels; a map does not need them
    panel.set_xlabel("")
    panel.set_ylabel("")

# Right panel: legend, comparison, reading notes
pos = gs[2].get_position(fig)
la = fig.add_axes([pos.x0 + 0.015, pos.y1 - 0.265, pos.width - 0.015, 0.265])
la.axis("off")
la.set_xlim(0, 1)
la.set_ylim(0, 1)
la.text(0, 0.97, "Soil screen class", fontsize=11, fontweight="bold", va="top")
for i, k in enumerate(range(1, 6)):
    y = 0.80 - i * 0.15
    la.add_patch(Rectangle((0, y - 0.045), 0.05, 0.09, color=COLORS[k], lw=0))
    la.text(0.075, y, SHORT[k], fontsize=10, fontweight="bold", va="center")
    la.text(0.335, y, LONG[k], fontsize=9.1, color=MUTED, va="center")
la.scatter([0.025], [0.05], s=26, c="white", edgecolors=INK, linewidths=0.8)
la.text(0.075, 0.05, "Orchard", fontsize=10, fontweight="bold", va="center")
la.text(0.335, 0.05, "Dot on full map, outline on close-up", fontsize=9.1, color=MUTED, va="center")

ba = fig.add_axes([pos.x0 + 0.015, pos.y0 + 0.165, pos.width - 0.015, 0.245])
ba.text(0, 1.10, "Share of land in each class", transform=ba.transAxes, fontsize=11, fontweight="bold", va="bottom")
rows = [
    ("orchard_area_pct", "Orchard land inside the zone", 2),
    ("east_shore_pct", "Other land in the east-shore close-up", 1),
    ("other_shoreline_pct", "All other land in the zone", 0),
]
for col, label, y in rows:
    left = 0
    ba.text(0, y + 0.31, label, fontsize=9.8, va="bottom", color=INK)
    for k in range(1, 6):
        v = cmp_df.loc[k, col]
        ba.barh(y, max(v - 0.35, 0.05), left=left, height=0.42, color=COLORS[k], lw=0)
        if v >= 5:
            ba.text(
                left + v / 2,
                y,
                f"{v:.0f}%",
                ha="center",
                va="center",
                fontsize=9.5,
                fontweight="bold",
                color="white" if k in (1, 4) else INK,
            )
        left += v
ba.set_xlim(0, 100)
ba.set_ylim(-0.3, 2.68)
ba.axis("off")

na = fig.add_axes([pos.x0 + 0.015, pos.y0, pos.width - 0.015, 0.15])
na.axis("off")
notes = [
    f"Nearby east-shore land is similar ({EAST_BEST:.0f}% Best match), so soils fit\nthe area but do not single out "
    "the orchard parcels.",
    "The lake-wide gap narrows to 78% vs 61% if the pH limit is 7.5.",
    "Climate passes everywhere in the zone, so it cannot rank sites.\nThis map screens soil only; the weighted model "
    "is the four-factor map.",
]
yy = 0.98
for n in notes:
    na.text(0, yy, n, fontsize=9.2, color=INK, va="top", linespacing=1.3)
    yy -= 0.37 if "\n" in n else 0.22

fig.text(
    0.035,
    0.038,
    "Sources: USDA-NRCS gNATSGO/SSURGO (July 2020), drainage class and 0–50 cm pH; USGS NHD shoreline. "
    "Criteria: OSU Extension PNW 642; Univ. of Kentucky; MSU Extension EB0222. "
    "UTM zone 11N.",
    fontsize=7.8,
    color=MUTED,
    va="center",
)
fig.text(0.035, 0.012, C.ORCHARD_CREDIT, fontsize=7.2, color=MUTED, va="center")
fig.savefig(OUT / "soil_screen_map.png", dpi=200, facecolor="white")
print("wrote", OUT / "soil_screen_map.png")
