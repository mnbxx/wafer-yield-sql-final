"""Collect the key numbers from the lots-mode and per-class runs into one report.

Run analyze.py on both databases first, then:

    python findings.py --lots output/lots --pattern output/pattern \
        --pattern-db output/wafer_pattern.db --out results_numbers.md

Writes results_numbers.md (numbers only; the interpretation is in FINDINGS.md) and
fig6_label_check.png (wafers whose label still disagrees with the zone metric).

Rules added after reading the first results on real data:
  1. The low-yield lot table shows the number of wafers; single-wafer lots are
     marked "cannot judge"; 0 % lots are marked "check test / data first".
  2. Lots are flagged two ways: mean - 2 sigma, and a robust rule based on median
     and MAD (robust z < -3) that a few extreme lots cannot drag.
  3. Zone gaps are also shown as excess over the 'none' wafers, because normal
     wafers already lose yield at the edge.
  4. Label check, baseline-adjusted: Edge labels use (center - edge) above the
     'none' baseline; Center / Donut labels use (center - mid) below it. The simple
     center - edge rule is kept for comparison.

Thresholds are my own choices, not fab standards.
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

LOW_WAFER = 0.5          # a wafer below 50 % yield counts as a "bad wafer"
WHOLE_LOT_LOW = 0.70      # best wafer below this = every wafer in the lot is low
SPREAD_FEW_BAD = 0.30    # lot whose best-worst wafer gap > 30 pts = "a few bad wafers"
ROBUST_Z = -3.0          # robust z below this = flagged lot (median / MAD rule)
LABEL_GAP = 0.05         # zone gap (5 pts) needed for a label to count as consistent
EDGE_LABELS = ("Edge-Ring", "Edge-Loc")    # expect center - edge  > baseline + gap
INNER_LABELS = ("Center", "Donut")         # expect center - mid   < baseline - gap
PASS_DIE, FAIL_DIE, NO_DIE, TEXT = "#cce3fd", "#dc3c3d", "#ffffff", "#191919"


def pct(x: float) -> str:
    return "n/a" if pd.isna(x) else f"{x:.1%}"


def pts(x: float) -> str:
    return "n/a" if pd.isna(x) else f"{x * 100:+.1f} pts"


def read(folder: Path, name: str) -> pd.DataFrame:
    path = folder / "csv" / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"missing {path} - run analyze.py on that database first")
    return pd.read_csv(path)


# ---------- fig1 + fig5 (lots mode) ----------

def lot_type(row) -> str:
    if row.n_wafers == 1:
        return "single wafer - cannot judge the lot"
    if row.best_wafer_yield < WHOLE_LOT_LOW:
        return "whole lot low"
    if row.best_wafer_yield - row.worst_wafer_yield > SPREAD_FEW_BAD:
        return "a few bad wafers"
    return "whole lot low"


def lots_numbers(folder: Path) -> dict:
    wy = read(folder, "wafer_yield").sort_values("die_yield")
    ly = read(folder, "lot_yield").copy()
    bl = read(folder, "bottom_lots")

    worst10 = wy.head(max(1, int(round(len(wy) * 0.10))))
    n_fail_total = wy["n_fail"].sum()

    # simple rule: mean - 2 sigma (from the SQL query bottom_lots)
    ly["flag_2sigma"] = ly["lot_name"].isin(bl["lot_name"])
    # robust rule: z = (yield - median) / (1.4826 * MAD); 1.4826 makes MAD comparable to sigma
    med = ly["lot_yield"].median()
    mad = (ly["lot_yield"] - med).abs().median() * 1.4826
    ly["robust_z"] = (ly["lot_yield"] - med) / mad if mad > 0 else np.nan
    ly["flag_robust"] = ly["robust_z"] < ROBUST_Z
    ly["type"] = ly.apply(lot_type, axis=1)
    ly["note"] = np.where(ly["lot_yield"] == 0, "0 % yield: check test program / data first", "")

    flagged = ly[ly["flag_2sigma"] | ly["flag_robust"]].sort_values("lot_yield")
    return {
        "n_wafers": len(wy), "n_lots": ly["lot_name"].nunique(), "n_die": int(wy["n_die"].sum()),
        "wafers_per_lot": ly["n_wafers"].describe(),
        "n_single_wafer_lots": int((ly["n_wafers"] == 1).sum()),
        "overall_yield": 1 - n_fail_total / wy["n_die"].sum(),
        "median_wafer_yield": wy["die_yield"].median(),
        "share_low_wafers": (wy["die_yield"] < LOW_WAFER).mean(),
        "worst10_fail_share": worst10["n_fail"].sum() / n_fail_total if n_fail_total else 0.0,
        "mean_lot_yield": ly["lot_yield"].mean(),
        "median_lot_yield": med, "mad_sigma": mad,
        "n_2sigma": int(ly["flag_2sigma"].sum()), "n_robust": int(ly["flag_robust"].sum()),
        "flagged": flagged,
    }


# ---------- fig2 + fig3 + fig4 (pattern mode) ----------

def wafer_zone_yields(db: Path) -> pd.DataFrame:
    """Per-wafer center / mid / edge yield, straight from the database."""
    con = sqlite3.connect(db)
    df = pd.read_sql_query("""
        SELECT z.wafer_key,
               COALESCE(w.failure_type, 'unlabeled')                           AS failure_type,
               AVG(CASE WHEN z.zone = 'center' THEN (z.status = 1) END)        AS center,
               AVG(CASE WHEN z.zone = 'mid'    THEN (z.status = 1) END)        AS mid,
               AVG(CASE WHEN z.zone = 'edge'   THEN (z.status = 1) END)        AS edge
        FROM die_zone z JOIN wafer w USING (wafer_key)
        GROUP BY z.wafer_key
    """, con)
    con.close()
    df["c_minus_e"] = df["center"] - df["edge"]
    df["c_minus_m"] = df["center"] - df["mid"]
    return df


def label_check(wz: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    none = wz[wz["failure_type"] == "none"]
    base = {"c_minus_e": none["c_minus_e"].median() if len(none) else 0.0,
            "c_minus_m": none["c_minus_m"].median() if len(none) else 0.0}
    rows, odd = [], []
    for pat in EDGE_LABELS + INNER_LABELS:
        g = wz[wz["failure_type"] == pat]
        if g.empty:
            continue
        sign = +1 if pat in EDGE_LABELS else -1
        ok_simple = (g["c_minus_e"] * sign) > LABEL_GAP                       # simple rule
        if pat in EDGE_LABELS:                                            # baseline-adjusted rules
            metric = g["c_minus_e"] - base["c_minus_e"]
            ok_adj = metric > LABEL_GAP
            rule = "center - edge above 'none' baseline"
        else:
            metric = g["c_minus_m"] - base["c_minus_m"]
            ok_adj = metric < -LABEL_GAP
            rule = "center - mid below 'none' baseline"
        rows.append({"pattern": pat, "n_wafers": len(g), "simple": ok_simple.mean(), "adjusted": ok_adj.mean(), "adj_rule": rule})
        odd.append(g.loc[~ok_adj, ["wafer_key", "failure_type"]].assign(metric=metric[~ok_adj]))
    checks = pd.DataFrame(rows).set_index("pattern")
    odd = pd.concat(odd) if odd else pd.DataFrame(columns=["wafer_key", "failure_type", "metric"])
    return checks, odd, base


def pattern_numbers(folder: Path, db: Path) -> dict:
    zy = read(folder, "zone_yield_by_pattern")
    rp = read(folder, "radial_profile_by_pattern")

    zone = zy.pivot(index="failure_type", columns="zone", values="zone_yield")[["center", "mid", "edge"]]
    zone = zone.drop(index="unlabeled", errors="ignore")
    zone["c_minus_e"] = zone["center"] - zone["edge"]
    zone["c_minus_m"] = zone["center"] - zone["mid"]
    if "none" in zone.index:
        zone["excess_c_minus_e"] = zone["c_minus_e"] - zone.loc["none", "c_minus_e"]
        zone["excess_c_minus_m"] = zone["c_minus_m"] - zone.loc["none", "c_minus_m"]
    else:
        zone["excess_c_minus_e"] = zone["excess_c_minus_m"] = np.nan
    zone = zone.sort_values("c_minus_e", ascending=False)

    rp = rp[rp["failure_type"] != "unlabeled"].copy()
    rp["radius"] = np.sqrt((rp["r2_bin"] + 0.5) / 10)
    none_rp = rp[rp["failure_type"] == "none"].set_index("r2_bin")["fail_rate"]
    radial = []
    for pat, g in rp.groupby("failure_type"):
        g = g.sort_values("radius")
        peak = g.loc[g["fail_rate"].idxmax()]
        lo, hi = g["fail_rate"].min(), g["fail_rate"].max()
        onset = g[g["fail_rate"] >= lo + 0.5 * (hi - lo)]["radius"].min() if hi - lo > 0.05 else np.nan
        # excess over 'none' at the same ring removes the normal edge loss
        ex = (g.set_index("r2_bin")["fail_rate"] - none_rp).dropna()
        ex_bin = ex.idxmax() if len(ex) and pat != "none" else np.nan
        radial.append({"pattern": pat, "peak_radius": peak["radius"], "peak_fail_rate": peak["fail_rate"],
                       "lowest_fail_rate": lo, "onset_radius": onset,
                       "excess_peak_radius": np.sqrt((ex_bin + 0.5) / 10) if not pd.isna(ex_bin) else np.nan,
                       "excess_peak": ex.max() if len(ex) and pat != "none" else np.nan})
    radial = pd.DataFrame(radial).set_index("pattern")

    checks, odd, base = (label_check(wafer_zone_yields(db)) if db.exists()
                         else (pd.DataFrame(), pd.DataFrame(), {}))
    return {"zone": zone, "radial": radial, "label_check": checks, "odd": odd, "baseline": base}


def fig_odd_labels(db: Path, odd: pd.DataFrame, out: Path, per_pattern: int = 4) -> Path | None:
    """Draw wafers whose label still disagrees with the baseline-adjusted zone metric, to judge by eye."""
    if odd.empty or not db.exists():
        return None
    pick = odd.groupby("failure_type", group_keys=False).head(per_pattern)
    pats = list(dict.fromkeys(pick["failure_type"]))
    con = sqlite3.connect(db)
    cmap = matplotlib.colors.ListedColormap([NO_DIE, PASS_DIE, FAIL_DIE])
    fig, axes = plt.subplots(len(pats), per_pattern, figsize=(1.6 * per_pattern + 1.3, 1.7 * len(pats)))
    axes = np.atleast_2d(axes)
    for i, pat in enumerate(pats):
        rows = pick[pick["failure_type"] == pat]
        what = "c-e" if pat in EDGE_LABELS else "c-m"
        for j in range(per_pattern):
            ax = axes[i, j]
            ax.set_xticks([]); ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            if j < len(rows):
                key, val = int(rows.iloc[j]["wafer_key"]), rows.iloc[j]["metric"]
                nr, nc = con.execute("SELECT n_rows, n_cols FROM wafer WHERE wafer_key=?", (key,)).fetchone()
                m = np.zeros((nr, nc), dtype=np.uint8)
                for x, y, st in con.execute("SELECT x, y, status FROM die WHERE wafer_key=?", (key,)):
                    m[y, x] = st
                ax.imshow(m, cmap=cmap, vmin=0, vmax=2, interpolation="nearest")
                ax.set_title(f"#{key}  {what} {val * 100:+.0f}", fontsize=8, color=TEXT)
            if j == 0:
                ax.set_ylabel(f"labeled\n{pat}", rotation=0, ha="right", va="center", fontsize=9, color=TEXT)
    con.close()
    fig.suptitle("Wafers whose label still disagrees with the baseline-adjusted zone metric "
                 "(pts above / below the 'none' baseline)", x=0.02, ha="left", fontsize=10,
                 fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    path = out / "fig6_label_check.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# ---------- optional: yield by wafer position ----------

def position_numbers(*folders: Path) -> pd.DataFrame | None:
    for f in folders:
        p = f / "csv" / "yield_by_wafer_position.csv"
        if p.exists():
            return pd.read_csv(p)
    return None


# ---------- report ----------

def build_report(L: dict, P: dict, pos: pd.DataFrame | None, fig6: Path | None) -> str:
    fl = L["flagged"]
    z, r, c, base = P["zone"], P["radial"], P["label_check"], P["baseline"]
    wpl = L["wafers_per_lot"]
    lines = [
        "# Key numbers — wafer-map yield analysis (WM-811K, public data)", "",
        "Generated by findings.py. Interpretation: FINDINGS.md.", "",
        "## Data used",
        f"- Lots mode: {L['n_lots']:,} lots / {L['n_wafers']:,} wafers / {L['n_die']:,} dies "
        "(used for every yield and lot number below)",
        f"- Wafers per lot: median {wpl['50%']:.0f}, min {wpl['min']:.0f}, max {wpl['max']:.0f}; "
        f"{L['n_single_wafer_lots']} lots have a single wafer.",
        "- Pattern mode: balanced sample per failure label (used only to compare patterns; "
        "its overall yield is not a real yield)", "",

        "## 1. Yield distribution (fig1, lots mode)",
        f"- Overall die yield {pct(L['overall_yield'])}; median wafer yield {pct(L['median_wafer_yield'])}.",
        f"- {pct(L['share_low_wafers'])} of wafers are below {LOW_WAFER:.0%} yield.",
        f"- The worst 10 % of wafers hold {pct(L['worst10_fail_share'])} of all fail dies "
        "(10 % would mean loss spread evenly).", "",

        "## 2. Low-yield lots (fig5, lots mode)",
        f"- Mean lot yield {pct(L['mean_lot_yield'])} vs median {pct(L['median_lot_yield'])} "
        f"(robust sigma from MAD: {L['mad_sigma'] * 100:.1f} pts).",
        f"- Mean − 2σ rule: {L['n_2sigma']} lots flagged.  "
        f"Robust rule (z < {ROBUST_Z:.0f}): {L['n_robust']} lots flagged.",
    ]
    if len(fl):
        lines += ["", "| lot | wafers | lot yield | worst wafer | best wafer | 2σ | robust z | type | note |",
                  "|---|---|---|---|---|---|---|---|---|"]
        lines += [f"| {x.lot_name} | {int(x.n_wafers)} | {pct(x.lot_yield)} | {pct(x.worst_wafer_yield)} | "
                  f"{pct(x.best_wafer_yield)} | {'yes' if x.flag_2sigma else '-'} | {x.robust_z:.1f} | "
                  f"{x.type} | {x.note} |" for x in fl.head(15).itertuples()]
        if len(fl) > 15:
            lines.append(f"(showing 15 of {len(fl)}; full list in the lot_yield CSV)")
        lines.append("")
    lines += [""]

    lines += ["## 3. Zone yield by pattern (fig2, pattern mode)", "",
              "| pattern | center | mid | edge | center − edge | excess over none | center − mid | excess over none |",
              "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {p} | {pct(v.center)} | {pct(v.mid)} | {pct(v.edge)} | {pts(v.c_minus_e)} | "
              f"{pts(v.excess_c_minus_e)} | {pts(v.c_minus_m)} | {pts(v.excess_c_minus_m)} |"
              for p, v in z.iterrows()]
    lines += ["", "('excess over none' subtracts the gap that normal wafers already show, "
              "so only the pattern's own effect remains.)", ""]

    lines += ["## 4. Where fails rise with radius (fig3, pattern mode)", "",
              "| pattern | peak radius | fail rate at peak | lowest fail rate | rise starts at r ≈ | "
              "largest excess over none at r ≈ | excess there |",
              "|---|---|---|---|---|---|---|"]
    lines += [f"| {p} | {v.peak_radius:.2f} | {pct(v.peak_fail_rate)} | {pct(v.lowest_fail_rate)} | "
              f"{'flat' if pd.isna(v.onset_radius) else f'{v.onset_radius:.2f}'} | "
              f"{'-' if pd.isna(v.excess_peak_radius) else f'{v.excess_peak_radius:.2f}'} | "
              f"{'-' if pd.isna(v.excess_peak) else pts(v.excess_peak)} |" for p, v in r.iterrows()]
    lines += ["", "(radius: 0 = center, 1 = edge. 'Excess over none' compares each ring with the same ring on "
              "normal wafers, which removes the normal edge loss. Radial numbers describe ring-shaped "
              "patterns - Center, Donut, Edge-Ring, Edge-Loc; for Loc, Scratch, Random and Near-full read "
              "them only as 'no radial trend'.)", ""]

    lines += ["## 5. Do the labels agree with the numbers? (fig4 / fig6)", ""]
    if len(c):
        lines += [f"- 'none' baseline: center − edge {pts(base['c_minus_e'])}, center − mid {pts(base['c_minus_m'])} "
                  "(median of normal wafers).", "",
                  "| label | wafers | simple rule (center − edge, 5 pts) | adjusted rule | adjusted: consistent |",
                  "|---|---|---|---|---|"]
        lines += [f"| {p} | {int(v.n_wafers)} | {pct(v.simple)} | {v.adj_rule}, 5 pts | {pct(v.adjusted)} |"
                  for p, v in c.iterrows()]
        lines.append("")
    if fig6:
        lines.append(f"- {fig6.name}: wafers that still disagree under the adjusted rule, for a visual check "
                     "(mislabeled, or a pattern the zone metric cannot see, such as a small off-center cluster).")
    lines += [""]

    if pos is not None and len(pos) > 1:
        lo, hi = pos.loc[pos["yield"].idxmin()], pos.loc[pos["yield"].idxmax()]
        lines += ["## 6. Yield by wafer position in the lot",
                  f"- Lowest: wafer #{int(lo['wafer_no'])} at {pct(lo['yield'])}; highest: "
                  f"wafer #{int(hi['wafer_no'])} at {pct(hi['yield'])} (range {pts(hi['yield'] - lo['yield'])}).", ""]

    lines += ["## Limits",
              "- WM-811K has no process history, so causes are hypotheses only.",
              "- Zone boundaries and the thresholds in findings.py are my choices, not fab standards.",
              "- Labels were assigned by people and some disagree with the maps (section 5)."]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lots", default="output/lots", help="analyze.py output folder, lots mode")
    ap.add_argument("--pattern", default="output/pattern", help="analyze.py output folder, per-class mode")
    ap.add_argument("--pattern-db", default="output/wafer_pattern.db")
    ap.add_argument("--out", default="results_numbers.md")
    args = ap.parse_args()

    L = lots_numbers(Path(args.lots))
    P = pattern_numbers(Path(args.pattern), Path(args.pattern_db))
    fig6 = fig_odd_labels(Path(args.pattern_db), P["odd"], Path(args.pattern))
    pos = position_numbers(Path(args.lots), Path(args.pattern))
    report = build_report(L, P, pos, fig6)
    Path(args.out).write_text(report)
    print(report)
    print(f"\n-> wrote {args.out}" + (f" and {fig6}" if fig6 else ""))


if __name__ == "__main__":
    main()
