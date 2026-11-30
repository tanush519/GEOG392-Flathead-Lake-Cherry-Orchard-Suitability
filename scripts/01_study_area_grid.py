"""
Step 1 - Study area and reference raster grid.

The study area is the LAND within 2,000 ft of the Flathead Lake shoreline (USGS NHD,
config.SHORELINE): buffer(lake, 609.6 m) minus the lake, computed in UTM 11N meters
(never in degrees). Land within 2,000 ft of island shorelines is included.

Outputs (data/processed/):
  study_area.gpkg   - study-area polygon with a 'status' field
  grid_template.tif - 30 m UTM 11N grid; 1 = inside study area, 0 = outside
"""

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin

import config as C

C.ensure_dirs()

lake = gpd.read_file(C.SHORELINE).to_crs(C.ANALYSIS_CRS)
lake = lake.dissolve().geometry.make_valid().iloc[0]
study = lake.buffer(C.BUFFER_M).difference(lake)
status = f"final: land within {C.BUFFER_FT} ft of shoreline ({C.SHORELINE.name})"

study_gdf = gpd.GeoDataFrame({"status": [status], "area_km2": [study.area / 1e6]}, geometry=[study], crs=C.ANALYSIS_CRS)
study_gdf.to_file(C.PROCESSED / "study_area.gpkg", driver="GPKG")

# Snap the grid to whole multiples of the cell size so the PRISM, soil and slope
# layers are aligned to exactly the same cell edges.
cs = C.CELL_SIZE_M
minx, miny, maxx, maxy = study.bounds
minx, miny = np.floor(minx / cs) * cs, np.floor(miny / cs) * cs
maxx, maxy = np.ceil(maxx / cs) * cs, np.ceil(maxy / cs) * cs
width, height = int((maxx - minx) / cs), int((maxy - miny) / cs)
transform = from_origin(minx, maxy, cs, cs)

mask = rasterize([(study, 1)], out_shape=(height, width), transform=transform, fill=0, dtype="uint8", all_touched=False)

profile = dict(
    driver="GTiff",
    width=width,
    height=height,
    count=1,
    dtype="uint8",
    crs=C.ANALYSIS_CRS,
    transform=transform,
    nodata=None,
    compress="deflate",
)
with rasterio.open(C.PROCESSED / "grid_template.tif", "w", **profile) as dst:
    dst.write(mask, 1)
    dst.update_tags(status=status, cell_size_m=cs)

print("Study area:", status)
print(f"  area = {study.area / 1e6:.1f} km2")
print(f"Grid: {width} x {height} cells at {cs} m, CRS {C.ANALYSIS_CRS}")
print(f"  origin (UL) = ({minx:.0f}, {maxy:.0f}); cells inside study area = {int(mask.sum()):,}")
