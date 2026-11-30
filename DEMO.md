# Demo: Flathead Lake cherry orchard suitability (GEOG 392, Group 12)

This demo rebuilds the full Python workflow from the included data, from the 2,000-ft shoreline buffer through the recommended four-factor suitability map, and shows the results you should see at each step.

> **Not independently validated.** The four factors are weighted equally (25% each); equal weighting is a modeling assumption. The model is **not validated**. High scores at existing orchards are a consistency check, because the orchards helped define the climate criteria.

**Time needed:** about 10 minutes for setup, then about 1 minute to run everything (measured on the project laptop; times vary by computer).

## 0. Quick look without running anything

All shareable results are already included: the score rasters in `outputs/*/` and every evaluation table. Open these figures to see the end product:

| Figure | What it shows |
|---|---|
| `outputs/four_factor/suitability_four_factor.tif` | **Recommended model** score raster (0–1), viewable in QGIS or ArcGIS |
| `outputs/four_factor/four_factor_comparison_map.png` | Three-factor vs. four-factor model, side by side |
| `outputs/suitability/map_raw_climate.png`, `map_suitability_climate.png` | PRISM precipitation, minimum temperature and climate score |

![Three-factor vs. four-factor suitability](outputs/four_factor/four_factor_comparison_map.png)

> **Public release:** the orchard boundaries, and the maps and tables that reproduce them, are not included (see README, *Orchard data*). The recommended single map, the slope map and the soil screen map draw orchard outlines, so they are created when you run the workflow with the orchard data.

## 1. Setup

Run these commands from the project folder.

```
conda env create -f environment.yml
conda activate geog392
```

Then add the two PRISM rasters. They are not included because of their size; see the Data section of `README.md` for the download link and the attribution PRISM requires. These two files must exist:

```
data/prism_ppt_us_30s_2020_avg_30y/prism_ppt_us_30s_2020_avg_30y.tif
data/prism_tmin_us_30s_2020_avg_30y/prism_tmin_us_30s_2020_avg_30y.tif
```

**Add the orchard dataset.** The orchard boundaries are not in the public release. Request the shapefile from the project team (README, *Orchard data*) and put its files in `data/cherry_orchards/` as `cherry_orchards.shp`, `.shx`, `.dbf`, `.prj` and `.cpg`. Then run this once:

```
python extract_orchard_climate.py
```

It recreates `outputs/orchard_climate.csv`, which step 1 checks the orchard climate values against.

Everything else is included: shoreline, soil data extract and DEM clip. **After the environment is set up, PRISM is downloaded and the orchard data is added, the demo runs fully offline.**

## 2. Run the workflow

Run the six commands below **in order**. Each one prints its steps, runs its own verification checks, and stops with an error if any check fails. The last line of each confirms success.

### Step 1: Study area and climate (about 8 s)

```
python scripts/run_all.py
```

- Builds the land within 2,000 ft (609.6 m) of the Flathead Lake shoreline on a 30 m UTM 11N grid.
- Resamples PRISM precipitation and minimum temperature onto that grid, and scores climate against the existing orchards.

Expected output includes:
```
  area = 119.6 km2
  origin (UL) = (697770, 5330700); cells inside study area = 132,870
Native PRISM cells inside study area: 501
Orchard values match verified orchard_climate.csv (66 orchards, 20 PRISM cells)
...
All steps completed.
```
**17 checks pass.** Outputs are written to `outputs/suitability/` and `data/processed/`.

### Step 2: Soil layers (about 4 s)

```
python scripts/run_soils.py
```

- Joins soil drainage class and 0–50 cm soil pH to all 156 soil map units in the study area, and scores them.

Ends with `Soil steps completed.`. **11 checks pass.** Outputs are written to `outputs/soils/` and `outputs/group_map/`.

### Step 3: Earlier soil model, kept for comparison (about 7 s)

```
python scripts/run_combined.py
```

Ends with `Combined model steps completed.`. **13 checks pass.** Outputs are written to `outputs/combined/`.

### Step 4: Three-factor model (about 13 s)

```
python scripts/run_revised.py
```

- Climate, drainage and pH at one-third each. This is the baseline the final model is compared against.

Ends with `Revised model steps completed.`. **13 checks pass.** Outputs are written to `outputs/revised/`.

### Step 5: Slope (about 12 s)

```
python scripts/run_slope.py
```

- Reprojects the USGS 3DEP 10 m DEM to UTM 11N.
- Calculates slope in degrees (Horn method), averages it to 30 m, and compares orchards with other shoreline land.
- Scores slope: 1 at 4–8%, 0.75 at 0% and at 10%, 0 at 25% and steeper.

Expected output includes:
```
10 m grid 4719 x 2841; study cells 132,870; slope missing in study: 0
study slope deg: mean 9.28, median 7.71, p95 23.86, max 56.94
...
Slope steps completed.
```
**23 checks pass**, including an independent comparison with GDAL's own slope tool. Outputs are written to `outputs/slope/`.

*`outputs/slope/slope_suitability_map.png` (slope score map) is created by this step; it is not in the public release because it draws orchard outlines.*

### Step 6: Recommended four-factor model (about 10 s)

```
python scripts/run_four_factor.py
```

- Score = 25% climate + 25% drainage + 25% pH + 25% slope.
- Poorly drained land is excluded, and land missing soil data is shown as not rated.
- Also runs the documented sensitivity test that excludes slopes of 25% or more. That test is not part of the recommended model.

Expected output includes the held-out AUC table. The recommended model's rows read:
```
F1 Four-factor: climate, drainage, pH, slope 1/4 each   all other zone land                    ...  0.791 ...
F1 Four-factor: climate, drainage, pH, slope 1/4 each   local land within 2 km of an orchard   ...  0.733 ...
...
Four-factor model steps completed.
```
**15 checks pass.** This step writes the recommended map and the comparison map to `outputs/four_factor/`.

![Three-factor vs. four-factor comparison](outputs/four_factor/four_factor_comparison_map.png)

**All six steps together: 92 checks pass in about 1 minute.** Re-running reproduces the included results exactly. The only exceptions are the date printed in each map's PRISM copyright line and the timestamps stored inside GeoPackage files.

## 3. Results to expect

| Result | Value |
|---|---|
| Study area | 119.6 km² of land within 2,000 ft of the shoreline (132,870 cells of 30 m) |
| Orchards | 66 polygons in 20 PRISM climate cells; 60 have land inside the study area |
| Slope at orchards | Median 10.8%. Only 1–3% of orchard land is steeper than 25%, against 24% of other shoreline land |
| Recommended map, share of study area | Highest (≥0.90) 16%; High (0.75–0.89) 43%; Moderate (0.50–0.74) 31%; poorly drained, excluded, 6%; not rated 4% |
| How well it separates orchard land (held-out AUC, 0.5 = chance) | 0.79 against all other shoreline land; 0.73 against land within 2 km of orchards (three-factor model: 0.78 and 0.66) |
| Factor influence | With equal weights, slope drives about 41–56% of score variation, pH about a third, drainage 4–17%, climate 4–9% |

Key tables: `outputs/four_factor/four_factor_discrimination_auc.csv`, `score_distribution_comparison.csv`, `factor_influence.csv`. The full method and limitations are in `docs/four_factor_model.md`.

## 4. Optional extras

- `python extract_orchard_climate.py` (required once, see Setup) writes PRISM values at each orchard to `outputs/orchard_climate.csv`, a GeoPackage and a quick-look map.
- Scripts `06_fetch_soils.py`, `07_fetch_soil_tables.py` and `17_fetch_dem.py` re-download the raw soil and elevation data from the internet. They are not needed for the demo.

## 5. Troubleshooting

| Problem | Fix |
|---|---|
| Error opening a `prism_..._avg_30y.tif` file | The PRISM rasters are missing or in the wrong folder; see Setup |
| `cherry_orchards.shp` not found, or step 1 cannot find `orchard_climate.csv` | Add the orchard dataset and run `python extract_orchard_climate.py` first; see Setup |
| `gdaldem` not found during the slope checks | Recreate the environment from `environment.yml`, which includes `libgdal-core` |
| `ModuleNotFoundError` | Activate the environment: `conda activate geog392` |
| A step stops with `Stopped: ... failed` | Run the earlier steps first. Each step uses outputs of the previous ones |
