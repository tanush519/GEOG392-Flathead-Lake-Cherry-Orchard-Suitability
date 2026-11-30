# Task 13: Four-factor suitability model (final model, not independently validated)

**Status: final model for this project; not independently validated.** The equal weights (25% each) are final for this project (29 Nov 2026). Equal weighting is a modeling assumption, not a value from published sources. Run on 29 Nov 2026.

**Decision (29 Nov 2026):** the standard four-factor model with equal weights is the **recommended model**, and `four_factor_suitability_map.png` is the recommended map. Land steeper than 25% is **not** excluded: there is no published basis for a 25% cut-off, and excluding it improved AUC by less than 0.01. The exclusion is kept only as a documented sensitivity test (`sensitivity_exclude_slope_over_25pct.tif`). Rebuild with `python scripts/run_four_factor.py` (`geog392` environment). Outputs are in `outputs/four_factor/`. The three-factor model (`docs/revised_model.md`, `outputs/revised/`) and every earlier output are unchanged. No NDVI or other factors were added.

## Model

| Step | Rule | Change from the three-factor model |
|---|---|---|
| Study area | Land within 2,000 ft of the NHD shoreline, 30 m UTM 11N grid | None |
| Not rated | Drainage class or pH missing (unless poorly drained): 5,062 cells, 3.8% | None |
| Exclusion | Poorly or very poorly drained land, score 0: 7,472 cells, 5.6% | None |
| Score | **0.25 climate + 0.25 drainage + 0.25 pH + 0.25 slope** | Slope added; weights 1/3 → 1/4 |

Slope is available for every study cell, so the scored land (120,336 cells, 108.3 km²) is identical to the three-factor model, which was verified cell by cell. Equivalently, the four-factor score = 3/4 × three-factor score + 1/4 × slope score.

### Normalization (all unchanged)

| Factor | Score | Published vs. assumed |
|---|---|---|
| Climate | Orchard climate envelope: 0.5 × minimum-temperature score + 0.5 × precipitation score | Built from orchard locations; tolerance of 1 SD is an assumption |
| Drainage | Well 1.0; moderately well 0.7; somewhat excessive 0.7; excessive 0.4; somewhat poor 0.2; poor and very poor excluded | Ends of the scale from extension sources; middle values assumed |
| pH (0–50 cm) | 1.0 from 6.0 to 7.0, linear to 0 at 5.0 and 8.0 | 6.0–7.0 from OSU PNW 642; tolerance assumed |
| Slope | 1.0 at 4–8%; 0.75 at 0% and at 10%; 0 at 25% and steeper; linear between | 4–8% ideal and 10% machinery threshold from UVM Extension (Penn State reportedly the same); 0.75 values and 25% zero point assumed |

### Pre-specified sensitivity test

The same model, with land of 25% slope or steeper also excluded (score 0). That removes 26.1% of scored land, or 23.6% of the zone.

## Evaluation (identical method to the three-factor model)

Held-out AUC: the climate envelope is rebuilt without each orchard's PRISM cell. Slope, drainage and pH criteria came from published guidance, not from orchards. Each orchard counts once, and ties count half. Backgrounds are all other rated zone land and land within 2 km of an orchard. 95% intervals come from 2,000 bootstraps of the 20 orchard PRISM-cell groups, using the same seed. The climate-only and three-factor results reproduce the 19 Nov values exactly.

| Model | AUC vs. all other zone land | AUC vs. land within 2 km |
|---|---|---|
| Climate only | 0.747 (0.702–0.774) | 0.575 (0.506–0.610) |
| Three-factor (R1, 1/3 each) | 0.776 (0.686–0.835) | 0.661 (0.565–0.721) |
| **Four-factor (1/4 each)** | **0.791 (0.743–0.833)** | **0.733 (0.676–0.781)** |
| Four-factor + exclude slope ≥25% | 0.796 (0.750–0.835) | 0.741 (0.688–0.785) |
| Slope only (reference) | 0.633 (0.581–0.686) | 0.654 (0.604–0.704) |

Paired differences, four-factor minus three-factor:

| | Lake-wide | Within 2 km |
|---|---|---|
| Four-factor | +0.015 (−0.032 to +0.079), not distinguishable from zero | **+0.072 (+0.024 to +0.135)** |
| Four-factor + exclude ≥25% | +0.020 (−0.028 to +0.083) | **+0.079 (+0.030 to +0.144)** |

Slope-only AUC here (0.633) differs slightly from `docs/slope_analysis.md` (0.624) because this evaluation uses only rated land, as all the combined models do.

**Selectivity** (share of land at or above a score cut-off):

| Score | Model | Orchard land | Other zone land | Land within 2 km |
|---|---|---|---|---|
| ≥0.90 | Three-factor | 86% | 56% | 65% |
| ≥0.90 | Four-factor | 54% | 17% | 24% |
| ≥0.80 | Three-factor | 99.5% | 73% | 87% |
| ≥0.80 | Four-factor | 90% | 42% | 49% |

Orchard mean scores: 35 of 60 orchards average 0.90 or higher. Only orchard 46 averages below 0.75 (0.72; its slope score is 0.47, and it was already among the lowest-scoring orchards on soil).

## Score distribution

| Class (display bins) | Three-factor, % of zone | Four-factor, % of zone | Four-factor + exclude ≥25% |
|---|---|---|---|
| Highest ≥0.90 | 53.0 | **16.4** | 16.4 |
| High 0.75–0.89 | 23.5 | **43.2** | 36.8 |
| Moderate 0.50–0.74 | 13.9 | **30.9** | 13.7 |
| Lower <0.50 | 0.1 | 0.1 | 0.0 |
| Excluded, poor drainage | 5.6 | 5.6 | 5.6 |
| Excluded, slope ≥25% | – | – | 23.6 |
| Not rated | 3.8 | 3.8 | 3.8 |

On scored land, the mean score falls from 0.89 to 0.79 and the median from 0.95 to 0.79. The range is 0.38 to 1.00. Scores are lower because the slope score averages 0.48, against 0.80–0.94 for the other factors.

## Factor influence (four-factor, scored land)

| Factor | Score mean | Score SD | Weight × SD share | Variance share |
|---|---|---|---|---|
| Climate | 0.94 | 0.08 | 9% | 4% |
| Drainage | 0.94 | 0.16 | 17% | 4% |
| pH | 0.80 | 0.31 | 33% | 36% |
| Slope | 0.48 | 0.38 | **41%** | **56%** |

The factors are weakly correlated (−0.16 to 0.17), so slope adds information the other three don't have. Equal nominal weights again do not give equal influence: slope and pH drive most of the variation, and climate very little.

## Significant changes from adding slope

1. **Better separation near orchards.** Local AUC rises from 0.66 to 0.73, a gain clearly above zero. Lake-wide, the gain is small and uncertain.
2. **A much more selective map.** The top class shrinks from 53% to 16% of the zone. At a score of 0.90 or higher, the model now covers 17% of other shoreline land instead of 56%, though it also covers only 54% of orchard land.
3. **A large reshuffle.** 51% of scored land drops one display class, 45% stays and 5% rises. The rank correlation between the three- and four-factor maps is 0.50. Only 29% of the old "Highest" land stays "Highest".
4. **Steep land now scores lower but is not ruled out.** Land steeper than 25% can still score up to 0.75 if everything else is ideal. The exclusion test removes it but changes AUC by under 0.01, so it is a choice about map presentation more than about performance.
5. **Climate's influence is now very small** (4–9%).

## Limitations

1. **Not validation.** Agreement with current orchards reflects history, ownership, water and access, not only suitability. There is no independent test set.
2. **Circularity is reduced, not removed.** The climate envelope comes from orchards (held-out testing helps). Slope and soil criteria come from sources, but they were chosen with knowledge of the project. The slope rules were written before orchard slopes were examined.
3. **Many models have now been compared on the same 60 orchards** (20 climate cells), so small differences, such as the exclusion test's +0.008, should not be over-read.
4. **Equal weights are an assumption.** They give slope about half of the effective influence. A different weighting would change the map.
5. **Display bins mean different things across models,** because four-factor scores are lower overall. Compare maps by rank or by AUC, not by bin shares alone.
6. **Double counting of flat land.** Flat land is penalized by slope, and much flat land is also excluded for poor drainage.
7. **Slope guidance is not local:** it comes from eastern US apple guidance, and about 55% of Flathead orchard area is steeper than its 10% machinery threshold.
8. **Inherited limits:** ~800 m climate cells, annual minimum temperature is not frost risk, 2020 soil map units, about 0.8 m DEM vertical error, and slope is only a proxy for cold-air drainage. Aspect, frost risk, irrigation access and land use are not included.

## Verification (`24_verify_four_factor.py`, 15 checks, all pass)

- Grid alignment; land classes identical to the three-factor model; scores only on scored land and within 0–1.
- The score was recomputed independently from the saved climate, drainage, pH and slope rasters (max difference 4.5e-08), and also equals 3/4 × three-factor + 1/4 × slope.
- The sensitivity raster removes exactly the land at 25% or steeper.
- Weights equal and sum to 1; climate-only and three-factor AUCs reproduce the 19 Nov results exactly; paired differences are consistent; influence shares and distributions sum to 100%.
- Climate criteria and slope scoring unchanged; model labelled not independently validated; both maps written.
- The earlier checks (17, 11, 13, 13, 23) still pass. Checksums confirm all 145 earlier project files are unchanged.

## Outputs (`outputs/four_factor/`)

| File | Contents |
|---|---|
| `four_factor_suitability_map.png` | Slide-ready map of the four-factor model with east-shore close-up |
| `four_factor_comparison_map.png` | Side by side: three-factor vs. four-factor |
| `suitability_four_factor.tif` | Four-factor score 0–1 (NoData where excluded or not rated) |
| `sensitivity_exclude_slope_over_25pct.tif` | Sensitivity score with land ≥25% slope removed |
| `four_factor_mask.tif` | 1 scored, 2 poor drainage, 4 not rated |
| `four_factor_spec.json` | Rules, slope scoring, score statistics, map change |
| `four_factor_discrimination_auc.csv` | AUC and paired differences vs. three-factor and climate only |
| `four_factor_selectivity_by_cutoff.csv` | Orchard and background land captured at cut-offs |
| `factor_influence.csv`, `factor_correlation.csv` | Effective influence and correlations of the four factors |
| `score_distribution_comparison.csv` | Class shares: three-factor, four-factor, sensitivity |
| `orchard_scores_four_factor.csv` | Mean three- and four-factor and slope scores per orchard |
