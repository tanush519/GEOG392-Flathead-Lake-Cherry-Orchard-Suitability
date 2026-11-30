"""
Step 22 - Task 13: four-factor model (climate, drainage, pH, slope at 25% each).

Unchanged from the three-factor model (step 14, R1 equal thirds):
  * poorly / very poorly drained land excluded (score 0); missing drainage or pH = not rated;
  * climate, drainage and pH normalization; held-out climate envelopes; backgrounds; bootstrap.
Added: slope score from step 19 (1 at 4-8%, 0.75 at 0% and 10%, 0 at >=25%), unchanged.
Slope exists for every study cell, so scored, excluded and unrated land is identical to R1.

Pre-specified sensitivity: same model, but land steeper than 25% is excluded (score 0).
Equal weights are final for this project and are a modeling assumption. Agreement with orchards is not validation.
Outputs: outputs/four_factor/ only.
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

HERE = Path(__file__).parent


def load(f):
    """Import a numbered step script (e.g. 14_revised_model.py) as a module."""
    s = importlib.util.spec_from_file_location(f[:2], HERE / f)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


R = load("14_revised_model.py")
SL = load("19_slope_analysis.py")
M = R.M

OUT = C.ROOT / "outputs" / "four_factor"
THREE = R.RECOMMENDED  # "R1 Equal: climate 1/3, drainage 1/3, pH 1/3"
FOUR = "F1 Four-factor: climate, drainage, pH, slope 1/4 each"
FOUR_X25 = "F2 Four-factor + exclude slope >25%"
SLOPE_ONLY = "Slope only (reference)"
W = 0.25
STEEP_PCT = 25
BINS = [0.5, 0.75, 0.9]


def four_score(d, prm, exclude_steep=False):
    """0.25 x (climate + drainage + pH + slope); poor drainage = 0; NaN where unrated."""
    base = R.revised_score(d, (W, W, W), prm)  # climate, drainage, pH terms + exclusion + NaN rules
    s = np.where(d.poor.to_numpy(bool), 0, base + W * d.slope_score.to_numpy(float))
    if exclude_steep:
        s = np.where(d.slope_pct.to_numpy(float) >= STEEP_PCT, 0, s)
    return s


def fn(name):
    """Return the scoring function f(cells, climate_params) for a model name."""
    if name == FOUR:
        return lambda d, prm: four_score(d, prm)
    if name == FOUR_X25:
        return lambda d, prm: four_score(d, prm, True)
    if name == SLOPE_ONLY:
        return lambda d, prm: d.slope_score.to_numpy(float)
    return R.score_fn(name)


def main():
    """Build the four-factor model and sensitivity rasters, evaluate them, and write all tables."""
    OUT.mkdir(parents=True, exist_ok=True)
    px, shape, prof = M.load_pixels()
    with rasterio.open(C.PROCESSED / "slope_deg_30m.tif") as s:
        slope = s.read(1)
    px["slope_deg"] = slope[px.r, px.c].astype(float)
    px["slope_pct"] = SL.pct(px.slope_deg)
    px["slope_score"] = SL.slope_score(px.slope_deg)
    assert px.slope_score.notna().all()
    pts, cells = scoring.orchard_cells()
    full = scoring.envelope(cells)
    unrated = (px.drain_score.isna() | px.ph.isna()) & ~px.poor
    cls = np.select([unrated, px.poor], [4, 2], 1)
    steep = px.slope_pct.to_numpy() >= STEEP_PCT

    # ---- rasters
    def write(name, vals, tags):
        """Write cell values to a float32 GeoTIFF on the analysis grid with metadata tags."""
        a = np.full(shape, np.nan, "float32")
        a[px.r, px.c] = vals
        with rasterio.open(OUT / name, "w", **{**prof, "dtype": "float32", "nodata": np.nan}) as o:
            o.write(a, 1)
            o.update_tags(**tags)

    f1 = four_score(px, full)
    write(
        "suitability_four_factor.tif",
        np.where(cls == 1, f1, np.nan),
        {
            "status": "Four-factor model; equal weights (modeling assumption); not independently validated",
            "weights": "climate .25, drainage .25, pH .25, slope .25",
        },
    )
    write(
        "sensitivity_exclude_slope_over_25pct.tif",
        np.where((cls == 1) & ~steep, f1, np.nan),
        {"status": "Sensitivity test only: four-factor with land >=25% slope excluded"},
    )
    mask = np.zeros(shape, "uint8")
    mask[px.r, px.c] = cls
    with rasterio.open(OUT / "four_factor_mask.tif", "w", **{**prof, "dtype": "uint8", "nodata": 0}) as o:
        o.write(mask, 1)
        o.update_tags(classes=json.dumps({1: "scored", 2: "excluded: poorly or very poorly drained", 4: "not rated"}))

    # ---- evaluation: same rated land and backgrounds as steps 11 and 14 (slope added to the grouping key)
    rows = (
        px[cls != 4]
        .groupby(["oid", "cid", "mukey", "ppt_mm", "tmin_c", "local", "slope_deg"], dropna=False)
        .agg(
            n=("r", "size"),
            ph=("ph", "first"),
            drain_score=("drain_score", "first"),
            poor=("poor", "first"),
            slope_pct=("slope_pct", "first"),
            slope_score=("slope_score", "first"),
        )
        .reset_index()
    )
    groups = pts.set_index("orchard_id").prism_cell
    present = sorted(set(rows.oid[rows.oid > 0]))
    bgs = {
        "all other zone land": rows.oid.to_numpy() == 0,
        "local land within 2 km of an orchard": (rows.oid.to_numpy() == 0) & rows.local.to_numpy(),
    }
    names = ["Climate only", THREE, FOUR, FOUR_X25, SLOPE_ONLY]
    ho = {(n, b): R.heldout(rows, fn(n), bg, present, groups, cells) for n in names for b, bg in bgs.items()}
    app = {
        (n, b): M.orchard_auc(rows, fn(n)(rows, full), bg).reindex(present).mean()
        for n in names
        for b, bg in bgs.items()
    }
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
            a, cl, th = (ho[(k, b)].to_numpy() for k in (n, "Climate only", THREE))
            r = {"model": n, "background": b, "apparent_auc": app[(n, b)], "heldout_auc": a.mean()}
            r["auc_ci_low"], r["auc_ci_high"] = ci([a[i].mean() for i in draws])
            r["diff_vs_three_factor"] = (a - th).mean()
            r["diff_vs_three_ci_low"], r["diff_vs_three_ci_high"] = ci([(a - th)[i].mean() for i in draws])
            r["diff_vs_climate"] = (a - cl).mean()
            r["diff_vs_climate_ci_low"], r["diff_vs_climate_ci_high"] = ci([(a - cl)[i].mean() for i in draws])
            res.append(r)
    res = pd.DataFrame(res).round(3)
    res.to_csv(OUT / "four_factor_discrimination_auc.csv", index=False)

    # ---- factor influence on scored land
    ok = cls == 1
    sl = px[ok]
    comp = {
        "climate": M.climate_score(sl, full),
        "drainage": sl.drain_score.to_numpy(float),
        "pH": M.ph_score(sl.ph.to_numpy(float)),
        "slope": sl.slope_score.to_numpy(float),
    }
    X = np.column_stack(list(comp.values())) * W
    cov = np.cov(X.T)
    sd = X.std(0)
    infl = pd.DataFrame(
        {
            "factor": list(comp),
            "nominal_weight": W,
            "score_mean": [v.mean() for v in comp.values()],
            "score_sd": [v.std() for v in comp.values()],
            "influence_weight_x_sd_pct": 100 * sd / sd.sum(),
            "influence_variance_share_pct": 100 * cov.sum(1) / cov.sum(),
        }
    ).round(3)
    infl.to_csv(OUT / "factor_influence.csv", index=False)
    corr = pd.DataFrame(np.corrcoef(X.T), index=list(comp), columns=list(comp)).round(3)
    corr.to_csv(OUT / "factor_correlation.csv")

    # ---- score distribution and map change (three- vs four-factor), same land
    three = R.revised_score(px, (1 / 3, 1 / 3, 1 / 3), full)

    def shares(s, extra_excl=None):
        """Percent of the study area in each display class (optionally with steep land as a separate class)."""
        z = np.where(cls == 1, np.digitize(np.nan_to_num(s, nan=0), BINS) + 1, np.where(cls == 2, 5, 6))
        if extra_excl is not None:
            z = np.where((cls == 1) & extra_excl, 7, z)
        return pd.Series(z).value_counts(normalize=True).reindex(range(1, 8), fill_value=0).mul(100).round(1).values

    lab = [
        "Lower <0.50",
        "Moderate 0.50-0.74",
        "High 0.75-0.89",
        "Highest >=0.90",
        "Excluded poor drainage",
        "Not rated",
        "Excluded slope >=25% (sensitivity only)",
    ]
    dist = pd.DataFrame(
        {
            "class": lab,
            "three_factor_pct_zone": shares(three),
            "four_factor_pct_zone": shares(f1),
            "four_factor_excl25_pct_zone": shares(f1, steep),
        }
    )
    dist.to_csv(OUT / "score_distribution_comparison.csv", index=False)
    tb, fb = np.digitize(three[ok], BINS), np.digitize(f1[ok], BINS)
    stats = {
        k: {
            "mean": float(v[ok].mean()),
            "median": float(np.median(v[ok])),
            "p10": float(np.percentile(v[ok], 10)),
            "p90": float(np.percentile(v[ok], 90)),
            "min": float(v[ok].min()),
            "max": float(v[ok].max()),
        }
        for k, v in (("three_factor", three), ("four_factor", f1))
    }
    change = {
        "pct_scored_land_down_a_class": round(100 * float((fb < tb).mean()), 1),
        "pct_scored_land_same_class": round(100 * float((fb == tb).mean()), 1),
        "pct_scored_land_up_a_class": round(100 * float((fb > tb).mean()), 1),
        "spearman_three_vs_four": round(float(spearmanr(three[ok], f1[ok]).statistic), 3),
        "pct_scored_land_slope_over_25pct": round(100 * float(steep[ok].mean()), 1),
        "pct_highest_three_that_stay_highest": round(100 * float((fb[tb == 3] == 3).mean()), 1),
    }

    # ---- selectivity and orchard scores
    r0 = rows.assign(**{f"s{i}": fn(n)(rows, full) for i, n in enumerate(names)})
    w0 = r0[r0.oid > 0].copy()
    w0["wt"] = w0.n / w0.groupby("oid").n.transform("sum")
    hit = []
    for i, n in enumerate(names[:4]):
        for cut in (0.6, 0.7, 0.75, 0.8, 0.9):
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
    pd.DataFrame(hit).to_csv(OUT / "four_factor_selectivity_by_cutoff.csv", index=False)
    po = px[px.oid > 0].assign(three=three[px.oid.to_numpy() > 0], four=f1[px.oid.to_numpy() > 0])
    op = (
        po.groupby("oid")
        .agg(
            cells_in_zone=("r", "size"),
            mean_three_factor=("three", "mean"),
            mean_four_factor=("four", "mean"),
            mean_slope_score=("slope_score", "mean"),
        )
        .round(3)
    )
    op.index.name = "orchard_id"
    op.to_csv(OUT / "orchard_scores_four_factor.csv")

    spec = {
        "status": "Four-factor model; equal weights final for this project (modeling assumption); "
        "not independently validated",
        "rules": [
            "not rated if drainage or pH missing (unless poorly drained) - unchanged",
            "poorly and very poorly drained land excluded (score 0) - unchanged",
            "score = 0.25 climate + 0.25 drainage + 0.25 pH + 0.25 slope",
        ],
        "slope_scoring": SL.SCORING,
        "sensitivity": f"land with slope >= {STEEP_PCT}% also excluded (score 0)",
        "normalization": "unchanged (outputs/combined/model_spec.json, outputs/slope/slope_scoring_spec.json)",
        "score_stats": stats,
        "map_change_three_to_four": change,
    }
    (OUT / "four_factor_spec.json").write_text(json.dumps(spec, indent=2))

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
                "diff_vs_three_factor",
                "diff_vs_three_ci_low",
                "diff_vs_three_ci_high",
                "diff_vs_climate",
                "diff_vs_climate_ci_low",
                "diff_vs_climate_ci_high",
            ]
        ].to_string(index=False)
    )
    print(infl.to_string(index=False))
    print(corr.to_string())
    print(dist.to_string(index=False))
    print(json.dumps(stats, indent=1))
    print(change)
    print(pd.DataFrame(hit).query("score_at_least in (.7, .75, .8)").to_string(index=False))
    print(op.describe().round(3).to_string())


if __name__ == "__main__":
    main()
