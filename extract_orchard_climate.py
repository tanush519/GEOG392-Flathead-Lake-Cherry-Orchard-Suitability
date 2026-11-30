"""
Extract PRISM 1991-2020 climate normals at each cherry orchard.

Steps
1. Load orchard polygons (EPSG:3857, Web Mercator) and repair invalid geometry.
2. Compute true area in hectares using a UTM projection (Web Mercator inflates area).
3. Reproject orchards to the raster CRS (EPSG:4269, NAD83 lat/lon).
4. Take one representative point per orchard (guaranteed to fall inside the polygon).
5. Sample annual precipitation (mm) and mean daily minimum temperature (degC) at
   each point; convert NoData (-9999) to NaN.
6. Save a CSV, a GeoPackage, and a quick-look map.

Run with the geog392 conda env:
    conda activate geog392
    python extract_orchard_climate.py
"""

from datetime import date
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)

ORCHARDS = DATA / "cherry_orchards" / "cherry_orchards.shp"
RASTERS = {
    "ppt_mm": DATA / "prism_ppt_us_30s_2020_avg_30y" / "prism_ppt_us_30s_2020_avg_30y.tif",
    "tmin_c": DATA / "prism_tmin_us_30s_2020_avg_30y" / "prism_tmin_us_30s_2020_avg_30y.tif",
}

# 1. Load and clean orchards
orchards = gpd.read_file(ORCHARDS)
print(f"Loaded {len(orchards)} orchards, CRS = {orchards.crs}")
n_invalid = (~orchards.is_valid).sum()
orchards["geometry"] = orchards.geometry.make_valid()
print(f"Repaired {n_invalid} invalid geometries")
orchards.insert(0, "orchard_id", range(1, len(orchards) + 1))

# 2. True area (hectares) in UTM
utm = orchards.estimate_utm_crs()
orchards["area_ha"] = orchards.to_crs(utm).area / 10_000

# 3. Reproject to the raster CRS (both rasters share EPSG:4269)
with rasterio.open(RASTERS["ppt_mm"]) as src:
    raster_crs = src.crs
orchards_ll = orchards.to_crs(raster_crs)

# 4. Representative point (always inside the polygon, unlike a centroid)
points = orchards_ll.copy()
points["geometry"] = orchards_ll.geometry.representative_point()
points["lon"] = points.geometry.x
points["lat"] = points.geometry.y
coords = list(zip(points["lon"], points["lat"]))

# 5. Sample each raster
for col, path in RASTERS.items():
    with rasterio.open(path) as src:
        assert src.crs == raster_crs, f"{path.name} CRS differs"
        vals = np.array([v[0] for v in src.sample(coords)], dtype="float64")
        vals[vals == src.nodata] = np.nan
    points[col] = vals
    print(f"{col}: {np.isfinite(vals).sum()}/{len(vals)} valid samples")

# 6. Save outputs
cols = ["orchard_id", "lon", "lat", "area_ha", "ppt_mm", "tmin_c"]
points[cols].round({"lon": 5, "lat": 5, "area_ha": 2, "ppt_mm": 1, "tmin_c": 2}).to_csv(
    OUT / "orchard_climate.csv", index=False
)
orchards_ll.merge(points[["orchard_id", "ppt_mm", "tmin_c"]], on="orchard_id").to_file(
    OUT / "orchard_climate.gpkg", driver="GPKG"
)

print("\nSummary across orchards:")
print(points[["area_ha", "ppt_mm", "tmin_c"]].describe().round(2).to_string())

fig, axes = plt.subplots(1, 2, figsize=(11, 6), sharey=True)
for ax, (col, label, cmap) in zip(
    axes,
    [("ppt_mm", "Annual precipitation (mm)", "Blues"), ("tmin_c", "Mean daily min. temperature (°C)", "coolwarm")],
):
    points.plot(
        ax=ax,
        column=col,
        cmap=cmap,
        legend=True,
        markersize=35,
        edgecolor="k",
        linewidth=0.4,
        legend_kwds={"label": label, "shrink": 0.7},
    )
    ax.set_title(label)
    ax.set_xlabel("Longitude")
    ax.tick_params(axis="x", labelrotation=45)
axes[0].set_ylabel("Latitude")
fig.suptitle("PRISM 1991–2020 normals at cherry orchards")
fig.tight_layout(rect=(0, 0.04, 1, 1))
today = date.today()
fig.text(
    0.01,
    0.01,
    f"Climate data: Copyright \u00a9{today.year}, PRISM Group, Oregon State University, "
    f"https://prism.oregonstate.edu, map created {today.day} {today:%b %Y}.",
    fontsize=7,
    color="#555555",
)
fig.savefig(OUT / "orchard_climate_map.png", dpi=150)
print(f"\nWrote outputs to {OUT}")
