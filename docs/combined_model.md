# Earlier combined model (18 Nov 2026, superseded)

**Status: superseded by the four-factor model (`docs/four_factor_model.md`); kept for comparison; not validated.** It used the same soil criteria as the final model (`docs/soil_criteria.md`). Rebuild with `python scripts/run_combined.py` (`geog392` environment). All outputs are in `outputs/combined/`.

## Model rules, applied in order

| Step | Rule | Land affected |
|---|---|---|
| 1. Study area | Land within 2,000 ft (609.6 m) of the USGS NHD shoreline, on a 30 m UTM 11N grid | 119.6 km² |
| 2. Not rated | Drainage class or pH is missing, unless the land is already poorly drained | 4.56 km² (3.8%) |
| 3. Exclusion | Poorly or very poorly drained | 6.72 km² (5.6%) |
| 4. Climate gate | Climate score must be at least 0.5 | 0 km² fail |
| 5. Score | 0.5 × drainage score + 0.5 × pH score | 108.30 km² (90.6%) scored |

## Weights

| Variable | Role | Weight in score | Basis |
|---|---|---|---|
| Drainage | Score, plus exclusion of poor drainage | 0.5 | Importance supported by extension sources; the exact weight is an assumption |
| Soil pH, 0–50 cm | Score | 0.5 | Importance supported by PNW 642; the exact weight is an assumption |
| Climate | Pass/fail gate | 0 | Design choice in this model, because climate could not rank land inside the zone |

No source supports a specific drainage-to-pH ratio. Equal weights are a neutral assumption.

## Normalization

| Variable | Method | Values |
|---|---|---|
| pH | Trapezoid | 1.0 from 6.0 to 7.0; linear to 0 at 5.0 and 8.0 |
| Drainage | Ordinal lookup | Well 1.0; moderately well 0.7; somewhat excessive 0.7; excessive 0.4; somewhat poor 0.2; poor and very poor 0 |
| Climate (gate only) | Existing orchard envelope, unchanged | 0.5 × tmin score + 0.5 × precipitation score; tolerance of 1 SD |

Only the pH 6.0–7.0 range and the two ends of the drainage scale come from published guidance. The tolerance and the middle drainage values are assumptions. Map colour bins (0.50, 0.75, 0.90) are for display only.

## How it was compared with orchards

- **Metric:** AUC, the chance that a random location in an orchard scores higher than a random background location. 0.5 means no better than chance. Ties count as half, and each orchard counts once.
- **Orchards:** 60 orchards with at least one 30 m cell inside the zone, grouped into 20 PRISM cells.
- **Same land for every model:** all rated land (127,808 cells), with excluded land scoring 0.
- **Backgrounds:** all other zone land, and local land within 2 km of an orchard (21,769 cells).
- **Reducing circularity:** climate criteria are built from orchards, so each orchard is scored using criteria rebuilt without its PRISM cell. Results are "held-out". Soil criteria came from published guidance.
- **Uncertainty:** 95% bootstrap intervals, resampling the 20 PRISM-cell groups 2,000 times.

## Results

| Model | AUC vs. all other zone land (95% interval) | Change from climate | AUC vs. land within 2 km (95% interval) | Change from climate |
|---|---|---|---|---|
| Climate only | 0.747 (0.702 to 0.774) | n/a | 0.575 (0.506 to 0.610) | n/a |
| **Combined, as mapped** | 0.684 (0.609 to 0.731) | **−0.062** (−0.104 to −0.027) | 0.605 (0.527 to 0.656) | +0.030 (−0.006 to +0.059) |
| Exploratory blend: climate, drainage and pH, 1/3 each | 0.776 (0.687 to 0.835) | +0.030 (−0.023 to +0.072) | 0.661 (0.565 to 0.721) | **+0.086** (+0.044 to +0.119) |

**Answer:** this soil model does not improve discrimination over climate alone. It is worse lake-wide, and its small local gain is within the uncertainty. Soil appears to add information only when climate stays in the score, and only locally is that gain distinguishable from zero. That blend was one of 9 sensitivity variants and was highlighted after seeing results, so it needs testing on independent data before it is trusted.

Other sensitivity results are in `discrimination_auc.csv`. Drainage alone is close to chance lake-wide (0.519). Widening the ideal pH to 6.0–7.5 lowers lake-wide AUC to 0.566.

## Unexpected results and limitations

1. **This soil model scored below climate alone lake-wide.** Using climate only as a gate discards the east-shore climate signal.
2. **The climate gate removes nothing.** With equal weights, a perfect precipitation score keeps the climate score at 0.5 or more, so 424 cells with a temperature score of 0 still pass.
3. **The model is not very selective** (`selectivity_by_cutoff.csv`). At a score of at least 0.95, it captures 84.6% of orchard land but also 50.7% of other zone land and 65.6% of nearby land.
4. **This is not validation.** Orchards show where cherries are grown now, shaped by history, access, ownership and water, and non-orchard land is not proven unsuitable. There is no independent test set.
5. **Held-out testing is only partial protection.** Neighbouring PRISM cells are similar, so held-out climate results may still be optimistic.
6. **Orchards are clustered.** 60 orchards fall in 20 PRISM cells, and 30 sit mainly on one soil map unit. Orchard management may also have changed soil pH.
7. **Data limits:** ~800 m climate cells, soil map units that mix components, the 2020 soil release, and 14.4% of orchard area outside the zone. Six orchards have no 30 m cell in the zone.
8. **Multiple comparisons:** 9 sensitivity variants were tried, so a good result from one should not be over-read.
9. **Annual climate is not frost risk,** and NDVI/land cover, slope, aspect, irrigation access and land use are not included.

## Outputs (`outputs/combined/`)

| File | Contents |
|---|---|
| `combined_suitability_map.png` | Slide-ready map |
| `suitability_combined.tif` | Score, 0–1; NoData where excluded or not rated |
| `combined_model_mask.tif` | 1 scored, 2 poor drainage, 3 failed climate gate, 4 not rated |
| `model_spec.json` | Rules, weights and normalization |
| `discrimination_auc.csv` | AUC for all models and both backgrounds |
| `selectivity_by_cutoff.csv` | Orchard and background land captured at score cutoffs |
| `orchard_scores.csv` | Climate and combined scores per orchard |
| `land_accounting.csv`, `score_distribution.csv`, `evaluation_summary.json` | Area totals and run details |
