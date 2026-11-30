"""
Step 14 - Three-factor model (19 Nov; superseded by the four-factor model): climate in the score.

Changes from step 11 (step 11 and its outputs are untouched):
  * Climate is a weighted factor, not a pass/fail gate (the gate removed no land).
  * Poorly / very poorly drained land is still excluded (score 0); unrated land is the same.
  * Normalization of every factor is unchanged (climate envelope, pH trapezoid, drainage lookup).

Scenarios were fixed BEFORE results were computed (no source gives weights):
  R1 equal thirds | R2 climate-led 50/25/25 | R3 soil-led 25/37.5/37.5
  R4 climate + pH only (drainage as exclusion only)
A weight sweep tests sensitivity. The recommended model is chosen on reasoning, not top AUC.

Evaluation identical to step 11: held-out AUC per orchard (climate envelope rebuilt without the
orchard's PRISM cell), two backgrounds, bootstrap of 20 PRISM-cell groups (seed 392).
Agreement with existing orchards is NOT validation.

Outputs: outputs/revised/ only.
"""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from scipy.stats import spearmanr

import config as C
import scoring

spec = importlib.util.spec_from_file_location("m", Path(__file__).with_name("11_combined_model.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

OUT = C.ROOT / "outputs" / "revised"
ORIGINAL = M.PRIMARY
RECOMMENDED = "R1 Equal: climate 1/3, drainage 1/3, pH 1/3"
SCENARIOS = {
    RECOMMENDED: (1 / 3, 1 / 3, 1 / 3),
    "R2 Climate-led: 50 / 25 / 25": (0.5, 0.25, 0.25),
    "R3 Soil-led: 25 / 37.5 / 37.5": (0.25, 0.375, 0.375),
    "R4 Climate 50 / pH 50 (drainage as exclusion only)": (0.5, 0, 0.5),
}
SWEEP = [
    (c, (1 - c) * s, (1 - c) * (1 - s)) for c in (0.1, 0.2, 0.3, 1 / 3, 0.4, 0.5, 0.6, 0.7) for s in (0.3, 0.5, 0.7)
]
BINS = [0.5, 0.75, 0.9]


def revised_score(d, w, prm):
    """c x climate + d x drainage + p x pH; poorly drained land = 0; NaN where unrated."""
    c, dw, pw = w
    clim = M.climate_score(d, prm)
    D, P = d.drain_score.to_numpy(float), M.ph_score(d.ph.to_numpy(float))
    s = c * clim + dw * np.nan_to_num(D, nan=0) * (~np.isnan(D)) + pw * P
    s = np.where(np.isnan(D) & ~d.poor.to_numpy(bool), np.nan, s)
    return np.where(d.poor.to_numpy(bool), 0, s)


def score_fn(name):
    """Return a scoring function f(cells, climate_params) for a scenario name, weight tuple or step-11 model."""
    if name in SCENARIOS:
        return lambda d, prm: revised_score(d, SCENARIOS[name], prm)
    if isinstance(name, tuple):
        return lambda d, prm: revised_score(d, name, prm)
    return lambda d, prm: M.model_score(d, name, prm)


def heldout(rows, fn, bg, present, groups, cells):
    """Held-out AUC per orchard: rebuild the climate envelope without each orchard's PRISM cell."""
    parts = []
    for g in sorted(set(groups.reindex(present))):
        prm = scoring.envelope(cells[cells.prism_cell != g])
        a = M.orchard_auc(rows, fn(rows, prm), bg)
        parts.append(a.reindex([i for i in present if groups[i] == g]))
    return pd.concat(parts).reindex(present)


def main():
    """Build the three-factor scenarios, evaluate them, and write rasters and tables."""
    OUT.mkdir(parents=True, exist_ok=True)
    px, shape, prof = M.load_pixels()
    pts, cells = scoring.orchard_cells()
    full = scoring.envelope(cells)
    unrated = (px.drain_score.isna() | px.ph.isna()) & ~px.poor
    cls = np.select([unrated, px.poor], [4, 2], 1)  # same land classes as step 11 (no climate-gate class)

    # ---- map layers for every scenario; recommended one is the headline raster
    layers = {}
    for name in SCENARIOS:
        s = revised_score(px, SCENARIOS[name], full)
        layers[name] = np.where(cls == 1, s, np.nan)
    orig = M.model_score(px, ORIGINAL, full)
    layers[ORIGINAL] = np.where(cls == 1, orig, np.nan)
    tag = {
        RECOMMENDED: "suitability_revised_equal_thirds.tif",
        "R2 Climate-led: 50 / 25 / 25": "scenario_R2_climate_led.tif",
        "R3 Soil-led: 25 / 37.5 / 37.5": "scenario_R3_soil_led.tif",
        "R4 Climate 50 / pH 50 (drainage as exclusion only)": "scenario_R4_climate_ph.tif",
    }
    for name, fn in tag.items():
        a = np.full(shape, np.nan, dtype="float32")
        a[px.r, px.c] = layers[name]
        with rasterio.open(OUT / fn, "w", **{**prof, "dtype": "float32", "nodata": np.nan}) as o:
            o.write(a, 1)
            o.update_tags(status="three-factor scenario (superseded); not validated", weights=str(SCENARIOS[name]))
    mask = np.zeros(shape, dtype="uint8")
    mask[px.r, px.c] = cls
    with rasterio.open(OUT / "revised_model_mask.tif", "w", **{**prof, "dtype": "uint8", "nodata": 0}) as o:
        o.write(mask, 1)
        o.update_tags(classes=json.dumps({1: "scored", 2: "excluded: poorly or very poorly drained", 4: "not rated"}))

    # ---- evaluation on the same rated land and backgrounds as step 11
    rated = px[cls != 4]
    rows = (
        rated.groupby(["oid", "cid", "mukey", "ppt_mm", "tmin_c", "local"], dropna=False)
        .agg(n=("r", "size"), ph=("ph", "first"), drain_score=("drain_score", "first"), poor=("poor", "first"))
        .reset_index()
    )
    groups = pts.set_index("orchard_id").prism_cell
    present = sorted(set(rows.oid[rows.oid > 0]))
    bgs = {
        "all other zone land": rows.oid.to_numpy() == 0,
        "local land within 2 km of an orchard": (rows.oid.to_numpy() == 0) & rows.local.to_numpy(),
    }
    names = ["Climate only", ORIGINAL, *SCENARIOS]
    ho, app = {}, {}
    for n in names:
        for b, bg in bgs.items():
            ho[(n, b)] = heldout(rows, score_fn(n), bg, present, groups, cells)
            app[(n, b)] = M.orchard_auc(rows, score_fn(n)(rows, full), bg).reindex(present).mean()

    rng = np.random.default_rng(392)
    gv = groups.reindex(present).to_numpy()
    uniq = np.unique(gv)
    idx = {g: np.nonzero(gv == g)[0] for g in uniq}
    draws = [np.concatenate([idx[g] for g in rng.choice(uniq, uniq.size)]) for _ in range(M.BOOT)]

    def ci(v):
        """95% percentile interval of bootstrap values."""
        return np.percentile(v, 2.5), np.percentile(v, 97.5)

    res = []
    for n in names:
        for b in bgs:
            a = ho[(n, b)].to_numpy()
            cl = ho[("Climate only", b)].to_numpy()
            og = ho[(ORIGINAL, b)].to_numpy()
            r = {"model": n, "background": b, "apparent_auc": app[(n, b)], "heldout_auc": a.mean()}
            r["auc_ci_low"], r["auc_ci_high"] = ci([a[i].mean() for i in draws])
            r["diff_vs_climate"] = (a - cl).mean()
            r["diff_vs_climate_ci_low"], r["diff_vs_climate_ci_high"] = ci([(a - cl)[i].mean() for i in draws])
            r["diff_vs_original"] = (a - og).mean()
            r["diff_vs_original_ci_low"], r["diff_vs_original_ci_high"] = ci([(a - og)[i].mean() for i in draws])
            res.append(r)
    res = pd.DataFrame(res).round(3)
    res.to_csv(OUT / "revised_discrimination_auc.csv", index=False)

    # ---- weight sensitivity sweep (held-out AUC, no bootstrap) and map stability vs recommended
    ok = cls == 1
    rec = layers[RECOMMENDED][ok]
    rec_bin = np.digitize(rec, BINS)
    sw = []
    for w in SWEEP:
        s = revised_score(px, w, full)[ok]
        row = {
            "w_climate": round(w[0], 3),
            "w_drainage": round(w[1], 3),
            "w_ph": round(w[2], 3),
            "spearman_vs_recommended": spearmanr(s, rec).statistic,
            "pct_land_same_map_class_as_recommended": 100 * (np.digitize(s, BINS) == rec_bin).mean(),
            "pct_land_score_at_least_0.9": 100 * (s >= 0.9 - 1e-9).mean(),
        }
        for b, bg in bgs.items():
            row[f"heldout_auc_{'zone' if b.startswith('all') else 'local'}"] = heldout(
                rows, score_fn(w), bg, present, groups, cells
            ).mean()
        sw.append(row)
    sw = pd.DataFrame(sw).round(3)
    sw.to_csv(OUT / "weight_sensitivity.csv", index=False)

    # ---- effective influence: nominal weight x spread of the factor on scored land
    sl = px[ok]
    comp = {
        "climate": M.climate_score(sl, full),
        "drainage": sl.drain_score.to_numpy(float),
        "pH": M.ph_score(sl.ph.to_numpy(float)),
    }
    eff = []
    for name, w in SCENARIOS.items():
        contrib = {k: wt * np.std(comp[k]) for k, wt in zip(comp, w)}
        tot = sum(contrib.values())
        eff.append(
            {
                "model": name,
                **{f"nominal_{k}": round(wt, 3) for k, wt in zip(comp, w)},
                **{f"effective_{k}_pct": round(100 * v / tot, 1) for k, v in contrib.items()},
            }
        )
    eff = pd.DataFrame(eff)
    eff.to_csv(OUT / "effective_weights.csv", index=False)
    factor = {k: {"min": float(np.min(v)), "max": float(np.max(v)), "sd": float(np.std(v))} for k, v in comp.items()}

    # ---- map comparison: class shares and change between original and recommended
    def shares(a):
        """Percent of the study area in each display class for a score array."""
        z = np.where(cls == 1, np.digitize(np.nan_to_num(a, nan=0), BINS) + 1, np.where(cls == 2, 5, 6))
        return pd.Series(z).value_counts(normalize=True).reindex(range(1, 7), fill_value=0).mul(100).round(1)

    lab = [
        "Lower <0.50",
        "Moderate 0.50-0.74",
        "High 0.75-0.89",
        "Highest >=0.90",
        "Excluded poor drainage",
        "Not rated",
    ]
    comp_tab = pd.DataFrame(
        {
            "class": lab,
            "original_pct_zone": shares(layers[ORIGINAL]).values,
            "recommended_pct_zone": shares(layers[RECOMMENDED]).values,
        }
    )
    comp_tab.to_csv(OUT / "map_class_shares.csv", index=False)
    ob, rb = np.digitize(layers[ORIGINAL][ok], BINS), rec_bin
    change = {
        "pct_scored_land_moved_down_a_class": round(100 * (rb < ob).mean(), 1),
        "pct_scored_land_same_class": round(100 * (rb == ob).mean(), 1),
        "pct_scored_land_moved_up_a_class": round(100 * (rb > ob).mean(), 1),
        "spearman_original_vs_recommended": round(float(spearmanr(layers[ORIGINAL][ok], rec).statistic), 3),
    }

    # ---- selectivity at cutoffs (orchard land vs background land captured)
    r0 = rows.assign(**{f"s{i}": score_fn(n)(rows, full) for i, n in enumerate(names)})
    w0 = r0[r0.oid > 0].copy()
    w0["wt"] = w0.n / w0.groupby("oid").n.transform("sum")
    hit = []
    for i, n in enumerate(names):
        for cut in (0.75, 0.85, 0.9):
            for b, bg in bgs.items():
                hit.append(
                    {
                        "model": n,
                        "score_at_least": cut,
                        "background": b,
                        "orchard_pct": round(w0.wt[w0[f"s{i}"] >= cut - 1e-9].sum() / w0.oid.nunique() * 100, 1),
                        "background_pct": round(r0.n[bg & (r0[f"s{i}"] >= cut - 1e-9)].sum() / r0.n[bg].sum() * 100, 1),
                    }
                )
    pd.DataFrame(hit).to_csv(OUT / "revised_selectivity_by_cutoff.csv", index=False)

    spec_out = {
        "status": "Three-factor model (superseded by the four-factor model); "
        "weights are a modeling assumption; not validated",
        "recommended": RECOMMENDED,
        "scenarios": {k: dict(zip(("climate", "drainage", "pH"), v)) for k, v in SCENARIOS.items()},
        "rules": [
            "not rated if drainage or pH missing (unless poorly drained) - unchanged",
            "poorly and very poorly drained land excluded (score 0) - unchanged",
            "no climate pass/fail gate; climate is a weighted factor",
            "score = w_c x climate + w_d x drainage + w_p x pH",
        ],
        "normalization": "unchanged from step 11 (see outputs/combined/model_spec.json)",
        "factor_range_on_scored_land": factor,
        "map_change_original_to_recommended": change,
    }
    (OUT / "revised_model_spec.json").write_text(json.dumps(spec_out, indent=2))

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(
        res[
            [
                "model",
                "background",
                "apparent_auc",
                "heldout_auc",
                "auc_ci_low",
                "auc_ci_high",
                "diff_vs_climate",
                "diff_vs_climate_ci_low",
                "diff_vs_climate_ci_high",
                "diff_vs_original",
                "diff_vs_original_ci_low",
                "diff_vs_original_ci_high",
            ]
        ].to_string(index=False)
    )
    print(sw.to_string(index=False))
    print(eff.to_string(index=False))
    print(json.dumps(factor, indent=1))
    print(comp_tab.to_string(index=False))
    print(change)
    print(pd.DataFrame(hit).query("score_at_least == .9").to_string(index=False))


if __name__ == "__main__":
    main()
