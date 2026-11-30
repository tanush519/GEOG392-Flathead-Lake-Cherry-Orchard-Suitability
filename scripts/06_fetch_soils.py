"""
Step 6 - Obtain SSURGO soils for the study area.

Spatial part (map units)
  USDA-NRCS gNATSGO, July 2020 release, 10 m map-unit-key (mukey) raster in
  USGS Albers (ESRI:102039),
  distributed on Microsoft Planetary Computer (collection "gnatsgo-rasters",
  licence CC0). gNATSGO uses SSURGO wherever SSURGO exists; STATSGO2 only
  fills gaps. The tiles are read as windows over the study area (no full
  tile download), mosaicked, and resampled 10 m -> 30 m onto the analysis
  grid with MODE (majority of the ~9 source cells): mukey is categorical, so
  values are never averaged, and mode keeps the dominant unit rather than
  whichever pixel happens to sit at the cell centre.

Attribute part (drainage, pH) - fetch_tables()
  Queried from USDA-NRCS Soil Data Access (SDA) for exactly the mukeys
  present, returned as JSON (no extra libraries needed):
    muaggatt : drclassdcd (drainage class, dominant condition),
               drclasswettest, hydgrpdcd, muname
    legend   : areasymbol / areaname / survey version -> SSURGO vs STATSGO check
    component: cokey, compname, comppct_r, majcompflag
    chorizon : hzdept_r, hzdepb_r, ph1to1h2o_r (pH 1:1 water)

Outputs
  data/soils/gnatsgo_mukey_native.tif   window mosaic, native EPSG:5070
  data/soils/SOURCE.txt                 provenance
  data/processed/soil_mukey_30m.tif     on the analysis grid
  data/soils/sda_*.csv                  attribute tables (when SDA is reachable)
"""

import json
import sys
import urllib.request

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds

import config as C

SOILS = C.DATA / "soils"
SOILS.mkdir(parents=True, exist_ok=True)
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
SDA = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"


def _json(url, payload=None, timeout=120):
    """GET (or POST a JSON payload to) a URL and return the decoded JSON response."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fetch_mukey_raster():
    """Read the gNATSGO map-unit key raster for the study area and align it to the 30 m grid."""
    with rasterio.open(C.PROCESSED / "grid_template.tif") as g:
        grid = g.profile
        gmask = g.read(1)
        gb = g.bounds
    bbox = transform_bounds(grid["crs"], "EPSG:4326", *gb)
    items = _json(f"{STAC}/search", {"collections": ["gnatsgo-rasters"], "bbox": list(bbox), "limit": 20})["features"]
    token = _json(f"{STAC.replace('/stac/v1', '')}/sas/v1/token/gnatsgo-rasters")["token"]
    print(f"{len(items)} gNATSGO tiles intersect the study area")

    srcs, meta = [], []
    for it in items:
        href = it["assets"]["mukey"]["href"]
        ds = rasterio.open(f"/vsicurl/{href}?{token}")
        w, s, e, n = transform_bounds(grid["crs"], ds.crs, *gb)
        win = (
            from_bounds(w - 90, s - 90, e + 90, n + 90, ds.transform)
            .intersection(rasterio.windows.Window(0, 0, ds.width, ds.height))
            .round_offsets()
            .round_lengths()
        )
        arr = ds.read(1, window=win)
        mem = rasterio.MemoryFile()
        prof = ds.profile.copy()
        prof.update(width=win.width, height=win.height, transform=ds.window_transform(win), driver="GTiff")
        with mem.open(**prof) as m:
            m.write(arr, 1)
        srcs.append(mem.open())
        meta.append((it["id"], href.split("?")[0], ds.crs.to_string(), ds.res, ds.nodata, ds.dtypes[0]))
        ds.close()
    mosaic, mtr = merge(srcs, method="first")
    nod = meta[0][4]
    prof = srcs[0].profile.copy()
    prof.update(width=mosaic.shape[2], height=mosaic.shape[1], transform=mtr, compress="deflate")
    with rasterio.open(SOILS / "gnatsgo_mukey_native.tif", "w", **prof) as o:
        o.write(mosaic)

    dst = np.full((grid["height"], grid["width"]), 0, dtype="int32")
    reproject(
        mosaic[0].astype("int32"),
        dst,
        src_transform=mtr,
        src_crs=prof["crs"],
        src_nodata=nod,
        dst_transform=grid["transform"],
        dst_crs=grid["crs"],
        dst_nodata=0,
        resampling=Resampling.mode,
    )
    dst[gmask == 0] = 0
    out = grid.copy()
    out.update(dtype="int32", nodata=0, compress="deflate")
    with rasterio.open(C.PROCESSED / "soil_mukey_30m.tif", "w", **out) as o:
        o.write(dst, 1)
        o.update_tags(source="gNATSGO July 2020 (Planetary Computer)", resampling="mode 10m->30m")

    (SOILS / "SOURCE.txt").write_text(
        "gNATSGO (USDA-NRCS, July 2020 release) 10 m mukey raster, ESRI:102039\n"
        "Distributor: Microsoft Planetary Computer, STAC collection 'gnatsgo-rasters' (CC0-1.0)\n"
        f"Retrieved: windows over the study area, via {STAC}\n"
        "Tiles:\n"
        + "".join(f"  {m[0]}  {m[1]}  crs={m[2]} res={m[3]} nodata={m[4]} dtype={m[5]}\n" for m in meta)
        + "Why this source: USDA Soil Data Access and Web Soil Survey returned HTTP 502/504 on 2026-11-17.\n"
        "gNATSGO = SSURGO where SSURGO exists, STATSGO2 only where SSURGO is missing (see sda_legend.csv).\n"
    )
    inside = dst[gmask == 1]
    print(
        f"mukey raster: {inside.size:,} study cells, {np.count_nonzero(inside):,} with a map unit, "
        f"{len(np.unique(inside[inside > 0]))} distinct mukeys"
    )
    return np.unique(inside[inside > 0])


def sda(query):
    """Run a query on USDA Soil Data Access; return (column names, rows)."""
    r = _json(SDA, {"format": "JSON+COLUMNNAME", "query": query}, timeout=180)
    rows = r.get("Table", [])
    return rows[0], rows[1:]


def fetch_tables(mukeys):
    """Download legend, map-unit, component and horizon tables for the given map-unit keys from SDA."""
    import pandas as pd

    keys = ",".join(str(int(k)) for k in mukeys)
    queries = {
        "legend": f"SELECT DISTINCT mu.mukey, l.areasymbol, l.areaname, sa.saverest FROM mapunit mu "
        f"JOIN legend l ON l.lkey = mu.lkey JOIN sacatalog sa ON sa.areasymbol = l.areasymbol "
        f"WHERE mu.mukey IN ({keys})",
        "muaggatt": "SELECT mukey, muname, drclassdcd, drclasswettest, hydgrpdcd FROM muaggatt WHERE mukey IN "
        f"({keys})",
        "component": "SELECT mukey, cokey, compname, comppct_r, majcompflag, compkind FROM component WHERE mukey IN "
        f"({keys})",
        "chorizon": f"SELECT c.mukey, h.cokey, h.hzname, h.hzdept_r, h.hzdepb_r, h.ph1to1h2o_r FROM chorizon h "
        f"JOIN component c ON c.cokey = h.cokey WHERE c.mukey IN ({keys})",
    }
    for name, q in queries.items():
        cols, rows = sda(q)
        pd.DataFrame(rows, columns=cols).to_csv(SOILS / f"sda_{name}.csv", index=False)
        print(f"sda_{name}.csv: {len(rows)} rows")


if __name__ == "__main__":
    mukeys = fetch_mukey_raster()
    np.savetxt(SOILS / "mukeys_in_study_area.txt", mukeys, fmt="%d")
    try:
        fetch_tables(mukeys)
    except Exception as e:  # SDA outage: keep the raster, report clearly, fail loudly
        sys.exit(f"Soil Data Access unavailable ({e}); attribute tables NOT fetched. Re-run this step later.")
