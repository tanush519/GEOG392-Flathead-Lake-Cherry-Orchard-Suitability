"""
Step 18 - Elevation and slope on the analysis grid (offline once step 17 has run).

1. Reproject the 3DEP DEM (NAD83 geographic, metres NAVD88) to UTM 11N (EPSG:32611) at 10 m,
   bilinear (elevation is continuous). The 10 m grid shares its origin with the existing 30 m
   grid, so every 30 m cell holds exactly 3 x 3 10 m cells. A 990 m margin is kept around
   the 30 m grid so slope has no edge effects and whole orchard polygons are covered.
2. Slope with Horn's (1981) 3x3 method, the method used by ArcGIS and GDAL. Horizontal
   spacing and elevation are both in metres. Cells next to missing data are left NaN.
3. 30 m slope = mean of the nine 10 m slopes in each cell (keeps 10 m detail; resampling the
   DEM to 30 m first would flatten slopes). A 30 m-DEM slope is also saved for sensitivity.

Outputs (data/processed/): dem_10m_utm.tif, slope_deg_10m.tif, elev_m_30m.tif,
slope_deg_30m.tif (primary), slope_deg_30m_from30mdem.tif (sensitivity only)
"""

import numpy as np
import rasterio
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject

import config as C

DEM = C.DATA / "dem" / "usgs_3dep_13as_flathead.tif"
MARGIN_M = 990  # multiple of 30
FINE = 10


def horn_slope_deg(z, dx):
    """Slope in degrees by Horn's method; z in metres, dx cell size in metres. NaN-safe."""
    p = np.pad(z, 1, constant_values=np.nan)
    a, b, c = p[:-2, :-2], p[:-2, 1:-1], p[:-2, 2:]
    d, f = p[1:-1, :-2], p[1:-1, 2:]
    g, h, i = p[2:, :-2], p[2:, 1:-1], p[2:, 2:]
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * dx)
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * dx)
    return np.degrees(np.arctan(np.hypot(dzdx, dzdy)))


def block_mean(a, k):
    """Mean of each k x k block of a 2-D array (dimensions must be multiples of k)."""
    h, w = a.shape
    return a.reshape(h // k, k, w // k, k).mean(axis=(1, 3))


def main():
    """Reproject the DEM to 10 m UTM, compute slope, and write the 10 m and 30 m rasters."""
    with rasterio.open(C.PROCESSED / "grid_template.tif") as g:
        gp = g.profile
        gt = g.transform
        H, W = g.height, g.width
    assert abs(gt.a - C.CELL_SIZE_M) < 1e-9 and gt.e == -C.CELL_SIZE_M
    k = C.CELL_SIZE_M // FINE
    mc = MARGIN_M // C.CELL_SIZE_M  # margin in 30 m cells
    ft = Affine(FINE, 0, gt.c - MARGIN_M, 0, -FINE, gt.f + MARGIN_M)
    fh, fw = (H + 2 * mc) * k, (W + 2 * mc) * k

    dem = np.full((fh, fw), np.nan, dtype="float32")
    with rasterio.open(DEM) as s:
        reproject(
            rasterio.band(s, 1),
            dem,
            src_nodata=s.nodata,
            dst_nodata=np.nan,
            dst_transform=ft,
            dst_crs=C.ANALYSIS_CRS,
            resampling=Resampling.bilinear,
        )
    slope10 = horn_slope_deg(dem.astype("float64"), FINE).astype("float32")

    fprof = {
        **gp,
        "height": fh,
        "width": fw,
        "transform": ft,
        "dtype": "float32",
        "nodata": np.nan,
        "compress": "deflate",
        "predictor": 3,
        "tiled": True,
        "blockxsize": 512,
        "blockysize": 512,
    }
    with rasterio.open(C.PROCESSED / "dem_10m_utm.tif", "w", **fprof) as o:
        o.write(dem, 1)
        o.update_tags(units="metres NAVD88", source="USGS 3DEP 1/3 arc-second, bilinear to 10 m UTM 11N")
    with rasterio.open(C.PROCESSED / "slope_deg_10m.tif", "w", **fprof) as o:
        o.write(slope10, 1)
        o.update_tags(units="degrees", method="Horn 1981, 10 m")

    inner = (slice(mc * k, (mc + H) * k), slice(mc * k, (mc + W) * k))
    slope30 = block_mean(slope10[inner], k).astype("float32")
    elev30 = block_mean(dem[inner], k).astype("float32")
    dem30m = block_mean(dem, k)  # 30 m DEM incl. margin, for sensitivity
    slope30b = horn_slope_deg(dem30m, C.CELL_SIZE_M)[mc : mc + H, mc : mc + W].astype("float32")

    cprof = {**gp, "dtype": "float32", "nodata": np.nan, "compress": "deflate", "predictor": 3}
    for name, arr, tag in [
        ("elev_m_30m.tif", elev30, "metres NAVD88, mean of 10 m"),
        ("slope_deg_30m.tif", slope30, "degrees, mean of 10 m Horn slope (PRIMARY)"),
        ("slope_deg_30m_from30mdem.tif", slope30b, "degrees, Horn slope of 30 m mean DEM (sensitivity)"),
    ]:
        with rasterio.open(C.PROCESSED / name, "w", **cprof) as o:
            o.write(arr, 1)
            o.update_tags(units=tag)

    with rasterio.open(C.PROCESSED / "grid_template.tif") as g:
        z = g.read(1) == 1
    print(f"10 m grid {fh} x {fw}; study cells {z.sum():,}; slope missing in study: {int(np.isnan(slope30[z]).sum())}")
    print(
        f"study slope deg: mean {np.nanmean(slope30[z]):.2f}, median {np.nanmedian(slope30[z]):.2f}, "
        f"p95 {np.nanpercentile(slope30[z], 95):.2f}, max {np.nanmax(slope30[z]):.2f}"
    )
    print(f"30 m-DEM slope mean {np.nanmean(slope30b[z]):.2f} (expected lower: coarser DEM smooths relief)")


if __name__ == "__main__":
    main()
