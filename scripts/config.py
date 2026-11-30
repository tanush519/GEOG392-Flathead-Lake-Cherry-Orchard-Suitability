"""
Shared settings for the Flathead Lake cherry suitability workflow.

Every path, CRS, threshold and weight used by the pipeline lives here, so the
methodological choices are visible in one place and easy to change.
Run the whole pipeline with:  python scripts/run_all.py   (geog392 env)
"""

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PROCESSED = DATA / "processed"  # intermediate datasets (rebuildable)
OUT = ROOT / "outputs" / "suitability"  # final maps / tables for this workflow
DOCS = ROOT / "docs"

ORCHARDS = DATA / "cherry_orchards" / "cherry_orchards.shp"
PRISM = {
    "ppt_mm": DATA / "prism_ppt_us_30s_2020_avg_30y" / "prism_ppt_us_30s_2020_avg_30y.tif",
    "tmin_c": DATA / "prism_tmin_us_30s_2020_avg_30y" / "prism_tmin_us_30s_2020_avg_30y.tif",
}

# ---------------------------------------------------------------- study area
# Analysis CRS: WGS 84 / UTM zone 11N (meters), the UTM zone covering Flathead Lake.
ANALYSIS_CRS = "EPSG:32611"
CELL_SIZE_M = 30  # analysis grid; PRISM (~800 m) is NOT made more precise by this

# Shoreline input: Flathead Lake's polygon, from which the 2,000-ft land-side buffer is built.
# USGS NHD Waterbody (high resolution), GNIS "Flathead Lake", Permanent_Identifier
# 60787405, FCode 39004 (perennial lake), downloaded 2026-11-17 from
# hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/12 (EPSG:4269).
SHORELINE = DATA / "shoreline" / "flathead_lake_nhd.geojson"
BUFFER_FT = 2000
BUFFER_M = BUFFER_FT * 0.3048  # 609.6 m (international foot)


# ---------------------------------------------------------------- suitability
# Climate scoring used in the final model (a modeling assumption: thresholds come
# from the existing orchards, not from published guidance).
# Method: "orchard climate envelope". Conditions inside the range observed at
# existing orchard PRISM cells score 1; scores fall linearly to 0 over a tolerance
# of TOL_SD standard deviations (of orchard-cell values) beyond that range.
#   tmin_c: one-sided  -> colder than orchards is penalised; warmer is not
#           (warmer annual minima here mean stronger lake moderation).
#   ppt_mm: two-sided  -> wetter adds root-rot / rain-cracking risk, drier adds
#           irrigation demand (Flathead orchards are irrigated, so this is weak).
ENVELOPE = {
    "tmin_c": {"sides": "low"},
    "ppt_mm": {"sides": "both"},
}
TOL_SD = 1.0

# Climate weights: the two climate variables are weighted equally (a modeling assumption;
# no source justifies unequal weights). Must sum to 1.
WEIGHTS = {"tmin_c": 0.5, "ppt_mm": 0.5}

SUITABLE_CUTOFF = 0.5  # score used only for summary / comparison statistics


# PRISM terms of use (https://prism.oregonstate.edu/terms/): cite name, URL and access date;
# maps showing PRISM data must carry the copyright notice, URL and map creation date.
PRISM_ACCESSED = "3 Nov 2026 (precipitation) and 4 Nov 2026 (minimum temperature)"

# Orchard attribution shown on maps (shared with the author's permission; no Google imagery is included).
ORCHARD_CREDIT = "Orchard boundaries manually digitized by Mollie Kemp using Google Earth imagery."


def prism_map_notice():
    """Copyright notice that PRISM's terms of use require on maps showing PRISM-derived data."""
    today = date.today()
    return (
        f"Climate data: Copyright \u00a9{today.year}, PRISM Group, Oregon State University, "
        f"https://prism.oregonstate.edu, map created {today.day} {today:%b %Y}."
    )


def ensure_dirs():
    """Create the processed-data, output and docs folders if they do not exist."""
    for d in (PROCESSED, OUT, DOCS):
        d.mkdir(parents=True, exist_ok=True)
