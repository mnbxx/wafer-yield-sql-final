"""KGD selection and stack yield from WM-811K wafer sort maps.

    python run_kgd_stack.py --pkl LSWMD.pkl --lots-file lots_200.txt

From the maps I measure how sort fail rate depends on edge ring and failing neighbors.
Escape fraction, outer ring multiplier, bond yield and stacking cost are not in the data,
so they are inputs and get swept. Results: results_kgd/*.csv and summary_kgd_stack.md.
"""
import argparse
import os
import sqlite3
import time

import numpy as np
import pandas as pd

import kgd_lib as K

HERE = os.path.dirname(os.path.abspath(__file__))
N_DIES_200_LOTS = 5_109_206   # die count of the 200 lots used in the wafer yield analysis


def floats(s):
    return [float(x) for x in s.split(",")]


def ints(s):
    return [int(x) for x in s.split(",")]


def md_table(df, fmt=None):
    fmt = fmt or {}
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        cells = []
        for c in cols:
            v = row[c]
            if c in fmt and isinstance(v, (int, float, np.integer, np.floating)) and pd.notna(v):
                cells.append(fmt[c].format(v))
            elif isinstance(v, (float, np.floating)):
                cells.append("" if pd.isna(v) else f"{v:.4g}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def get_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkl", required=True, help="LSWMD.pkl")
    ap.add_argument("--lots-file", default=None, help="one lot name per line")
    ap.add_argument("--n-lots", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results_kgd")
    ap.add_argument("--db", default="kgd_die.db", help="sqlite file, '' to skip")
    # assumptions (swept)
    ap.add_argument("--eps", type=floats, default=floats("0.002,0.005,0.01,0.02,0.05,0.1"),
                    help="fraction of bad dies that pass sort")
    ap.add_argument("--edge-mult", type=floats, default=floats("1,2,3"),
                    help="escape multiplier for the outermost ring")
    ap.add_argument("--stack", type=ints, default=ints("8,12"))
    ap.add_argument("--y-bond", type=floats, default=floats("0.999,0.995"), help="yield per bond")
    ap.add_argument("--overhead", type=floats, default=floats("0,4,16"),
                    help="cost of one stacking run (base die, bonding, stack test) in core-die units")
    # baseline case
    ap.add_argument("--base-eps", type=float, default=0.01)
    ap.add_argument("--base-edge-mult", type=float, default=1.0)
    ap.add_argument("--base-y-bond", type=float, default=0.999)
    ap.add_argument("--base-overhead", type=float, default=4.0)
    ap.add_argument("--gdbn-k", type=int, default=2, help="drop dies with >= k failing neighbors")
    ap.add_argument("--min-class-n", type=int, default=500)
    ap.add_argument("--boot", type=int, default=500)
    ap.add_argument("--mc-reps", type=int, default=20)
    return ap.parse_args()


def sql_path():
    for p in [os.path.join(HERE, "kgd_queries.sql"), os.path.join(HERE, "sql", "kgd_queries.sql")]:
        if os.path.exists(p):
            return p
    raise SystemExit("kgd_queries.sql not found")


def main():
    args = get_args()
    os.makedirs(args.out, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    t0 = time.time()

    # load
    wafers = K.select_lots(K.load_lswmd(args.pkl), args.lots_file, args.n_lots, args.seed)
    die = K.build_die_table(wafers)
    n_lots, W, n_dies = die["lot"].nunique(), die["wafer_id"].nunique(), len(die)
    print(f"{n_lots} lots, {W} wafers, {n_dies:,} dies, sort yield {1 - die['fail'].mean():.4f}")
    if n_dies != N_DIES_200_LOTS:
        print(f"note: die count is not {N_DIES_200_LOTS:,}; use --lots-file to match the earlier analysis")

    # class fail rates in SQL, checked against pandas
    sql = K.read_sql_blocks(sql_path())
    pd_rates = (die.groupby(["ring_b", "nbr_b"], observed=True)["fail"]
                   .agg(n_die="size", n_fail="sum").reset_index())
    pd_rates["p_fail"] = pd_rates["n_fail"] / pd_rates["n_die"]

    if args.db:
        if os.path.exists(args.db):
            os.remove(args.db)
        con = sqlite3.connect(args.db)
        cols = ["lot", "wafer_id", "wafer_index", "row", "col", "r", "edge_ring", "nbr_fail", "nbr_die", "fail"]
        tmp = die[cols].copy()
        tmp["lot"] = tmp["lot"].astype(str)
        tmp.to_sql("kgd_die", con, index=False, chunksize=200_000)
        con.execute("CREATE INDEX ix_kgd_wafer ON kgd_die(wafer_id)")

        sql_rates = pd.read_sql(sql["class_rates"], con)
        chk = sql_rates.merge(pd_rates, on=["ring_b", "nbr_b"], suffixes=("_sql", "_py"))
        n_bad = ((chk["n_die_sql"] != chk["n_die_py"]) | (chk["n_fail_sql"] != chk["n_fail_py"])).sum()
        if n_bad or len(chk) != len(pd_rates):
            raise SystemExit(f"SQL and pandas counts differ in {n_bad} classes, stopping")
        print(f"SQL class counts match pandas ({len(chk)} classes)")

        pd.read_sql(sql["kgd_pool_share"], con).to_csv(f"{args.out}/kgd_pool_share.csv", index=False)
        pd.read_sql(sql["ring_fail_rate"], con).to_csv(f"{args.out}/kgd_ring_fail_rate.csv", index=False)
        pd.read_sql(sql["wafer_kgd"], con).to_csv(f"{args.out}/kgd_wafer_pool.csv", index=False)
        con.close()
    else:
        pas = die[die["fail"] == 0]
        pd.DataFrame([{
            "pass_dies": len(pas),
            "share_outer_ring": (pas["edge_ring"] == 1).mean(),
            "share_2plus_fail_nbrs": (pas["nbr_fail"] >= 2).mean(),
            "share_either": ((pas["edge_ring"] == 1) | (pas["nbr_fail"] >= 2)).mean(),
        }]).to_csv(f"{args.out}/kgd_pool_share.csv", index=False)
        (die[die["edge_ring"] <= 8].groupby("edge_ring")["fail"].agg(n_die="size", p_fail="mean")
            .reset_index().to_csv(f"{args.out}/kgd_ring_fail_rate.csv", index=False))
    pd_rates.to_csv(f"{args.out}/kgd_class_rates.csv", index=False)

    # risk of each passing die, rates taken from the other half of the lots
    p_all, rates_a, rates_b, _ = K.cross_fit_p_obs(die, args.seed, args.min_class_n)
    (rates_a[["ring_b", "nbr_b", "n_die", "p_obs"]]
        .merge(rates_b[["ring_b", "nbr_b", "n_die", "p_obs"]], on=["ring_b", "nbr_b"], suffixes=("_halfA", "_halfB"))
        .to_csv(f"{args.out}/kgd_rate_stability.csv", index=False))

    is_pass = die["fail"].values == 0
    dp = die[is_pass].reset_index(drop=True)
    p_pass = p_all[is_pass]
    D = n_dies / W   # gross dies per wafer = wafer cost in die units

    def risk(eps, em):
        return K.latent_risk(p_pass, dp["ring_b"].values, eps, em)

    masks = K.rule_masks(dp, args.gdbn_k)
    gname = f"drop_gdbn{args.gdbn_k}"

    # baseline case
    q0 = 1 - risk(args.base_eps, args.base_edge_mult)
    r0 = 1 - q0
    rows = []
    for N in args.stack:
        for name, m in masks.items():
            rows.append({"stack": N, "rule": name, "stacking": "random",
                         **K.stack_metrics(q0[m], W, N, args.base_y_bond)})
        mb = K.breakeven_mask(q0, N)
        rows.append({"stack": N, "rule": "drop_above_breakeven", "stacking": "random",
                     **K.stack_metrics(q0[mb], W, N, args.base_y_bond)})
        for name in ["all_pass", "drop_both"]:
            rows.append({"stack": N, "rule": name, "stacking": "tiered",
                         **K.stack_metrics(q0[masks[name]], W, N, args.base_y_bond, tiered=True)})
    base = pd.DataFrame(rows)
    for N in args.stack:
        sel = base["stack"] == N
        ref = base[sel & (base["rule"] == "all_pass") & (base["stacking"] == "random")]["good_stacks_per_wafer"].iloc[0]
        base.loc[sel, "change_vs_all_pass_pct"] = 100 * (base.loc[sel, "good_stacks_per_wafer"] / ref - 1)
    base["base_dies_wasted_per_100_good"] = 100 * (1 / base["stack_yield"] - 1)
    base["cost_per_good_stack"] = (D + base["stacks_per_wafer"] * args.base_overhead) / base["good_stacks_per_wafer"]
    base.to_csv(f"{args.out}/kgd_rules_baseline.csv", index=False)

    agg = K.lot_aggregates(dp, r0, masks)
    ci = []
    for N in args.stack:
        for name in masks:
            if name == "all_pass":
                continue
            pt, lo, hi = K.paired_lot_bootstrap(agg, name, "all_pass", N, args.base_y_bond, args.boot, rng)
            ci.append({"stack": N, "rule": name, "diff_good_stacks_per_wafer": pt, "ci95_lo": lo, "ci95_hi": hi})
    ci = pd.DataFrame(ci)
    ci.to_csv(f"{args.out}/kgd_rules_ci.csv", index=False)

    # check the formula against building stacks
    mc = []
    N0 = args.stack[0]
    for name in ["all_pass", "drop_both"]:
        m = masks[name]
        sims = K.monte_carlo_random(q0[m], W, N0, args.base_y_bond, args.mc_reps, rng)
        exp = K.stack_metrics(q0[m], W, N0, args.base_y_bond)["good_stacks_per_wafer"]
        mc.append({"stack": N0, "rule": name, "formula": exp, "simulated": sims.mean(),
                   "sim_sd": sims.std(ddof=1), "z": (sims.mean() - exp) / (sims.std(ddof=1) / np.sqrt(len(sims)) + 1e-12)})
    mc = pd.DataFrame(mc)
    mc.to_csv(f"{args.out}/kgd_mc_check.csv", index=False)

    par = []
    for name in ["all_pass", "drop_both"]:
        for N in args.stack:
            b = K.loss_breakdown(dp, r0, masks[name], N, args.base_y_bond, args.gdbn_k)
            b.insert(0, "rule", name)
            b.insert(1, "stack", N)
            par.append(b)
    par = pd.concat(par, ignore_index=True)
    par.to_csv(f"{args.out}/kgd_loss_pareto.csv", index=False)

    sweep = []
    for N in args.stack:
        for k in [1, 2, 3, 4, 5, 9]:   # 9 = drop nothing
            m = dp["nbr_fail"].values < k
            sweep.append({"stack": N, "drop_if_fail_nbrs_ge": k, **K.stack_metrics(q0[m], W, N, args.base_y_bond)})
    pd.DataFrame(sweep).to_csv(f"{args.out}/kgd_gdbn_sweep.csv", index=False)

    # sensitivity over the assumptions
    sens = []
    for eps in args.eps:
        for em in args.edge_mult:
            q = 1 - risk(eps, em)
            for N in args.stack:
                for yb in args.y_bond:
                    met = {name: K.stack_metrics(q[m], W, N, yb) for name, m in masks.items()}
                    met["tiered_all_pass"] = K.stack_metrics(q, W, N, yb, tiered=True)
                    mb = K.breakeven_mask(q, N)
                    met["drop_above_breakeven"] = K.stack_metrics(q[mb], W, N, yb)
                    good = {k: v["good_stacks_per_wafer"] for k, v in met.items()}
                    for ov in args.overhead:
                        cost = {k: (D + v["stacks_per_wafer"] * ov) / v["good_stacks_per_wafer"] for k, v in met.items()}
                        row = {"eps": eps, "edge_mult": em, "stack": N, "y_bond": yb, "overhead": ov,
                               "best_rule_supply": max(good, key=good.get),
                               "best_rule_cost": min(cost, key=cost.get),
                               "breakeven_share_dropped": 1 - mb.mean()}
                        row.update({f"good_{k}": v for k, v in good.items()})
                        row.update({f"chg_{k}_pct": 100 * (v / good["all_pass"] - 1) for k, v in good.items() if k != "all_pass"})
                        row.update({f"costchg_{k}_pct": 100 * (v / cost["all_pass"] - 1) for k, v in cost.items() if k != "all_pass"})
                        sens.append(row)
    sens = pd.DataFrame(sens)
    sens.to_csv(f"{args.out}/kgd_sensitivity.csv", index=False)

    write_summary(args, die, pd_rates, base, ci, mc, par, sens, gname, n_lots, W, n_dies, t0)


def write_summary(args, die, pd_rates, base, ci, mc, par, sens, gname, n_lots, W, n_dies, t0):
    share = pd.read_csv(f"{args.out}/kgd_pool_share.csv").iloc[0]
    ringtab = pd.read_csv(f"{args.out}/kgd_ring_fail_rate.csv")

    nbr = die.groupby("nbr_b", observed=True)["fail"].agg(n_die="size", p_fail="mean").reset_index()
    nbr["vs_0_nbrs"] = nbr["p_fail"] / nbr.loc[nbr["nbr_b"] == 0, "p_fail"].iloc[0]

    piv = pd_rates.pivot(index="ring_b", columns="nbr_b", values="p_fail").reset_index()
    piv.columns = ["ring \\ failing nbrs"] + [str(c) for c in piv.columns[1:]]
    piv[piv.columns[0]] = [str(int(x)) if x < K.RING_CAP else f"{int(x)}+" for x in piv.iloc[:, 0]]

    view = base[["stack", "rule", "stacking", "kept_per_wafer", "stack_yield", "good_stacks_per_wafer",
                 "change_vs_all_pass_pct", "escaped_bad_dies_per_stack", "cost_per_good_stack"]]
    s0 = sens[(sens["edge_mult"] == 1) & (sens["y_bond"] == args.base_y_bond)]
    sv = s0[s0["overhead"] == args.overhead[0]][
        ["eps", "stack", "best_rule_supply", "chg_drop_outer_ring_pct", f"chg_{gname}_pct", "chg_drop_both_pct",
         "chg_tiered_all_pass_pct", "chg_drop_above_breakeven_pct", "breakeven_share_dropped"]]
    sc = s0[s0["overhead"] == args.base_overhead][
        ["eps", "stack", "best_rule_cost", "costchg_drop_outer_ring_pct", f"costchg_{gname}_pct",
         "costchg_drop_both_pct", "costchg_tiered_all_pass_pct"]]
    win = (sens[sens["overhead"] == args.overhead[0]].groupby(["stack", "edge_mult"])["best_rule_supply"]
           .agg(lambda s: ", ".join(f"{k}: {v}" for k, v in s.value_counts().items())).reset_index())
    winc = (sens.groupby(["stack", "overhead"])["best_rule_cost"]
            .agg(lambda s: ", ".join(f"{k}: {v}" for k, v in s.value_counts().items())).reset_index())
    pct = lambda cols: {c: "{:+.2f}%" for c in cols}

    md = f"""# KGD selection and stack yield: results

{n_lots} lots, {W:,} wafers, {n_dies:,} dies, sort yield {1 - die['fail'].mean():.2%}, seed {args.seed}.
Risk for each half of the lots uses class rates from the other half.

## 1. From the wafer maps

Fail rate by number of failing neighbors:

{md_table(nbr, {"p_fail": "{:.4f}", "vs_0_nbrs": "{:.1f}x", "n_die": "{:,.0f}"})}

Fail rate by edge ring and failing neighbors:

{md_table(piv, {c: "{:.4f}" for c in piv.columns[1:]})}

Fail rate by edge ring (1 = outermost):

{md_table(ringtab, {"p_fail": "{:.4f}", "n_die": "{:,.0f}"})}

Passing dies: {int(share['pass_dies']):,}. On the outer ring: {share['share_outer_ring']:.2%}.
Next to 2+ failing dies: {share['share_2plus_fail_nbrs']:.2%}. Either: {share['share_either']:.2%}.

## 2. Baseline case

eps {args.base_eps}, outer ring x{args.base_edge_mult}, bond yield {args.base_y_bond} per die,
stacking overhead {args.base_overhead} dies. Random stacking unless "tiered".

{md_table(view, {"kept_per_wafer": "{:.1f}", "stack_yield": "{:.4f}", "good_stacks_per_wafer": "{:.2f}",
                  "change_vs_all_pass_pct": "{:+.2f}%", "escaped_bad_dies_per_stack": "{:.4f}",
                  "cost_per_good_stack": "{:.2f}"})}

cost_per_good_stack = (dies per wafer + stacks per wafer x overhead) / good stacks per wafer.

Difference from keeping all passing dies, good stacks per wafer (lot bootstrap, {args.boot} resamples):

{md_table(ci, {"diff_good_stacks_per_wafer": "{:+.3f}", "ci95_lo": "{:+.3f}", "ci95_hi": "{:+.3f}"})}

Formula vs. building the stacks ({args.mc_reps} runs):

{md_table(mc, {"formula": "{:.3f}", "simulated": "{:.3f}", "sim_sd": "{:.3f}", "z": "{:+.2f}"})}

Defects per 100 stacks by source:

{md_table(par, {"defects_per_100_stacks": "{:.3f}", "share_of_kept_dies": "{:.3f}", "cum_share": "{:.2f}"})}

## 3. Sensitivity

Good stacks per wafer vs. keeping all passing dies (outer ring x1, bond {args.base_y_bond}):

{md_table(sv, {**pct([c for c in sv.columns if c.startswith("chg_")]), "breakeven_share_dropped": "{:.2%}"})}

drop_above_breakeven removes only dies with risk above about 1/N.

Cost per good stack vs. keeping all passing dies (overhead {args.base_overhead}, negative = cheaper):

{md_table(sc, pct([c for c in sc.columns if c.startswith("costchg_")]))}

Best rule for good stacks per wafer, count over eps x bond yield:

{md_table(win)}

Best rule for cost per good stack, count over eps x outer ring multiplier x bond yield:

{md_table(winc)}

Bond yield scales every rule by the same factor, so it does not change which rule gives the
most good stacks. Section 1 is measured; sections 2 and 3 depend on the assumed inputs.

({time.time() - t0:.0f} s)
"""
    with open(f"{args.out}/summary_kgd_stack.md", "w") as f:
        f.write(md)
    print(f"done, see {args.out}/summary_kgd_stack.md ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
