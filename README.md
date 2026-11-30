# Flathead Lake Cherry Orchard Suitability (GEOG 392, Group 12)

A reproducible Python workflow that maps where sweet cherry orchards may be suitable on land within 2,000 ft of Flathead Lake, Montana. It combines four factors:

- **Climate:** PRISM 1991–2020 normals;
- **Soil drainage and soil pH:** USDA SSURGO/gNATSGO;
- **Slope:** USGS 3DEP 10 m DEM.

It then compares the result with 66 existing orchards.

> **Status: final model for this project, not independently validated.** The four factors are weighted equally (25% each). The equal weighting is a **modeling assumption**, not a value from published sources. The model is **not validated**. High scores at existing orchards are a consistency check, not proof, because the orchards helped define the climate criteria and they show where cherries are grown now, not every suitable site.

**To run the demo, see [DEMO.md](DEMO.md).** It covers setup, six commands (about 1 minute in total) and the results to expect.

> **Public release.** This repository contains the code, documentation and all shareable data and results. The **orchard boundaries are not included**: they were manually digitized by Mollie Kemp using Google Earth imagery and are available from the project team on request (see [Orchard data](#orchard-data-not-included)). Outputs that reproduce the orchard boundaries or locations are also left out. The workflow regenerates them locally once the orchard data is added.

![Three-factor vs. four-factor suitability](outputs/four_factor/four_factor_comparison_map.png)

*Shown: the comparison map, which marks orchards only as dots. The recommended single map (`four_factor_suitability_map.png`) draws orchard outlines, so it is created locally when you run the workflow with the orchard data.*

## Method in brief

1. **Study area:** the land-side 2,000-ft (609.6 m) buffer of the USGS NHD Flathead Lake shoreline (open water excluded; island shores included), on a 30 m grid in UTM zone 11N (EPSG:32611). That is 119.6 km², or 132,870 cells.
2. **Climate:** PRISM annual precipitation and minimum temperature, scored against the range found at existing orchards.
3. **Soils:** drainage class and 0–50 cm pH for each soil map unit. pH 6.0–7.0 scores 1. Poorly and very poorly drained land is excluded.
4. **Slope:** Horn slope from a 10 m DEM, averaged to 30 m. 4–8% scores 1 (published ideal); the score falls to 0.75 at 0% and 10% and to 0 at 25% and steeper.
5. **Recommended model:** score = 25% climate + 25% drainage + 25% pH + 25% slope. Excluding slopes of 25% or more is kept only as a documented sensitivity test.
6. **Evaluation:** held-out AUC against existing orchards, with bootstrap intervals. The result is 0.79 against all other shoreline land and 0.73 against land within 2 km of orchards.

Full methods, every assumption and the limitations are in [`docs/methods_limitations.md`](docs/methods_limitations.md) and [`docs/four_factor_model.md`](docs/four_factor_model.md).

## Required packages

Tested with Python 3.11 in a conda environment from conda-forge. Create it with `conda env create -f environment.yml`.

| Package | Version | Used for |
|---|---|---|
| python | 3.11 | |
| geopandas | 1.2.0 | Vector data: shoreline buffer, orchards |
| rasterio | 1.4.4 | Raster input/output and reprojection |
| shapely | 2.1.2 | Geometry operations |
| pyproj | 3.7.2 | Coordinate systems |
| pyogrio | 0.12.1 | Fast vector file reading |
| pandas | 2.3.3 | Tables |
| numpy | 2.4.2 | Array calculations |
| scipy | 1.17.0 | Distance transform, rank correlation |
| matplotlib | 3.10.8 | Maps and charts |
| libgdal-core | 3.12.2 | GDAL, including `gdaldem` (used by the slope check) |
| pyarrow | 26.0.1 | Only to re-download soil tables (optional step 07) |

## Reproduce the recommended map

**The workflow runs offline** once the conda environment is created, the two PRISM rasters are downloaded (see [Data](#data)), and the orchard dataset is added (see [Orchard data](#orchard-data-not-included)). Everything else it needs is in the repository. Run `python extract_orchard_climate.py` once first; it recreates `outputs/orchard_climate.csv`, which step 1 checks against. From the repository folder, with the environment active:

```
python scripts/run_all.py          # study area, grid, climate          (17 checks)
python scripts/run_soils.py        # soil drainage and pH               (11 checks)
python scripts/run_combined.py     # 18 Nov soil model, for comparison  (13 checks)
python scripts/run_revised.py      # three-factor model, for comparison (13 checks)
python scripts/run_slope.py        # DEM to slope and slope score       (23 checks)
python scripts/run_four_factor.py  # RECOMMENDED four-factor model      (15 checks)
```

Each command runs its own verification checks and stops if one fails. Re-running reproduces the included results. The only exceptions are the map PNGs, whose PRISM notice records the date each map was made, and the creation timestamps stored inside GeoPackage files.

| Output | File |
|---|---|
| **Recommended map** | `outputs/four_factor/four_factor_suitability_map.png` (created locally; not in the public release because it draws orchard outlines) |
| Before/after comparison (3 vs. 4 factors) | `outputs/four_factor/four_factor_comparison_map.png` |
| Recommended score raster (GIS) | `outputs/four_factor/suitability_four_factor.tif` (0–1, EPSG:32611, 30 m) |
| AUC, score distribution, factor influence | `outputs/four_factor/*.csv` |

## Repository structure

| Path | Contents |
|---|---|
| `scripts/` | Numbered workflow steps `01`–`24`, plus `run_*.py` to run each stage. Settings (CRS, cell size, buffer, climate criteria) are in `scripts/config.py` |
| `docs/` | Methods and limitations (`methods_limitations.md`), the final model (`four_factor_model.md`), soil and slope criteria (`soil_criteria.md`, `slope_analysis.md`), earlier models kept for comparison |
| `outputs/` | Maps, score rasters and evaluation tables. `four_factor/` holds the recommended model; `revised/` and `combined/` hold earlier models kept for comparison |
| `data/` | Shoreline, orchards, soil extracts, DEM clip, and processed 30 m grids |
| `extract_orchard_climate.py`, `prism_analysis.py` | First exploratory scripts (PRISM values at orchards) |
| `DEMO.md` | Step-by-step demo with expected results |

Each script starts with a docstring explaining its step, inputs and outputs. Code is formatted with **black** and checked with **flake8**, both at a 120-character line length (`pyproject.toml`, `.flake8`).

## Data

| Dataset | Source | Included? | Terms |
|---|---|---|---|
| Flathead Lake shoreline | USGS National Hydrography Dataset (`data/shoreline/SOURCE.txt`) | Yes | US Government public domain |
| Soils (study-area extract) | USDA-NRCS gNATSGO, July 2020, via Microsoft Planetary Computer (`data/soils/SOURCE.txt`) | Yes | Listed as CC0 1.0 by Planetary Computer |
| Elevation (study-area clip) | USGS 3DEP 1/3 arc-second DEM (`data/dem/SOURCE.txt`) | Yes | US Government public domain |
| Cherry orchards | 66 orchard boundaries manually digitized by Mollie Kemp using Google Earth imagery | **No** (public release) | Available from the project team on request; see below |
| **Climate** | **PRISM 1991–2020 normals, 800 m: annual precipitation and minimum temperature** | **No** (file size) | Free to reproduce and distribute with attribution ([PRISM terms](https://prism.oregonstate.edu/terms/)) |

**Getting PRISM:** download the 30-year normal (1991–2020) annual **precipitation** and **minimum temperature** at 800 m (30 arc-second) as GeoTIFF from https://prism.oregonstate.edu/normals/. Unzip them so these files exist:

```
data/prism_ppt_us_30s_2020_avg_30y/prism_ppt_us_30s_2020_avg_30y.tif
data/prism_tmin_us_30s_2020_avg_30y/prism_tmin_us_30s_2020_avg_30y.tif
```

**PRISM attribution (required by PRISM's terms):** PRISM Group, Oregon State University, https://prism.oregonstate.edu, data accessed 3 Nov 2026 (precipitation, dataset version M4) and 4 Nov 2026 (minimum temperature, version M5). Maps showing PRISM-derived data carry PRISM's copyright notice and the map creation date.

**Not included but re-creatable:**

| Item | How to get it |
|---|---|
| Raw gNATSGO tables (65 MB) | `python scripts/07_fetch_soil_tables.py` (internet). The study-area extracts that the workflow uses are included |
| Full 3DEP tiles (~850 MB) | `python scripts/17_fetch_dem.py`, after deleting the included clip. USGS may update the "current" tiles, so the included clip is what makes the results reproducible |
| 10 m DEM and slope intermediates (48 MB) | Rebuilt in seconds by `python scripts/run_slope.py` |

## Orchard data (not included)

The 66 orchard boundaries were manually digitized by Mollie Kemp using Google Earth imagery. Because they are derived from Google Earth, they are **not redistributed** in this public repository.

**To obtain them:** contact the project team (GEOG 392 Group 12, Texas A&M University) through the repository owner on GitHub (user `tanush519`), and ask for the cherry orchard shapefile. It is shared for academic, non-commercial use.

**To use them:**
1. Put the shapefile files in `data/cherry_orchards/`, named `cherry_orchards.shp`, `.shx`, `.dbf`, `.prj` and `.cpg`. It holds 66 polygons in EPSG:3857.
2. Run `python extract_orchard_climate.py`, then the six `run_*.py` commands above.

The workflow then regenerates the files left out of this release:
- `outputs/orchard_climate.csv`, `outputs/orchard_climate.gpkg`;
- `outputs/suitability/orchard_points_climate.csv`;
- four maps that draw orchard outlines: `four_factor_suitability_map.png`, `slope_suitability_map.png`, `combined_suitability_map.png` and `outputs/group_map/soil_screen_map.png`.

`.gitignore` keeps all of these, and the orchard data, out of commits. Every other result in this repository was produced from the full data and is reproduced exactly.

## Limitations

- **Equal weighting is a modeling assumption.** With equal weights, slope drives about 41–56% of score variation, pH about a third, drainage 4–17% and climate only 4–9%.
- No frost-risk, aspect, irrigation or land-use layers are included. Slope guidance comes from eastern US apple guides. Evaluation uses the same 60 orchards, which are clustered in 20 climate cells.
- **Published guidance vs. modeling assumptions vs. findings:** the pH and drainage endpoints and the 4–8% / 10% slope figures come from extension guidance. The weights, tolerances, intermediate scores and climate thresholds are modeling assumptions. The AUC values are agreement with current orchards, not independent validation. See section 5 of [`docs/methods_limitations.md`](docs/methods_limitations.md).
- Details: [`docs/four_factor_model.md`](docs/four_factor_model.md), [`docs/slope_analysis.md`](docs/slope_analysis.md), [`docs/methods_limitations.md`](docs/methods_limitations.md).

## Credits

GEOG 392, Group 12. Orchard boundaries were manually digitized by Mollie Kemp using Google Earth imagery (imagery © Google and its data providers); neither the imagery nor the boundaries are included in this public release. Slope guidance: University of Vermont Extension and Virginia Cooperative Extension (full citations in `docs/slope_analysis.md`). Soil criteria: OSU Extension PNW 642 and other extension sources (`docs/soil_criteria.md`).
