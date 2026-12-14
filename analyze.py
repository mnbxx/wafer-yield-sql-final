"""Run the SQL queries in queries.sql, save every result as CSV, draw the figures
and write summary.md with the key numbers.

    python analyze.py --db output/wafer.db --out output
"""
from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent   # queries.sql sits next to this script

# Plot colors
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
PASS_DIE, FAIL_DIE, NO_DIE = "#cce3fd", "#dc3c3d", "#ffffff"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
ZONE_COLORS = {"center": BLUE, "mid": ORANGE, "edge": AQUA}
PATTERN_ORDER = ["none", "Center", "Donut", "Edge-Loc", "Edge-Ring", "Loc", "Random", "Scratch", "Near-full"]

plt.rcParams.update({
    "font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT_2, "axes.edgecolor": GRID,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlesize": 11,
    "axes.titlelocation": "left", "legend.frameon": False, "figure.dpi": 150,
})


def load_queries(path: Path) -> dict[str, str]:
    text = path.read_text()
    parts = re.split(r"^-- name:\s*(\S+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def ordered(patterns) -> list[str]:
    known = [p for p in PATTERN_ORDER if p in set(patterns)]
    return known + sorted(set(patterns) - set(known))


# ---------- figures ----------

def fig_yield_hist(wy: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 3.6))
    bins = np.linspace(0, 1, 41)
    ax.hist(wy["die_yield"], bins=bins, color=BLUE, edgecolor="white", linewidth=1)
    med = wy["die_yield"].median()
    ax.axvline(med, color=TEXT, linewidth=1, linestyle="--")
    ax.annotate(f"median {med:.1%}", (med, ax.get_ylim()[1] * 0.92), xytext=(-6, 0),
                textcoords="offset points", ha="right", color=TEXT, fontsize=9)
    ax.set_title(f"Die yield distribution ({len(wy):,} wafers)")
    ax.set_xlabel("Die yield")
    ax.set_ylabel("Wafers")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(out / "fig1_wafer_yield_hist.png")
    plt.close(fig)


def fig_zone_yield(zy: pd.DataFrame, out: Path) -> None:
    piv = zy.pivot(index="failure_type", columns="zone", values="zone_yield")[["center", "mid", "edge"]]
    piv = piv.drop(index="unlabeled", errors="ignore")
    piv = piv.loc[(piv["center"] - piv["edge"]).sort_values().index]  # largest edge loss at top
    fig, ax = plt.subplots(figsize=(7.5, 0.55 * len(piv) + 1.4))
    h = 0.26
    y = np.arange(len(piv))
    for i, zone in enumerate(["center", "mid", "edge"]):
        ax.barh(y + (1 - i) * h, piv[zone], height=h - 0.03, color=ZONE_COLORS[zone], label=zone)
    ax.set_yticks(y, piv.index)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", visible=False)
    ax.set_title("Zone yield by failure pattern (sorted by center - edge gap)", pad=26)
    ax.set_xlabel("Die yield in zone   (center r <= 0.5, mid 0.5-0.8, edge > 0.8)")
    ax.legend(ncols=3, loc="lower left", bbox_to_anchor=(-0.01, 1.0), fontsize=9,
              handlelength=1.2, borderaxespad=0.2)
    fig.tight_layout()
    fig.savefig(out / "fig2_zone_yield_by_pattern.png")
    plt.close(fig)


def fig_radial(rp: pd.DataFrame, out: Path) -> None:
    rp = rp[rp["failure_type"] != "unlabeled"]
    pats = ordered(rp["failure_type"].unique())
    n = len(pats)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(8, 2.1 * rows + 0.6), sharex=True, sharey=True)
    axes = np.atleast_1d(axes).ravel()
    for ax, pat in zip(axes, pats):
        d = rp[rp["failure_type"] == pat].sort_values("r2_bin")
        r_mid = np.sqrt((d["r2_bin"] + 0.5) / 10)  # equal-area ring center, as radius
        ax.plot(r_mid, d["fail_rate"], color=BLUE, linewidth=2, marker="o", markersize=3.5)
        ax.set_title(pat, fontsize=10)
        ax.set_ylim(0, 1)
        ax.set_xlim(0, 1)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    for ax in axes[n:]:
        ax.set_visible(False)
    fig.supxlabel("Normalized radius (0 = center, 1 = edge)", color=TEXT_2, fontsize=9)
    fig.supylabel("Die fail rate", color=TEXT_2, fontsize=9)
    fig.suptitle("Radial fail-rate profile by pattern (10 equal-area rings)", x=0.02, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "fig3_radial_profile_by_pattern.png")
    plt.close(fig)


def fig_gallery(con: sqlite3.Connection, out: Path, per_pattern: int = 4) -> None:
    pats = ordered([r[0] for r in con.execute(
        "SELECT DISTINCT failure_type FROM wafer WHERE failure_type IS NOT NULL")])
    if not pats:
        return
    cmap = matplotlib.colors.ListedColormap([NO_DIE, PASS_DIE, FAIL_DIE])
    fig, axes = plt.subplots(len(pats), per_pattern, figsize=(1.5 * per_pattern + 1.2, 1.5 * len(pats)))
    axes = np.atleast_2d(axes)
    for i, pat in enumerate(pats):
        keys = [r[0] for r in con.execute(
            "SELECT wafer_key FROM wafer WHERE failure_type = ? ORDER BY wafer_key LIMIT ?", (pat, per_pattern))]
        for j in range(per_pattern):
            ax = axes[i, j]
            ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
            for s in ax.spines.values():
                s.set_visible(False)
            if j < len(keys):
                nr, nc = con.execute("SELECT n_rows, n_cols FROM wafer WHERE wafer_key=?", (keys[j],)).fetchone()
                m = np.zeros((nr, nc), dtype=np.uint8)
                for x, y, st in con.execute("SELECT x, y, status FROM die WHERE wafer_key=?", (keys[j],)):
                    m[y, x] = st
                ax.imshow(m, cmap=cmap, vmin=0, vmax=2, interpolation="nearest")
            if j == 0:
                ax.set_ylabel(pat, rotation=0, ha="right", va="center", color=TEXT, fontsize=9)
    handles = [matplotlib.patches.Patch(color=PASS_DIE, label="pass die"),
               matplotlib.patches.Patch(color=FAIL_DIE, label="fail die")]
    fig.legend(handles=handles, loc="upper right", ncols=2, fontsize=9, frameon=False)
    fig.suptitle("Example wafer maps by pattern (rebuilt from the die table)", x=0.02, ha="left",
                 fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out / "fig4_wafer_map_gallery.png")
    plt.close(fig)


def fig_lots(ly: pd.DataFrame, out: Path, n: int = 20) -> None:
    if len(ly) < 3:
        return
    mean = (ly["lot_yield"] * ly["n_die"]).sum() / ly["n_die"].sum()
    worst = ly.nsmallest(n, "lot_yield").iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.28 * len(worst) + 1.3))
    ax.barh(worst["lot_name"], worst["lot_yield"], color=BLUE, height=0.7)
    ax.hlines(np.arange(len(worst)), worst["worst_wafer_yield"], worst["best_wafer_yield"],
              color=TEXT_2, linewidth=1)
    ax.axvline(mean, color=TEXT, linewidth=1, linestyle="--")
    ax.annotate(f"all-lot yield {mean:.1%}", (mean, len(worst) - 0.5), xytext=(4, 0),
                textcoords="offset points", fontsize=9, color=TEXT, va="center")
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_title(f"Lowest-yield {len(worst)} lots (bar = lot yield, line = wafer min-max)")
    ax.set_xlabel("Die yield")
    fig.tight_layout()
    fig.savefig(out / "fig5_lowest_lots.png")
    plt.close(fig)


# ---------- summary ----------

def write_summary(res: dict[str, pd.DataFrame], out: Path) -> str:
    wy, ly, zy, ps, bl = (res[k] for k in ["wafer_yield", "lot_yield", "zone_yield_by_pattern",
                                            "pattern_summary", "bottom_lots"])
    n_die = int(wy["n_die"].sum())
    overall = 1 - wy["n_fail"].sum() / n_die
    piv = zy.pivot(index="failure_type", columns="zone", values="zone_yield")
    piv["center_minus_edge"] = piv["center"] - piv["edge"]
    lines = [
        "# Summary (generated by analyze.py)", "",
        f"- Wafers: {len(wy):,}   Lots: {wy['lot_name'].nunique():,}   Dies: {n_die:,}",
        f"- Overall die yield: {overall:.2%}   Median wafer yield: {wy['die_yield'].median():.2%}",
        f"- Lots flagged > 2 sigma below mean lot yield: {len(bl)}",
        "", "## Yield by pattern", "", ps.to_markdown(index=False), "",
        "## Center - edge yield gap by pattern", "",
        piv[["center", "mid", "edge", "center_minus_edge"]].round(4)
        .sort_values("center_minus_edge", ascending=False).to_markdown(), "",
    ]
    text = "\n".join(lines)
    (out / "summary.md").write_text(text)
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="output/wafer.db")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()
    out = Path(args.out)
    (out / "csv").mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(args.db)
    res = {}
    for name, sql in load_queries(HERE / "queries.sql").items():
        res[name] = pd.read_sql_query(sql, con)
        res[name].to_csv(out / "csv" / f"{name}.csv", index=False)

    chk = res["check_counts"].iloc[0]
    if not chk["n_wafers"]:
        raise SystemExit("The database has no wafers - check the build_db.py sampling options.")
    if chk["die_mismatch"] or chk["fail_mismatch"]:
        raise SystemExit(f"SQL counts do not match Python counts: {chk.to_dict()}")
    print(f"cross-check passed: SQL die/fail counts match Python for {int(chk['n_wafers']):,} wafers")

    fig_yield_hist(res["wafer_yield"], out)
    fig_zone_yield(res["zone_yield_by_pattern"], out)
    fig_radial(res["radial_profile_by_pattern"], out)
    fig_gallery(con, out)
    fig_lots(res["lot_yield"], out)
    con.close()
    print(write_summary(res, out))


if __name__ == "__main__":
    main()
