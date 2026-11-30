"""
Step 7 - Retrieve SSURGO attribute tables for the study-area map units.

USDA Soil Data Access was unavailable (HTTP 502), so attributes come from the
same gNATSGO July 2020 release as the map-unit raster (Microsoft Planetary
Computer, CC0):

  * legend, mapunit, muaggatt, component: national parquet tables (needs pyarrow)
  * chorizon, sacatalog: the parquet copy of chorizon is EMPTY for Montana
    (0 rows), so these two come from the official Montana file geodatabase
    gNATSGO_MT.zip. The two huge tables and index files in the 692 MB zip are
    skipped using HTTP range requests; the temporary copy is deleted afterwards.

Outputs (data/soils/): soil_legend.csv, soil_mapunit.csv, soil_muaggatt.csv,
soil_component.csv, soil_chorizon.csv, soil_sacatalog.csv, each limited to the
map units in mukeys_in_study_area.txt.
"""

import io
import json
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pyogrio

import config as C

SOILS = C.DATA / "soils"
TABLES = SOILS / "gnatsgo_tables"
TABLES.mkdir(parents=True, exist_ok=True)
BLOB = "https://soils.blob.core.windows.net/gnatsgo/july2020"
TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/gnatsgo-tables"


class RangeFile(io.RawIOBase):
    """Read-only, seekable view of a remote file using HTTP Range requests."""

    def __init__(self, url):
        """Open a remote file and find its size with a one-byte Range request."""
        self.url, self.pos = url, 0
        req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Range"].split("/")[-1])

    def seekable(self):
        """The remote file supports seeking."""
        return True

    def readable(self):
        """The remote file supports reading."""
        return True

    def tell(self):
        """Return the current read position in bytes."""
        return self.pos

    def seek(self, off, whence=0):
        """Move the read position (whence: 0 start, 1 current, 2 end) and return it."""
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def readinto(self, b):
        """Fill buffer `b` with bytes from the current position using an HTTP Range request."""
        if self.pos >= self.size or len(b) == 0:
            return 0
        end = min(self.pos + len(b), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        b[: len(data)] = data
        self.pos += len(data)
        return len(data)


def extract_gdb_tables(token, workdir):
    """Copy the geodatabase out of the remote zip, skipping its two huge tables
    (the raster and cointerp) and all optional index files."""
    gdb = workdir / "gNATSGO_MT.gdb"
    gdb.mkdir()
    url = f"{BLOB}/gnatsgo-by-state/gNATSGO_MT.zip?{token}"
    raw = io.BufferedReader(RangeFile(url), buffer_size=8 * 1024 * 1024)
    with zipfile.ZipFile(raw) as z:
        keep = [
            i
            for i in z.infolist()
            if ".gdb/" in i.filename
            and not i.is_dir()
            and not i.filename.endswith((".atx", ".spx"))
            and "/a00000059." not in i.filename
            and "/a00000020." not in i.filename
        ]
        print(
            f"  extracting {len(keep)} files, {sum(i.compress_size for i in keep) / 1e6:.0f} MB compressed", flush=True
        )
        for i in keep:
            with z.open(i) as src, open(gdb / i.filename.rsplit("/", 1)[-1], "wb") as dst:
                shutil.copyfileobj(src, dst)
    return gdb


def main():
    """Download gNATSGO tables, keep rows for study-area map units, and save them as CSV."""
    keys = set(np.loadtxt(SOILS / "mukeys_in_study_area.txt", dtype=np.int64).tolist())
    token = json.load(urllib.request.urlopen(TOKEN_URL, timeout=30))["token"]

    for t in ["legend", "mapunit", "muaggatt", "component"]:
        f = TABLES / f"{t}.parquet"
        if not f.exists():
            urllib.request.urlretrieve(f"{BLOB}/parquet/{t}.parquet/part.0.parquet?{token}", f)

    mapunit = pq.read_table(
        TABLES / "mapunit.parquet", columns=["mukey", "musym", "muname", "mukind", "lkey"]
    ).to_pandas()
    mapunit = mapunit[mapunit.mukey.isin(keys)]
    legend = pq.read_table(
        TABLES / "legend.parquet", columns=["lkey", "areasymbol", "areaname", "areatypename", "projectscale"]
    ).to_pandas()
    legend = legend[legend.lkey.isin(mapunit.lkey)]
    mua = pq.read_table(
        TABLES / "muaggatt.parquet",
        columns=["mukey", "muname", "drclassdcd", "drclasswettest", "hydgrpdcd", "flodfreqdcd", "slopegradwta"],
    ).to_pandas()
    mua = mua[mua.mukey.isin(keys)]
    comp = pq.read_table(
        TABLES / "component.parquet",
        columns=[
            "mukey",
            "cokey",
            "compname",
            "compkind",
            "comppct_r",
            "majcompflag",
            "drainagecl",
            "slope_r",
            "taxreaction",
        ],
    ).to_pandas()
    comp = comp[comp.mukey.isin(keys)]

    with tempfile.TemporaryDirectory(dir=TABLES) as tmp:
        gdb = extract_gdb_tables(token, Path(tmp))
        hz = pyogrio.read_dataframe(
            gdb,
            layer="chorizon",
            read_geometry=False,
            columns=["cokey", "chkey", "hzname", "hzdept_r", "hzdepb_r", "ph1to1h2o_r"],
        )
        sac = pyogrio.read_dataframe(
            gdb, layer="sacatalog", read_geometry=False, columns=["areasymbol", "areaname", "saverest", "saversion"]
        )
    # cokey is text in this release (some are "mukey:cokey"), so match as strings
    hz["cokey"] = hz.cokey.astype(str)
    comp["cokey"] = comp.cokey.astype(str)
    hz = hz[hz.cokey.isin(comp.cokey)]
    sac = sac[sac.areasymbol.isin(legend.areasymbol)]

    for name, df in [
        ("legend", legend),
        ("mapunit", mapunit),
        ("muaggatt", mua),
        ("component", comp),
        ("chorizon", hz),
        ("sacatalog", sac),
    ]:
        df.to_csv(SOILS / f"soil_{name}.csv", index=False)
        print(f"soil_{name}.csv: {len(df):,} rows")


if __name__ == "__main__":
    main()
