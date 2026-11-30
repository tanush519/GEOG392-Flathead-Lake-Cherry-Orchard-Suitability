# Three-factor model (19 Nov 2026, superseded): climate in the weighted score

**Status: superseded; not validated.** Equal thirds was the working model on 19 Nov 2026; it is superseded by the four-factor model (`docs/four_factor_model.md`). The weights are modeling assumptions, not values from published sources, and variables were not rescaled and scoring formulas were not changed. Run on 19 Nov 2026. Rebuild with `python scripts/run_revised.py` (`geog392` environment). Outputs are in `outputs/revised/`. The original combined model (`docs/combined_model.md`, `outputs/combined/`) is unchanged and kept for comparison.

## What changed from the original combined model

| | Original (18 Nov) | Revised (19 Nov) |
|---|---|---|
| Climate | Pass/fail gate at 0.5 (removed no land) | Weighted factor in the score |
| Score | 0.5 drainage + 0.5 pH | w_c climate + w_d drainage + w_p pH |
| Poor drainage | Excluded (score 0) | Excluded (score 0), unchanged |
| Not rated land | Missing drainage or pH | Same land |
| Normalization | Climate envelope, pH trapezoid, drainage lookup | Unchanged |

The scored, excluded and unrated land is identical in both models (verified cell by cell).

## Scenarios (fixed before results were computed)

| Scenario | Climate | Drainage | pH | Idea |
|---|---|---|---|---|
| **R1 Equal (recommended)** | 1/3 | 1/3 | 1/3 | No factor favoured |
| R2 Climate-led | 0.50 | 0.25 | 0.25 | Climate as the main factor |
| R3 Soil-led | 0.25 | 0.375 | 0.375 | Soil as the main factor |
| R4 Climate + pH | 0.50 | 0 | 0.50 | Drainage used only as the exclusion |

No source gives weights for these factors. A sweep of 24 further weightings (climate 0.1 to 0.7; drainage share of the soil weight 30%, 50% or 70%) tests sensitivity.

## Results (held-out AUC, 95% interval from 2,000 bootstraps of the 20 orchard PRISM cells)

| Model | vs. all other zone land | vs. land within 2 km of orchards |
|---|---|---|
| Climate only | 0.747 (0.702–0.774) | 0.575 (0.506–0.610) |
| Original combined (soil only, climate gate) | 0.684 (0.609–0.731) | 0.605 (0.527–0.656) |
| **R1 Equal thirds** | **0.776 (0.686–0.835)** | **0.661 (0.565–0.721)** |
| R2 Climate-led | 0.783 (0.697–0.839) | 0.662 (0.560–0.722) |
| R3 Soil-led | 0.775 (0.686–0.832) | 0.662 (0.568–0.720) |
| R4 Climate + pH | 0.832 (0.792–0.858) | 0.632 (0.556–0.680) |

Paired differences for R1:

| R1 compared with | Lake-wide | Within 2 km |
|---|---|---|
| Original combined | **+0.092** (+0.075 to +0.107) | **+0.056** (+0.037 to +0.069) |
| Climate only | +0.030 (−0.024 to +0.072), not distinguishable from zero | **+0.086** (+0.044 to +0.119) |

## Why R1 is recommended, and not the highest-AUC model

1. **Pre-specified and neutral.** Equal weights were chosen before results, need no extra assumption, and are easy to explain.
2. **Insensitive to the weights.** R1, R2 and R3 differ by under 0.01 AUC. Across the 24-weighting sweep, local AUC stays between 0.655 and 0.674, and map scores correlate with R1 at 0.89 or higher.
3. **Keeps every factor the sources support.** R4 scores highest lake-wide, but it drops drainage from the score, which the extension sources treat as a key factor. pH carries 79% of its effective weight, and pH mostly separates the east shore from the rest of the lake rather than orchards from their neighbours. Near orchards it is weaker than R1 (0.632) and less selective: at a score of 0.9 or higher it covers 85% of nearby non-orchard land.
4. **Not chosen for its AUC.** R1 is not the top scorer, and the gap to R2 is well within the uncertainty.

## Weight sensitivity: what actually matters

- **The drainage-to-pH split matters more than the climate weight.** Giving pH more of the soil weight raises lake-wide AUC (about 0.78 to 0.81), and giving drainage more lowers it (about 0.75 to 0.78). The map is also most sensitive to this split: 69–77% of land keeps its R1 class when drainage gets 70% of the soil weight.
- **Nominal and effective weights differ.** See the next section.

## Effective influence of each factor (equal-thirds model)

Equal nominal weights do not give equal influence. A factor's influence on the map depends on its weight and on how much its score varies across the study area.

| Factor | Nominal weight | Score range on scored land | SD | Approx. influence (weight × SD) | Approx. influence (share of score variance) |
|---|---|---|---|---|---|
| Climate | 1/3 | 0.5 to 1.0 | 0.08 | **~15%** | ~8% |
| Drainage | 1/3 | 0.2 to 1.0 | 0.15 | **~29%** | ~15% |
| pH | 1/3 | 0 to 1.0 | 0.31 | **~57%** | ~77% |

The weight × SD shares are in `effective_weights.csv`. The variance shares were computed separately from the saved rasters (each factor's covariance with the total score). They are not a saved output.

**Why climate's share is small:**
- **Real pattern:** the whole lake-moderated shoreline has orchard-like climate, so climate varies little inside the zone.
- **Formula weakness:** climate is the average of the temperature and precipitation scores. A perfect precipitation score keeps it at 0.5 or more even when the temperature score is 0 (424 cells). This is unresolved; see Limitations.

**Limits of these percentages:**
1. **Approximate, and depend on the measure.** Both measures rank the factors the same way (pH, then drainage, then climate), but they give different numbers. Quote them as approximate, for example "climate drives roughly 10–15% of the variation".
2. **Correlations are ignored in the weight × SD measure.** The factors are only weakly correlated on scored land (−0.10 to 0.17), so this has little effect.
3. **They describe variation, not importance.** A small share means climate differs little within this zone. It does not mean climate doesn't matter for cherries. It already restricts the analysis to the lake-moderated shoreline.
4. **Specific to this study area and these rules.** They would change with a different buffer, island handling, exclusions or normalization, and they leave out excluded and unrated land.
5. **No rescaling was done.** Stretching climate to 0–1 would rank land the same as the climate-led 50/25/25 scenario (R2), which gave nearly the same AUC. It would also redefine climate scores relative to this zone only. If the group wants climate to count more, that should be an explicit weight choice.

## How the map changed (R1 vs. original)

| Class | Original | R1 |
|---|---|---|
| Highest (≥0.90) | 54% | 53% |
| High (0.75–0.89) | 12% | 24% |
| Moderate (0.50–0.74) | 24% | 14% |
| Lower (<0.50) | 1% | 0% |
| Excluded, poor drainage | 6% | 6% |
| Not rated | 4% | 4% |

84% of scored land keeps its class, 13% moves up and 3% moves down. 85% of the upward moves are from Moderate to High, on land with good climate (mean climate score 0.97) but weaker pH or drainage. The rank correlation between the two maps is 0.90.

## Limitations

1. **Not validation.** Orchards show where cherries are grown now, shaped by history, access, ownership and water. Land without orchards is not proven unsuitable. There is no independent test set.
2. **Circularity is reduced, not removed.** The climate envelope is built from orchards; held-out rebuilding helps, but neighbouring PRISM cells are similar.
3. **Clustered evidence.** 60 orchards fall in 20 PRISM cells, and 30 sit mainly on one soil map unit.
4. **Still not selective.** At a score of 0.9 or higher, R1 covers 86% of orchard land but 56% of other zone land and 65% of nearby land. The map identifies broadly favourable land, not specific best sites.
5. **Multiple comparisons.** Four scenarios plus a 24-weighting sweep were run on the same orchards (and 9 variants yesterday), so small differences should not be over-read.
6. **Climate influence is compressed** to roughly 8–15% despite a one-third weight (see Effective influence). Not rescaled, by decision on 19 Nov.
7. **Unresolved climate formula issue:** averaging lets 424 cells with a temperature score of 0 reach a climate score of 0.5. Alternatives (lower of the two scores, or temperature as a constraint) have not been tested.
8. **Weights are a modeling assumption.** Equal thirds is an assumption, not a finding.
9. **Inherited limits:** ~800 m climate, annual tmin is not frost risk, mixed soil map units, 2020 soil release, 14.4% of orchard area outside the zone, and no slope, aspect, land cover/NDVI or irrigation layers.

## Outputs (`outputs/revised/`)

| File | Contents |
|---|---|
| `model_comparison_map.png` | Slide-ready side-by-side map: original vs. R1 |
| `suitability_revised_equal_thirds.tif` | R1 score, 0–1; NoData where excluded or not rated |
| `scenario_R2_climate_led.tif`, `scenario_R3_soil_led.tif`, `scenario_R4_climate_ph.tif` | Other scenario scores |
| `revised_model_mask.tif` | 1 scored, 2 poor drainage, 4 not rated |
| `revised_model_spec.json` | Rules, weights, factor ranges, map change summary |
| `revised_discrimination_auc.csv` | AUC and paired differences vs. climate only and vs. original |
| `weight_sensitivity.csv` | 24-weighting sweep: AUC and map stability |
| `effective_weights.csv` | Nominal vs. effective influence of each factor |
| `map_class_shares.csv`, `revised_selectivity_by_cutoff.csv` | Class shares and selectivity at cutoffs |

Verification: `16_verify_revised.py`, 13 checks, all pass. Checksums confirm all 105 earlier project files are unchanged.
