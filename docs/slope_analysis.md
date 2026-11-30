# Slope analysis

**Status: final slope criteria, used in the four-factor model (`docs/four_factor_model.md`); not independently validated.** Run on 29 Nov 2026. Slope was chosen in place of Landsat NDVI, so no vegetation analysis is part of the workflow. Rebuild with `python scripts/run_slope.py` (`geog392` environment). Outputs are in `outputs/slope/`.

## Data

| Item | Detail |
|---|---|
| Source | USGS 3D Elevation Program (3DEP), 1/3 arc-second (~10 m) seamless bare-earth DEM, public domain |
| Tiles | `n48w115` (file dated 10 Dec 2024) and `n49w115` (6 Aug 2026), "current" versions from the USGS National Map staged products |
| Units | Elevation in metres above NAVD88; horizontal NAD83 geographic (EPSG:4269) |
| Accuracy | USGS reports about 0.82 m RMSE absolute vertical accuracy for this product in the conterminous US (2022); it varies locally |
| Download | Only the window around the study area and orchards, plus about 1.1–1.7 km margin, was read (27 MB). Source details and checksum are in `data/dem/SOURCE.txt` |

**Unit check:** the hydro-flattened lake surface reads 880.8 m (median), close to Flathead Lake's full pool of 881.8 m (2,893 ft), which confirms the values are metres. The DEM has 79 empty columns at its far east edge, past the tiles' −114° boundary. None of them falls in the study area or any orchard.

## Method

1. **Reproject** the DEM to UTM 11N (EPSG:32611) at 10 m, with bilinear resampling. The 10 m grid shares its origin with the existing 30 m analysis grid, so each 30 m cell contains exactly 3 × 3 10 m cells. A 990 m margin avoids edge effects.
2. **Slope in degrees** with Horn's (1981) 3 × 3 method, the method used by ArcGIS and GDAL. Horizontal spacing and elevation are both in metres, so no z-factor is needed.
3. **30 m slope** = mean of the nine 10 m slopes in each cell. Computing slope from a DEM already resampled to 30 m flattens slopes (study-area mean 8.6° instead of 9.3°); that version is saved only as a sensitivity test.
4. **Orchards:** slope statistics for every whole orchard polygon at 10 m (all 66), and for the parts inside the study area at 30 m (60 orchards). Orchards 18 and 21 are slivers with no 10 m cell centre inside; for them, the cells they touch were used.
5. **Comparison:** the same backgrounds as the climate and soil work: all other study-area land, and land within 2 km of an orchard. Each orchard counts once. AUC uses the same method, with 95% intervals from 2,000 bootstraps of the 20 orchard PRISM-cell groups.

## Results: slope at orchards vs. other land

Percent slope on the 30 m grid (study-area land):

| | Orchard land | All other zone land | Land within 2 km |
|---|---|---|---|
| Median | 10.8% (6.1°) | 13.6% (7.8°) | 15.3% (8.7°) |
| 10th–90th percentile | 5.1–19.1% | 1.3–36.4% | 3.2–35.6% |

Share of land in each slope class (orchards weighted equally):

| Slope | Orchard land | All other zone land | Land within 2 km |
|---|---|---|---|
| 0–4% | 5.6% | 20.7% | 12.5% |
| **4–8% (published ideal)** | 17.0% | 12.1% | 12.8% |
| 8–10% | 18.3% | 6.2% | 7.0% |
| 10–15% | **36.9%** | 14.9% | 16.7% |
| 15–25% | 20.7% | 22.1% | 25.5% |
| >25% | **1.3%** | 24.0% | 25.4% |

**What it shows:**
- **Orchards avoid steep land.** About 1–3% of orchard land is steeper than 25%, against about 24% of other shoreline land.
- **Orchards also avoid flat land.** About 5–6% of orchard land is under 4%, against 21% of other land. Flat shoreline land is often poorly drained: 85% of the land already excluded for poor drainage is flatter than 4%.
- **Orchards sit on moderate slopes, steeper than the published ideal.** The most common class is 10–15%, and about 55% of orchard area is steeper than the 10% the guidance flags for machinery. Flathead growers evidently farm slopes the Vermont and Penn State guidance calls difficult.

## Scoring

The rules were written from published guidance **before** any orchard slope values were computed, and were not adjusted after seeing them.

| Percent slope (degrees) | Score | Basis |
|---|---|---|
| 4–8% (2.3–4.6°) | 1.0 | **Published:** "A 4% to 8% slope is ideal" (UVM Extension, commercial apple orchards; verified). Penn State Extension reportedly gives the same range (not verified directly) |
| 10% (5.7°) | 0.75 | **Published threshold:** "a slope steeper than 10% may make it difficult to operate machinery" (UVM; verified). **Assumption:** the score of 0.75 and the decline from 8% |
| 25% and steeper (≥14.0°) | 0 | **Assumption:** where the score reaches zero. No source gives a maximum |
| 0% (flat) | 0.75, rising to 1 at 4% | **Published principle:** plant above surrounding land so cold air drains away (Virginia Cooperative Extension 422-018, cherries; verified, no number). **Assumption:** the 0.75 value |

Scores between breakpoints are linear. The guidance comes from eastern US apple and cherry extension publications, not from Montana sweet cherry sources.

### Sensitivity (all set in advance)

| Variant | AUC vs. all other zone land | AUC vs. land within 2 km |
|---|---|---|
| **Primary** | **0.624 (0.570–0.679)** | **0.654 (0.603–0.703)** |
| Zero at 20% | 0.616 | 0.645 |
| Zero at 35% | 0.625 | 0.655 |
| No flat-land penalty | 0.586 | 0.637 |
| Primary, slope from 30 m DEM | 0.610 | 0.644 |
| Reference: raw slope, flatter is better | 0.569 | 0.629 |

- **Robust to the zero point.** Moving it from 20% to 35% changes AUC by under 0.01.
- **The flat-land penalty matters.** Removing it lowers AUC by 0.02–0.04.
- **The scored version beats "flatter is better",** because orchards avoid flat land too.
- **For context,** within 2 km of orchards, slope alone (0.65) separates orchard land about as well as the equal-thirds climate and soil model (0.66), and better than climate alone (0.58). These are different measures of agreement with current orchards, not validation.

Share of study area by score: 1.0 (ideal), 12%; 0.75–0.99, 27%; 0.50–0.74, 15%; 0.25–0.49, 12%; below 0.25 (steeper than 20%), 33%.

## How slope enters the final model

1. **Slope is a fourth scored factor, not an exclusion** (25% weight in the four-factor model). A strict exclusion at the published 10% would remove about 55% of current orchard area, which the evidence here contradicts.
2. **Slope adds new information.** Its score is almost uncorrelated with climate, drainage and pH on scored land (correlations −0.16 to −0.05).
3. **Watch its effective weight.** The slope score varies the most of any factor (SD 0.38, against pH 0.31, drainage 0.16 and climate 0.08). With equal quarters, slope drives about 41% of the variation in the score, pH 33%, drainage 17% and climate 9%. The final model uses equal quarters (`docs/four_factor_model.md`); this imbalance is part of its equal-weighting assumption.
4. **Exclusion of land steeper than 25%** (24% of the zone, 1–3% of orchard land) is not part of the final model. It is kept as a documented sensitivity test (AUC gain under 0.01); the 25% cut-off has no published basis.
5. **Possible double counting:** flat land is penalized by both the slope score and, where poorly drained, the drainage exclusion. This is a small effect on scored land and is a known limitation.
6. **The published 10% machinery threshold is kept unchanged** in the final model, although Flathead orchards often use 10–15% slopes. It was not adjusted to match the orchards, because that would make the slope criteria partly circular.

## Verification (`21_verify_slope.py`, 23 checks, all pass)

- DEM CRS and resolution; units confirmed as metres from the lake surface; plausible elevation range; no missing DEM under the study area or orchards.
- Slope: a synthetic 10% plane gives 5.711°; the 10 m slope matches GDAL `gdaldem slope` (Horn) independently, with 99.9% of 13 million cells within 0.0005°.
- Alignment: all 30 m rasters match the analysis grid exactly; the 10 m grid nests 3 × 3 in the 30 m grid; 30 m slope equals the mean of its nine 10 m cells (500 random cells).
- Coverage: slope present for every study cell (0–57°) and for all 66 orchards.
- Scoring: breakpoints give the stated values, and the saved score raster matches the rule.
- Outputs: tables complete, class shares sum to 100%, map written, labelled not independently validated.
- The earlier 17, 11, 13 and 13 checks still pass, and checksums confirm all 122 earlier project files are unchanged.

## Limitations

1. **Not validation.** Orchards show where cherries are grown now, shaped by history, ownership, water and roads. Land without orchards is not proven unsuitable.
2. **Guidance is not local.** The 4–8% and 10% figures come from Vermont (and reportedly Pennsylvania) apple guidance. No Montana or sweet-cherry-specific slope figure was found, and Flathead orchards commonly use 10–15% slopes.
3. **Slope is a weak proxy for cold-air drainage.** Air drainage depends on position in the landscape (above or below surrounding ground), not slope alone. Topographic position and aspect are not included.
4. **Scale matters.** Slope depends on DEM resolution. 10 m slope averaged to 30 m is used. Slope from a 30 m DEM is about 0.7° flatter on average, but gave similar results.
5. **DEM limits:** about 0.8 m RMSE vertical error nationally; mixed source dates across the two tiles; the hydro-flattened lake affects slope only in the outermost cells at the shoreline; a sub-metre NAD83 vs. WGS 84 offset in the UTM grid (same convention as the rest of the project).
6. **Terraces, roads and building pads** in the 10 m DEM can create local slope that orchards do not experience.

## Outputs

| File | Contents |
|---|---|
| `outputs/slope/slope_suitability_map.png` | Slide-ready map with class comparison chart |
| `outputs/slope/slope_score.tif` | Slope score 0–1 on the 30 m grid |
| `outputs/slope/slope_scoring_spec.json` | Breakpoints, sources, assumptions, variants |
| `outputs/slope/orchard_slope_stats.csv` | Per-orchard slope statistics (10 m, whole polygons) |
| `outputs/slope/slope_class_comparison.csv`, `slope_percent_summary.csv` | Orchard vs. background comparison |
| `outputs/slope/slope_discrimination_auc.csv` | AUC for the primary rule, variants and reference |
| `outputs/slope/slope_score_distribution.csv`, `slope_summary.json` | Area shares and run details |
| `data/dem/` | Clipped 3DEP DEM and `SOURCE.txt` |
| `data/processed/` | `dem_10m_utm.tif`, `slope_deg_10m.tif`, `slope_deg_30m.tif` (primary), `elev_m_30m.tif`, `slope_deg_30m_from30mdem.tif` (sensitivity) |

## Sources

- University of Vermont Extension, *Site Selection and Preparation in Vermont Apple Orchards* (PDF, posted June 2024): https://www.uvm.edu/d10-files/documents/2024-06/Site-Selection-and-Preparation-in-Vermont-Apple-Orchards.pdf
- Penn State Extension, *Apple Production* and *Beginning Grower: Planning and Planting an Orchard* (reported 4–8% ideal; not directly verified): https://extension.psu.edu/apple-production
- Virginia Cooperative Extension, publication 422-018 (cherries; cold-air drainage): https://pubs.ext.vt.edu/422/422-018/422-018.html
- USGS 3DEP 1/3 arc-second DEM metadata: https://catalog.data.gov/dataset/usgs-1-3-arc-second-digital-elevation-model
- USGS, *What is the vertical accuracy of 3DEP DEMs?*: https://www.usgs.gov/faqs/what-vertical-accuracy-3d-elevation-program-3dep-dems
- Horn, B. K. P. (1981). Hill shading and the reflectance map. *Proceedings of the IEEE* 69(1), 14–47.
