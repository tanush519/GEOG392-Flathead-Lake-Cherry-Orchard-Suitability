"""
Step 17 - Download the USGS 3DEP 1/3 arc-second DEM for the study area (needs internet).

Source: USGS 3D Elevation Program (3DEP) seamless 1/3 arc-second DEM (~10 m), the "current"
1x1 degree tiles on the USGS National Map staged-products bucket. Elevations are bare-earth,
metres above NAVD88; horizontal CRS NAD83 geographic (EPSG:4269). Tiles are cloud-optimized
GeoTIFFs, so only the window around the study area is read (not the ~420 MB tiles).

The study area (lon -114.358 to -114.007, lat 47.687 to 48.095) needs tiles n48w115
(47-48 N) and n49w115 (48-49 N). A 0.015 degree margin (~1.1-1.7 km) is kept so slope can be
computed without edge effects and whole orchard polygons are covered.

Outputs (data/dem/): usgs_3dep_13as_flathead.tif (native CRS and resolution), SOURCE.txt
"""

import hashlib
import json
import urllib.request
from datetime import date

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.merge import merge

import config as C

DEM_DIR = C.DATA / "dem"
DEM = DEM_DIR / "usgs_3dep_13as_flathead.tif"
BASE = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/{t}/USGS_13_{t}.tif"
TILES = ["n48w115", "n49w115"]
MARGIN_DEG = 0.015


def head(url):
    """Return Last-Modified, ETag and Content-Length headers for a URL (HTTP HEAD)."""
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return {k: r.headers.get(k) for k in ("Last-Modified", "ETag", "Content-Length")}


def main():
    """Read the DEM window around the study area and orchards and save it with source details."""
    DEM_DIR.mkdir(parents=True, exist_ok=True)
    study = gpd.read_file(C.PROCESSED / "study_area.gpkg").to_crs("EPSG:4269")
    orch = gpd.read_file(C.ORCHARDS).to_crs("EPSG:4269")
    b = np.r_[
        np.minimum(study.total_bounds[:2], orch.total_bounds[:2]),
        np.maximum(study.total_bounds[2:], orch.total_bounds[2:]),
    ]
    bounds = (b[0] - MARGIN_DEG, b[1] - MARGIN_DEG, b[2] + MARGIN_DEG, b[3] + MARGIN_DEG)

    env = rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="4"
    )
    meta = []
    with env:
        srcs = [rasterio.open("/vsicurl/" + BASE.format(t=t)) for t in TILES]
        for t, s in zip(TILES, srcs):
            assert s.crs.to_epsg() == 4269, f"{t}: unexpected CRS {s.crs}"
            meta.append(
                {
                    "tile": t,
                    "url": BASE.format(t=t),
                    **head(BASE.format(t=t)),
                    "res_deg": s.res,
                    "nodata": s.nodata,
                    "dtype": s.dtypes[0],
                }
            )
        res = srcs[0].res
        arr, transform = merge(
            srcs, bounds=bounds, res=res, nodata=srcs[0].nodata, resampling=rasterio.enums.Resampling.nearest
        )
        nodata = srcs[0].nodata
        for s in srcs:
            s.close()

    prof = {
        "driver": "GTiff",
        "dtype": "float32",
        "count": 1,
        "height": arr.shape[1],
        "width": arr.shape[2],
        "crs": "EPSG:4269",
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
        "predictor": 3,
        "tiled": True,
        "blockxsize": 512,
        "blockysize": 512,
    }
    with rasterio.open(DEM, "w", **prof) as o:
        o.write(arr[0].astype("float32"), 1)
        o.update_tags(
            source="USGS 3DEP 1/3 arc-second seamless DEM (current tiles n48w115, n49w115)",
            vertical_units="metres",
            vertical_datum="NAVD88",
            horizontal_crs="NAD83 (EPSG:4269)",
        )
    v = arr[0][arr[0] != nodata]
    sha = hashlib.sha256(DEM.read_bytes()).hexdigest()
    info = {
        "downloaded": str(date.today()),
        "bounds_deg": bounds,
        "shape": arr.shape[1:],
        "missing_cells": int((arr[0] == nodata).sum()),
        "elev_min_m": float(v.min()),
        "elev_max_m": float(v.max()),
        "sha256": sha,
        "tiles": meta,
    }
    (DEM_DIR / "SOURCE.txt").write_text(
        "USGS 3D Elevation Program (3DEP), 1/3 arc-second (~10 m) seamless DEM, bare earth.\n"
        "Units: metres; vertical datum NAVD88; horizontal NAD83 geographic (EPSG:4269). Public domain (USGS).\n"
        "Accessed from the USGS National Map staged products bucket ('current' tiles), window read only.\n"
        "USGS reports ~0.82 m RMSE absolute vertical accuracy for this product in the conterminous US (2022 FAQ);\n"
        "local accuracy varies with source data, relief and land cover.\n\n"
        + json.dumps(info, indent=2, default=str)
        + "\n"
    )
    print(json.dumps(info, indent=2, default=str))


if __name__ == "__main__":
    main()
