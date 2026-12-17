"""Figures for the KGD / stack yield analysis (run after run_kgd_stack.py).

    python make_figures_kgd.py --res results_kgd --stack 12
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
BLUES = ["#134e96", "#257de0", "#6aa6ec", "#b5d4f7"]   # ring 1 dark, ring 4+ light
RULE_ORDER = ["drop_outer_ring", "drop_gdbn2", "drop_both", "drop_above_breakeven"]
RULE_LABEL = {"drop_outer_ring": "Drop outer ring", "drop_gdbn2": "Drop if 2+ failing neighbors",
              "drop_both": "Drop both", "drop_above_breakeven": "Drop only above break-even risk",
              "tiered_all_pass": "Keep all, tiered stacking"}

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
    "ytick.color": TEXT2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": TEXT, "legend.frameon": False,
})


def note(fig, text):
    fig.text(0.01, 0.01, text, fontsize=8, color=TEXT2, ha="left", va="bottom")


def fig1(res, out):
    d = pd.read_csv(f"{res}/kgd_class_rates.csv")
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for i, rb in enumerate(sorted(d["ring_b"].unique())):
        s = d[(d["ring_b"] == rb) & (d["n_die"] >= 500)].sort_values("nbr_b")
        lab = f"Ring {rb}" + ("+" if rb == d["ring_b"].max() else "") + (" (outermost)" if rb == 1 else "")
        ax.plot(s["nbr_b"], 100 * s["p_fail"], color=BLUES[i], lw=2, marker="o", ms=5, label=lab)
    ax.set_xlabel("Failing dies among the 8 neighbors")
    ax.set_ylabel("Sort fail rate of the die (%)")
    ax.set_title("Sort fail rate vs. failing neighbors", loc="left")
    ax.legend(loc="upper left")
    note(fig, "WM-811K. Groups with fewer than 500 dies not shown. Ring = dies from the wafer edge.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(f"{out}/fig_kgd_1_neighbor_fail_rate.png", dpi=150)
    plt.close(fig)


def fig2(res, out, stack):
    b = pd.read_csv(f"{res}/kgd_rules_baseline.csv")
    b = b[(b["stack"] == stack) & (b["stacking"] == "random")].set_index("rule")
    ref = b.loc["all_pass"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.axhline(0, color=TEXT2, lw=0.8); ax.axvline(0, color=TEXT2, lw=0.8)
    for i, r in enumerate(RULE_ORDER):
        if r not in b.index:
            continue
        x = 100 * (b.loc[r, "escaped_bad_dies_per_stack"] / ref["escaped_bad_dies_per_stack"] - 1)
        y = b.loc[r, "change_vs_all_pass_pct"]
        ax.scatter(x, y, s=70, color=SERIES[i], edgecolor="white", linewidth=2, zorder=3, label=RULE_LABEL[r])
    ax.set_xlabel("Change in bad dies per stack vs. keeping all (%)")
    ax.set_ylabel("Change in good stacks per wafer (%)")
    ax.set_title(f"KGD rules: fewer escapes vs. fewer stacks ({stack}-high)", loc="left")
    ax.legend(loc="upper left")
    note(fig, "Baseline inputs: eps 1%, outer ring x1, bond 99.9%. See summary_kgd_stack.md.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(f"{out}/fig_kgd_2_rule_tradeoff.png", dpi=150)
    plt.close(fig)


def fig3(res, out, stack):
    p = pd.read_csv(f"{res}/kgd_loss_pareto.csv")
    p = p[(p["rule"] == "all_pass") & (p["stack"] == stack)].sort_values("defects_per_100_stacks", ascending=False)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    y = np.arange(len(p))[::-1]
    ax.barh(y, p["defects_per_100_stacks"], color=SERIES[0], height=0.6)
    for yi, v, c in zip(y, p["defects_per_100_stacks"], p["cum_share"]):
        ax.text(v, yi, f"  {v:.2f}  (cum. {c:.0%})", va="center", color=TEXT, fontsize=9)
    ax.set_yticks(y, p["source"])
    ax.set_xlabel("Expected defects per 100 stacks")
    ax.set_xlim(0, p["defects_per_100_stacks"].max() * 1.45)
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Defects per 100 stacks by source ({stack}-high, all dies kept)", loc="left")
    note(fig, "Bond loss is an input; escape bars scale with the assumed escape fraction.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(f"{out}/fig_kgd_3_defect_pareto.png", dpi=150)
    plt.close(fig)


def fig4(res, out, stack):
    s = pd.read_csv(f"{res}/kgd_sensitivity.csv")
    ov, yb = s["overhead"].min(), s["y_bond"].max()
    s = s[(s["stack"] == stack) & (s["overhead"] == ov) & (s["y_bond"] == yb)]
    ems = [m for m in sorted(s["edge_mult"].unique())][:: max(1, len(s["edge_mult"].unique()) - 1)]
    fig, axes = plt.subplots(1, len(ems), figsize=(9, 4.2), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, em in zip(axes, ems):
        t = s[s["edge_mult"] == em].sort_values("eps")
        ax.axhline(0, color=TEXT2, lw=0.8)
        for i, r in enumerate(RULE_ORDER):
            col = f"chg_{r}_pct"
            if col in t:
                ax.plot(100 * t["eps"], t[col], color=SERIES[i], lw=2, marker="o", ms=5, label=RULE_LABEL[r])
        ax.set_xscale("log")
        ax.set_xticks([0.2, 0.5, 1, 2, 5, 10], ["0.2", "0.5", "1", "2", "5", "10"])
        ax.minorticks_off()
        ax.set_xlabel("Escape fraction (% of bad dies passing sort)")
        ax.set_title(f"Outer ring escape x{em:g}", loc="left")
    axes[0].set_ylabel("Change in good stacks per wafer (%)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, 0.06))
    fig.suptitle(f"Good stacks per wafer vs. keeping all passing dies ({stack}-high)", x=0.01, ha="left", fontweight="bold", color=TEXT)
    note(fig, "Bond yield does not change this comparison.")
    fig.tight_layout(rect=(0, 0.12, 1, 0.95))
    fig.savefig(f"{out}/fig_kgd_4_sensitivity.png", dpi=150)
    plt.close(fig)


def fig5(res, out, stack):
    w = pd.read_csv(f"{res}/kgd_gdbn_sweep.csv")
    w = w[w["stack"] == stack].sort_values("drop_if_fail_nbrs_ge")
    ref = w[w["drop_if_fail_nbrs_ge"] == w["drop_if_fail_nbrs_ge"].max()].iloc[0]
    lab = [str(k) if k < 9 else "never" for k in w["drop_if_fail_nbrs_ge"]]
    x = np.arange(len(w))
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.axhline(0, color=TEXT2, lw=0.8)
    series = [("kept_per_wafer", "Dies kept"), ("good_stacks_per_wafer", "Good stacks"),
              ("escaped_bad_dies_per_stack", "Bad dies per stack")]
    for i, (c, l) in enumerate(series):
        ax.plot(x, 100 * (w[c] / ref[c] - 1), color=SERIES[i], lw=2, marker="o", ms=5, label=l)
    ax.set_xticks(x, lab)
    ax.set_xlabel("Drop a passing die if failing neighbors >=")
    ax.set_ylabel("Change vs. dropping none (%)")
    ax.set_title(f"Neighbor threshold ({stack}-high)", loc="left")
    ax.legend(loc="lower right")
    note(fig, "Baseline inputs: eps 1%, outer ring x1, bond 99.9%.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(f"{out}/fig_kgd_5_threshold_sweep.png", dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", default="results_kgd")
    ap.add_argument("--out", default=".")
    ap.add_argument("--stack", type=int, default=12)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fig1(a.res, a.out); fig2(a.res, a.out, a.stack); fig3(a.res, a.out, a.stack)
    fig4(a.res, a.out, a.stack); fig5(a.res, a.out, a.stack)
    print("saved fig_kgd_1 to fig_kgd_5")


if __name__ == "__main__":
    main()
