# Flathead Lake cherry suitability: methods and limitations

GEOG 392 Group 12, Python suitability workflow. The methodology is final for this project:

- **Study area:** the 2,000-ft land-side shoreline buffer.
- **Criteria:** the soil criteria (`docs/soil_criteria.md`) and the slope criteria (`docs/slope_analysis.md`).
- **Model:** the four-factor model with equal 25% weights (`docs/four_factor_model.md`).

The recommended map is `outputs/four_factor/four_factor_suitability_map.png`.

> **What the results are, and are not.** The final model is a reproducible, documented suitability *screen*. It is **not independently validated**. Agreement with the 66 existing orchards is a consistency check: the orchards helped define the climate criteria, and they show where cherries are grown now, not every suitable site. Section 5 separates published guidance, modeling assumptions and empirical findings.

## 1. Data

| Dataset | Use | Location / source |
|---|---|---|
| PRISM 1991–2020 annual precipitation normal (800 m) | Climate | `data/prism_ppt_us_30s_2020_avg_30y/` (downloaded separately; see README) |
| PRISM 1991–2020 annual mean daily minimum temperature (800 m, °C) | Climate | `data/prism_tmin_us_30s_2020_avg_30y/` (downloaded separately) |
| Cherry orchards, 66 polygons, EPSG:3857 | Evaluation and climate envelope | `data/cherry_orchards/`: manually digitized by Mollie Kemp using Google Earth imagery; shared with her permission (no imagery included) |
| Flathead Lake shoreline | Study area | `data/shoreline/flathead_lake_nhd.geojson`: USGS NHD high-resolution Waterbody, 494.7 km², 47 islands |
| Soil map units | Soils | `data/soils/gnatsgo_mukey_native.tif`: USDA-NRCS gNATSGO, July 2020, 10 m (`data/soils/SOURCE.txt`) |
| Soil drainage class and pH | Soils | `data/soils/soil_*.csv`: gNATSGO tables and `gNATSGO_MT.zip` (SSURGO survey areas MT617, MT618, MT619, MT629) |
| Elevation | Slope | `data/dem/usgs_3dep_13as_flathead.tif`: USGS 3DEP 1/3 arc-second (~10 m), metres NAVD88 (`data/dem/SOURCE.txt`) |

Landsat NDVI was considered and replaced by slope; it is not part of the workflow.

**Offline use.** After the conda environment is created and the two PRISM rasters are downloaded, the whole workflow runs **offline**. The download scripts (`06_fetch_soils.py`, `07_fetch_soil_tables.py`, `17_fetch_dem.py`) are needed only to re-fetch raw soil or elevation data, whose prepared extracts are already included.

## 2. Study area: 2,000-ft land-side shoreline buffer

- **Definition:** land within 2,000 ft of the shoreline = `buffer(lake, 609.6 m) − lake`. It's computed in UTM 11N (EPSG:32611) metres, using the international foot, never in degrees. The result is **119.6 km²** of land, or 132,870 cells at 30 m, overlapping 501 native PRISM cells.
- **Land-side only:** open water is excluded. Because the lake polygon has island holes, land within 2,000 ft of island shores (for example, Wild Horse Island) is part of the study area.
- **Orchards and the buffer:** all 66 orchards lie 34–536 m from shore, so every orchard touches the study area. Nine extend beyond 2,000 ft (up to 870 m), so 85.6% of total orchard area is inside it. The representative points of orchards 4, 14, 17, 22 and 34 are 616–676 m from shore, just outside it.
- **Grid:** 30 m cells snapped to whole multiples of 30 m, so climate, soil and slope layers share identical cell edges.

## 3. Factors and scoring

### Climate (`scripts/02`–`05`)
- PRISM is resampled to the 30 m grid with **nearest neighbour**, so each 30 m cell keeps its parent ~800 m value and no false detail is added. Statistics use native PRISM cells as the unit.
- **Orchard climate envelope:** the range found across the 20 orchard PRISM cells scores 1. Outside it, the score falls linearly to 0 over 1 standard deviation.

| Variable | Score 1 | Tolerance | Direction | Reason |
|---|---|---|---|---|
| tmin (°C) | ≥ 0.22 | 0.39 °C | Only colder is penalized | Proxy for lake moderation. **Not spring-frost risk** |
| Precipitation (mm) | 416.5–652.0 | 61.6 mm | Both directions | Wetter: root rot and rain cracking. Drier: irrigation demand |

- Climate score = 0.5 × temperature score + 0.5 × precipitation score.
- Raw measurements (`data/processed/prism_*_30m.tif`) are kept separate from unitless 0–1 scores (`outputs/suitability/score_*.tif`, `suitability_climate.tif`).

### Soils (`scripts/06`–`10`, criteria in `docs/soil_criteria.md`)
- **Source:** gNATSGO, NRCS's national compilation, which uses SSURGO wherever it exists. All 156 map units in the study area come from SSURGO survey areas, with no STATSGO fill. It was used because USDA Soil Data Access and Web Soil Survey were unavailable (HTTP 502/504) when the data were fetched; the variables are the same.
- **Processing:** the 10 m map-unit raster is resampled to 30 m by **mode (majority)**, because map-unit keys are categories. All 132,870 study cells have a map unit.
- **Drainage:** `muaggatt.drclassdcd`, the drainage class of the dominant condition.
- **pH:** `chorizon.ph1to1h2o_r` (1:1 water), thickness-weighted over 0–50 cm per component, then weighted by `comppct_r` across components that have pH.
- **Coverage:**
  - drainage 148 of 156 units (96.2% of the study area);
  - pH 151 of 156 units (95.6%);
  - both present 147 units (94.8%).

  Missing values are water, made land, pits and similar units.
- **Scores:**
  - pH 6.0–7.0 scores 1, falling to 0 at 5.0 and 8.0.
  - Drainage: well drained 1.0; moderately well or somewhat excessively drained 0.7; excessively drained 0.4; somewhat poorly drained 0.2.
  - Poorly and very poorly drained land is excluded.

### Slope (`scripts/17`–`21`, details in `docs/slope_analysis.md`)
- USGS 3DEP DEM reprojected to 10 m UTM 11N (bilinear). Slope in degrees by Horn's method, averaged to 30 m. It was checked against GDAL `gdaldem` independently.
- **Score:** 1 at 4–8% slope; 0.75 at 0% and at 10%; 0 at 25% and steeper; linear between.

### Final four-factor model (`scripts/22`–`24`)
- **Score** = 25% climate + 25% drainage + 25% pH + 25% slope.
- Poorly drained land is excluded (5.6% of the zone), and land missing drainage or pH is not rated (3.8%).
- Excluding slopes of 25% or more is a documented sensitivity test only.
- **Evaluation:** held-out AUC against existing orchards. The climate envelope is rebuilt without each orchard's PRISM cell. Two backgrounds are used (all other zone land, and land within 2 km of orchards), with 95% intervals from 2,000 bootstraps of the 20 orchard PRISM-cell groups.
- **Earlier models**, kept for comparison: the 18 Nov soil model (`docs/combined_model.md`) and the 19 Nov three-factor model (`docs/revised_model.md`).

## 4. Results

| Model | AUC vs. all other zone land | AUC vs. land within 2 km |
|---|---|---|
| Climate only | 0.747 (0.702–0.774) | 0.575 (0.506–0.610) |
| Earlier soil model (18 Nov) | 0.684 (0.609–0.731) | 0.605 (0.527–0.656) |
| Three-factor model (19 Nov) | 0.776 (0.686–0.835) | 0.661 (0.565–0.721) |
| **Final four-factor model** | **0.791 (0.743–0.833)** | **0.733 (0.676–0.781)** |

- **Final map, share of the study area:** Highest (≥0.90) 16%; High (0.75–0.89) 43%; Moderate (0.50–0.74) 31%; excluded for poor drainage 6%; not rated 4%.
- **Factor influence with equal weights:** slope drives 41–56% of score variation, pH 33–36%, drainage 4–17% and climate 4–9%.
- **Climate alone cannot rank sites inside the buffer.** Every PRISM cell in the zone scores at least 0.5, because the whole lake-moderated shoreline has orchard-like climate.
- **Soils:** 77.6% of orchard land is well drained with pH 6.0–7.0, against 39.1% of other zone land and 69.6% of nearby east-shore land.
- **Slope:** orchards avoid steep land (1–3% of orchard land over 25%, against 24% of other land) and flat land (6% under 4%, against 21%).

## 5. Published guidance, modeling assumptions and findings

| Type | What it covers |
|---|---|
| **Published guidance** (extension sources) | pH 6.0–7.0 ideal (OSU PNW 642); well-drained soil required and poorly drained soil unsuitable (PNW 642, University of Kentucky, MSU EB0222); 4–8% ideal slope and difficulty above 10% (UVM Extension); cold-air drainage (Virginia Cooperative Extension) |
| **Modeling assumptions** (choices, not sources) | Equal 25% factor weights; equal temperature/precipitation weights; climate thresholds taken from current orchards with a 1-SD tolerance; one-pH-unit tolerance; intermediate drainage scores; slope scores at 0%, 10% and the 25% zero point; the 2,000-ft study area itself |
| **Empirical findings** from this data (agreement with current orchards; **not independent validation**) | The AUC values and map shares above; the soil and slope comparisons with orchards; the factor-influence shares |

No result here has been tested against independent data, such as failed or abandoned orchards or other growers' records.

## 6. Limitations

1. **Not validated.** Orchards reflect history, ownership, water and access as well as suitability, and land without orchards is not proven unsuitable. The climate envelope is built from orchards; held-out testing reduces this circularity but does not remove it.
2. **Clustered evidence and multiple comparisons.** 60 orchards fall in 20 PRISM cells, and 30 sit mainly on one soil map unit. Several models were compared on the same orchards, so small differences should not be over-read.
3. **Equal weights do not mean equal influence.** Slope and pH drive most of the score variation, and climate very little.
4. **The buffer clips existing orchards:** 14.4% of orchard area lies outside it, and six small orchards have no 30 m cell inside it.
5. **PRISM resolution:** an ~800 m cell is wider than the 610 m buffer, so the ring is one or two climate cells across.
6. **Climate variables:** annual minimum temperature is not spring-frost risk, and annual precipitation does not capture July rain-cracking or irrigation access. Averaging the two climate scores lets 424 cells with a temperature score of 0 reach a climate score of 0.5.
7. **Soil limits:**
   - The data are the July 2020 gNATSGO release, mapped at 1:20,000–1:24,000.
   - Map units mix components, so one value per unit is a simplification, and the values are survey estimates, not orchard soil tests. Orchard management may have changed pH.
   - The results were not cross-checked against the live Soil Data Access service.
8. **Slope limits:**
   - The slope guidance comes from eastern US apple and cherry sources, and about 55% of Flathead orchard area is steeper than the 10% machinery threshold.
   - Slope is only a proxy for cold-air drainage.
   - The DEM has about 0.8 m vertical error.
   - Flat land is partly penalized twice, through slope and through the drainage exclusion.
9. **Missing factors:** frost risk, aspect, irrigation access and land use are not included.
10. **Shoreline:** NHD shows the mapped lake outline (2011 feature date); the real edge varies with the dam-regulated lake level.
11. **Orchard data:** completeness is unknown. Orchards 18–21 are slivers under 50 m², and orchard 54 needed geometry repair.

## 7. Reproducing the results

After setup (README), run `python scripts/run_all.py`, `run_soils.py`, `run_combined.py`, `run_revised.py`, `run_slope.py` and `run_four_factor.py` in order. That is 92 verification checks in about 1 minute, offline. `DEMO.md` lists the expected output of each step.

## 8. Outputs

| Folder | Contents |
|---|---|
| `outputs/four_factor/` | **Final model**: maps, score raster, sensitivity raster, AUC, score distribution, factor influence |
| `outputs/slope/` | Slope score, slope map, orchard slope statistics |
| `outputs/soils/`, `outputs/group_map/` | Soil scores (`soil_score_ph.tif`, `soil_score_drainage.tif`), screen classes, attribute and comparison tables, soil screen map |
| `outputs/suitability/` | Climate scores (`score_*.tif`, `suitability_climate.tif`), envelope parameters, leave-one-cell-out evaluation, climate maps |
| `outputs/revised/`, `outputs/combined/` | Earlier models, kept for comparison |
| `outputs/orchard_climate.*` | PRISM values at each orchard (first project step) |
| `data/processed/` | Study area, 30 m grid, aligned PRISM, soil and slope rasters |

## 9. History

- **17 Nov:** climate workflow and 2,000-ft buffer built (USGS NHD shoreline); soil map units downloaded.
- **18 Nov:** soil drainage and pH attributes added from gNATSGO (`pyarrow` installed for the parquet tables). Soil criteria set, and the earlier soil model built.
- **19 Nov:** three-factor model with climate in the score; equal thirds chosen over the highest-AUC weighting.
- **29 Nov:**
  - slope added from the USGS 3DEP DEM (in place of NDVI);
  - four-factor model built, with equal 25% weights and no slope exclusion;
  - code formatted (black, flake8) and documented;
  - PRISM attribution added (data accessed 3 and 4 Nov 2026);
  - methodology finalized, and outdated status labels and file names cleaned up (no calculation changed).
