# Soil scoring criteria

**Status: final criteria, used in the four-factor model (`docs/four_factor_model.md`) and in the earlier models.** Only the pH 6.0–7.0 ideal range and the two ends of the drainage scale come from published guidance; the other values are modeling assumptions, marked below. None of these criteria is independently validated for Flathead Lake.

## Published evidence

| Source | What it supports |
|---|---|
| Long et al., *Sweet Cherry Orchard Establishment in the Pacific Northwest*, OSU Extension PNW 642 | Ideal soil pH of 6.0–7.0; cherries prefer light, well-drained soils |
| University of Kentucky, *Sweet Cherries* crop profile | Well-drained soil is required; trees generally do not survive on heavy, poorly drained soils |
| Montana State University Extension, *Growing Fruit Trees in Montana* (EB0222) | Good orchard sites have well-drained, deep soil (general tree fruit, Montana) |

## Criteria

**pH** (0–50 cm, 1:1 water)

| pH | Score | Basis |
|---|---|---|
| 6.0–7.0 | 1.0 | PNW 642 ideal range |
| 5.0 to 6.0, and 7.0 to 8.0 | Falls linearly to 0 | **Assumption:** one pH unit of tolerance. No source gives this slope |
| ≤ 5.0 or ≥ 8.0 | 0 | **Assumption** |

**Drainage** (SSURGO `drclassdcd`)

| Class | Score | Basis | Share of study area |
|---|---|---|---|
| Well drained | 1.0 | Sources | 78.1% |
| Moderately well drained | 0.7 | **Assumption** | 3.5% |
| Somewhat excessively drained | 0.7 | **Assumption:** light soil, irrigation can compensate | 4.1% |
| Excessively drained | 0.4 | **Assumption:** droughty | 4.8% |
| Somewhat poorly drained | 0.2 | **Assumption** | 0.1% |
| Poorly / very poorly drained | 0 | Sources | 5.6% |
| No class (water, fill, some others) | Not rated | No data | 3.8% |

The source-backed parts are the two ends of each scale. The values in between are assumptions and should be presented that way.

## How the criteria compare with orchards

The criteria come from published guidance, not from the orchards, so comparing them with orchards is not circular. Share of land that is well drained with pH in the stated range:

| Test | Orchard land | Other east-shore land | All other zone land |
|---|---|---|---|
| pH 6.0–7.0 (used) | 77.6% | 69.6% | 39.1% |
| pH 6.0–7.2 | 78.3% | 69.6% | 52.8% |
| pH 6.0–7.5 | 78.3% | 69.6% | 60.8% |
| pH 5.5–7.5 | 86.6% | 87.2% | 61.8% |
| pH 6.0–6.8 | 57.0% | 35.4% | 18.2% |
| Well drained, any pH | 87.6% | 93.2% | 78.0% |

**Reading it:** orchards are on favourable soil, and the east shore in general is favourable. Soil does not separate orchard parcels from their east-shore neighbours. Drainage alone barely separates anything, because 78% of the zone is well drained. pH does most of the lake-wide separation, and that result depends on the upper limit.

## Choices used in the final model

1. **pH:** ideal range 6.0–7.0 (published). The 6.0–7.5 result is reported only as a sensitivity test.
2. **Tolerance outside the ideal:** one pH unit (modeling assumption).
3. **Drainage values:** the table above; the middle values are modeling assumptions.
4. **How soil is used:** poorly and very poorly drained land is excluded outright (score 0), matching the sources, which describe poor drainage as disqualifying. The remaining land is scored, and drainage and pH each carry 25% of the four-factor score.
5. **Climate:** enters the final model as a weighted factor. (The 18 Nov model used climate only as a pass/fail check; that model is superseded.)
