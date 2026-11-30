"""
Step 2 - Align PRISM climate normals to the study-area grid.

Resampling decision: NEAREST NEIGHBOUR.
PRISM is ~800 m data. Bilinear/cubic resampling onto a 30 m grid would draw a
smooth surface that looks like 30 m detail but contains no new information.
Nearest neighbour keeps each 30 m cell equal to the PRISM cell it falls in, so
the ~800 m blocks stay visible and honest.

We also write prism_cell_id.tif: for every 30 m cell, the ID of the native PRISM
cell it came from. Statistics can then be done per native cell (n = real number
of independent climate values) instead of per 30 m pixel.

Outputs (data/processed/): prism_ppt_mm_30m.tif, prism_tmin_c_30m.tif,
prism_cell_id.tif   (all on grid_template.tif's exact grid)
"""

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds

import config as C

NODATA = -9999.0

with rasterio.open(C.PROCESSED / "grid_template.tif") as g:
    grid = g.profile
    gmask = g.read(1)
    gbounds = g.bounds


def native_window(src):
    """Native PRISM window covering the grid (plus a 2-cell margin)."""
    w, s, e, n = transform_bounds(grid["crs"], src.crs, *gbounds)
    m = 2 * src.res[0]
    return from_bounds(w - m, s - m, e + m, n + m, src.transform).round_offsets().round_lengths()


out_profile = grid.copy()
out_profile.update(dtype="float32", nodata=NODATA, compress="deflate")

for name, path in C.PRISM.items():
    with rasterio.open(path) as src:
        win = native_window(src)
        arr = src.read(1, window=win)
        dst = np.full((grid["height"], grid["width"]), NODATA, dtype="float32")
        reproject(
            arr,
            dst,
            src_transform=src.window_transform(win),
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=grid["transform"],
            dst_crs=grid["crs"],
            dst_nodata=NODATA,
            resampling=Resampling.nearest,
        )
    dst[gmask == 0] = NODATA
    with rasterio.open(C.PROCESSED / f"prism_{name}_30m.tif", "w", **out_profile) as o:
        o.write(dst, 1)
        o.update_tags(source=path.name, resampling="nearest", native_res_deg=str(src.res))
    v = dst[dst != NODATA]
    print(f"{name}: {v.size:,} valid 30 m cells, range {v.min():.2f} to {v.max():.2f}")

# Native-cell ID layer (uses the precipitation raster's grid; tmin shares it - checked below)
with rasterio.open(C.PRISM["ppt_mm"]) as src, rasterio.open(C.PRISM["tmin_c"]) as src2:
    # The two PRISM headers differ by ~2e-7 deg (~3 cm) from float rounding; anything
    # below 1e-6 deg (~0.1 m) is far smaller than an 800 m cell, so the grids are the same.
    offset = max(abs(a - b) for a, b in zip(src.transform[:6], src2.transform[:6]))
    print(f"Max ppt/tmin geotransform difference: {offset:.2e} deg")
    assert offset < 1e-6 and src.crs == src2.crs and src.shape == src2.shape, "PRISM ppt and tmin grids differ"
    win = native_window(src)
    rows, cols = np.mgrid[0 : win.height, 0 : win.width]
    ids = ((rows + win.row_off) * src.width + (cols + win.col_off)).astype("int32")
    idgrid = np.full((grid["height"], grid["width"]), -1, dtype="int32")
    reproject(
        ids,
        idgrid,
        src_transform=src.window_transform(win),
        src_crs=src.crs,
        dst_transform=grid["transform"],
        dst_crs=grid["crs"],
        dst_nodata=-1,
        resampling=Resampling.nearest,
    )
idgrid[gmask == 0] = -1
id_profile = grid.copy()
id_profile.update(dtype="int32", nodata=-1, compress="deflate")
with rasterio.open(C.PROCESSED / "prism_cell_id.tif", "w", **id_profile) as o:
    o.write(idgrid, 1)
print(f"Native PRISM cells inside study area: {len(np.unique(idgrid[idgrid >= 0])):,}")
