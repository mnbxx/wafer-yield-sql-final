"""Test the KGD risk method on fake wafers where I know which passing dies are bad.

    python make_synthetic_kgd.py
    python make_synthetic_kgd.py --write-pkl fake.pkl   # also save fake data in LSWMD format

Fake wafers have clustered defects (random wafer-level factor, more loss near the edge,
a few random blobs). A bad die fails sort except with probability eps (eps x edge_mult on
the outermost ring). Those escapes are what the real data can't show.
"""
import argparse

import numpy as np
import pandas as pd

import kgd_lib as K


def make_wafer(rng, diam=44, d0=0.05, edge_amp=3.0, gamma_shape=2.0, eps=0.05, edge_mult=1.0):
    n = diam + 2
    yy, xx = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2
    r = np.hypot(yy - c, xx - c) / (diam / 2)
    die = r <= 1.0

    lam = d0 * (1 + edge_amp * np.exp((r - 1) / 0.08))
    for _ in range(rng.poisson(0.8)):
        cy, cx = rng.uniform(c - diam / 2.5, c + diam / 2.5, 2)
        s = rng.uniform(1.5, 4.0)
        lam = lam + rng.uniform(0.5, 3.0) * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * s * s))
    g = rng.gamma(gamma_shape, 1 / gamma_shape)
    bad = die & (rng.random((n, n)) < 1 - np.exp(-lam * g))

    ring = K.die_features(die.astype(np.uint8))["edge_ring"]
    eps_map = np.full((n, n), eps)
    rr, cc = np.nonzero(die)
    eps_map[rr[ring == 1], cc[ring == 1]] = min(eps * edge_mult, 0.95)
    escaped = bad & (rng.random((n, n)) < eps_map)

    wmap = np.zeros((n, n), dtype=np.uint8)
    wmap[die] = 1
    wmap[bad & ~escaped] = 2
    return wmap, escaped


def make_set(seed, n_lots=120, wafers_per_lot=5, **kw):
    rng = np.random.default_rng(seed)
    maps, esc, lots, widx = [], [], [], []
    for li in range(n_lots):
        for wi in range(wafers_per_lot):
            m, e = make_wafer(rng, **kw)
            maps.append(m)
            esc.append(e)
            lots.append(f"lot{li:04d}")
            widx.append(wi + 1)
    wafers = pd.DataFrame({"lot": lots, "wafer_index": widx, "wafer_map": maps, "label": ""})
    die = K.build_die_table(wafers)
    # same order as build_die_table (np.nonzero of each map)
    die["truth_escape"] = np.concatenate([e[np.nonzero(m > 0)] for m, e in zip(maps, esc)]).astype(np.int8)
    return wafers, die


def brute_force(wmap):
    # slow version of die_features for checking
    w = np.asarray(wmap)
    H, Wd = w.shape
    out = []
    for i in range(H):
        for j in range(Wd):
            if w[i, j] == 0:
                continue
            nf = 0
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    if (di or dj) and 0 <= i + di < H and 0 <= j + dj < Wd and w[i + di, j + dj] == 2:
                        nf += 1
            ring = 1
            while all(0 <= i + di < H and 0 <= j + dj < Wd and w[i + di, j + dj] > 0
                      for di in range(-ring, ring + 1) for dj in range(-ring, ring + 1)):
                ring += 1
            out.append((nf, ring))
    return np.array(out)


def calib(die_pass, risk, by):
    t = pd.DataFrame({by: die_pass[by].values, "pred": risk, "true": die_pass["truth_escape"].values})
    g = t.groupby(by).agg(n_pass=("pred", "size"), pred_rate=("pred", "mean"),
                          true_rate=("true", "mean"), true_escapes=("true", "sum")).reset_index()
    g["pred/true"] = g["pred_rate"] / g["true_rate"].replace(0, np.nan)
    return g


def to_md(df):
    cols = list(df.columns)
    rows = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        rows.append("| " + " | ".join(f"{v:.4g}" if isinstance(v, float) else str(v) for v in r.values) + " |")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--write-pkl", default=None)
    ap.add_argument("--out", default="synthetic_checks_kgd.md")
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    res, extra = [], []

    # 1) features
    m, _ = make_wafer(np.random.default_rng(1), diam=14, d0=0.4)
    f = K.die_features(m)
    bf = brute_force(m)
    ok = np.array_equal(f["nbr_fail"], bf[:, 0]) and np.array_equal(f["edge_ring"], bf[:, 1])
    res.append(("edge ring and neighbor count match a brute-force loop", ok, f"{len(bf)} dies"))

    # 2) predicted vs true escape rate, correct eps
    eps = 0.05
    wafers, die = make_set(args.seed, eps=eps, edge_mult=1.0)
    p, *_ = K.cross_fit_p_obs(die, args.seed)
    is_pass = die["fail"].values == 0
    dp = die[is_pass].reset_index(drop=True)
    risk = K.latent_risk(p[is_pass], dp["ring_b"].values, eps, 1.0)
    cr, cn = calib(dp, risk, "ring_b"), calib(dp, risk, "nbr_b")
    big = pd.concat([cr[cr.true_escapes >= 30], cn[cn.true_escapes >= 30]])
    ok = big["pred/true"].between(0.75, 1.33).all()
    res.append(("predicted escape rate vs true, by ring and by neighbors", ok,
                f"pred/true {big['pred/true'].min():.2f} to {big['pred/true'].max():.2f} ({len(big)} groups), "
                f"{len(die):,} dies, {int(dp['truth_escape'].sum())} true escapes"))
    extra += ["By edge ring:", "", to_md(cr), "", "By failing neighbors:", "", to_md(cn), ""]

    # 3) outer ring really escapes 3x
    _, die3 = make_set(args.seed + 1, eps=eps, edge_mult=3.0)
    p3, *_ = K.cross_fit_p_obs(die3, args.seed)
    is_pass3 = die3["fail"].values == 0
    dp3 = die3[is_pass3].reset_index(drop=True)
    outer = dp3["ring_b"].values == 1
    true_outer = dp3["truth_escape"].values[outer].mean()
    r1 = K.latent_risk(p3[is_pass3], dp3["ring_b"].values, eps, 1.0)[outer].mean() / true_outer
    r3 = K.latent_risk(p3[is_pass3], dp3["ring_b"].values, eps, 3.0)[outer].mean() / true_outer
    ok = r1 < 0.5 and 0.75 <= r3 <= 1.33
    res.append(("outer ring escapes 3x: wrong vs right assumption", ok,
                f"outer ring pred/true {r1:.2f} with x1, {r3:.2f} with x3"))

    # 4) formula vs stacking the real bad dies
    W = die["wafer_id"].nunique()
    q = 1 - risk
    formula = K.stack_metrics(q, W, 8, 0.999)["good_stacks_per_wafer"]
    sims = K.monte_carlo_random(q, W, 8, 0.999, 30, rng, truth_bad=dp["truth_escape"].values.astype(bool))
    rel = sims.mean() / formula - 1
    res.append(("good stacks per wafer: formula vs stacking true bad dies", abs(rel) < 0.03,
                f"{formula:.3f} vs {sims.mean():.3f} ({rel:+.2%})"))

    # 5) dies next to 2+ fails have more escapes
    near = dp["nbr_fail"].values >= 2
    a, b = dp["truth_escape"].values[near].mean(), dp["truth_escape"].values[~near].mean()
    res.append(("dies next to 2+ failing dies hold more escapes", a > 1.5 * b,
                f"{a:.4f} vs {b:.4f} ({a / b:.1f}x), {near.mean():.1%} of passing dies"))

    # 6) tiered >= random
    t = K.stack_metrics(q, W, 12, 0.999, tiered=True)["good_stacks_per_wafer"]
    rd = K.stack_metrics(q, W, 12, 0.999)["good_stacks_per_wafer"]
    res.append(("tiered stacking >= random stacking", t >= rd - 1e-12, f"12-high {t:.3f} vs {rd:.3f}"))

    lines = ["# Checks on synthetic wafers", "",
             f"seed {args.seed}, escape fraction {eps}", "",
             "| # | check | result | detail |", "|---|---|---|---|"]
    lines += [f"| {i} | {n} | {'pass' if ok else 'FAIL'} | {d} |" for i, (n, ok, d) in enumerate(res, 1)]
    lines += ["", *extra]
    with open(args.out, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    for i, (n, ok, d) in enumerate(res, 1):
        print(f"{i}. {'pass' if ok else 'FAIL'}  {n}  ({d})")

    if args.write_pkl:
        pd.DataFrame({
            "waferMap": wafers["wafer_map"].values,
            "dieSize": [float((m > 0).sum()) for m in wafers["wafer_map"]],
            "lotName": wafers["lot"].values,
            "waferIndex": wafers["wafer_index"].astype(float).values,
            "trianTestLabel": [np.array([["Training"]])] * len(wafers),
            "failureType": [np.array([["none"]])] * len(wafers),
        }).to_pickle(args.write_pkl)
        print(f"saved {args.write_pkl}")

    if not all(ok for _, ok, _ in res):
        raise SystemExit("a check failed")


if __name__ == "__main__":
    main()
