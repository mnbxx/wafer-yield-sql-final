"""Helper functions for the KGD / stack yield analysis.

Idea: WM-811K only tells us pass/fail at wafer sort. Some dies that pass are actually bad
(test escapes). Defects cluster, so I use the fail rate of dies in a similar position
(edge ring, number of failing neighbors) as an estimate of how likely a passing die is
to be a hidden bad die:

    p_obs = sort fail rate of the class
    p_def = p_obs / (1 - eps)              # true defect rate if sort misses eps of bad dies
    risk  = p_def * eps / (1 - p_obs)      # P(bad | passed sort)

eps (escape fraction) is not in the data, so it is an input and I sweep it.
edge_mult lets the outermost ring have a higher escape fraction.
"""
import sys

import numpy as np
import pandas as pd
from scipy import ndimage

RING_CAP = 4   # rings 1, 2, 3, 4+   (1 = outermost)
NBR_CAP = 8    # failing neighbors 0..8
KERNEL = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.int16)


# ---------- loading ----------

def load_lswmd(path):
    """Read LSWMD.pkl. It was saved with an old pandas, so newer pandas needs the
    module aliases below. If it still fails, load it like in the wafer-yield notebook
    and save it again with df.to_pickle()."""
    try:
        df = pd.read_pickle(path)
    except (ModuleNotFoundError, AttributeError, ImportError, TypeError):
        import pandas.core.indexes as pci
        import pandas.core.indexes.base as pcib
        sys.modules.setdefault("pandas.indexes", pci)
        sys.modules.setdefault("pandas.indexes.base", pcib)
        sys.modules.setdefault("pandas.indexes.numeric", pcib)
        df = pd.read_pickle(path)

    out = pd.DataFrame({
        "lot": df["lotName"].astype(str).values,
        "wafer_index": pd.to_numeric(df["waferIndex"], errors="coerce").fillna(-1).astype(int).values,
        "wafer_map": df["waferMap"].values,
    })
    if "failureType" in df:
        out["label"] = [_label(x) for x in df["failureType"].values]
    else:
        out["label"] = ""
    return out


def _label(x):
    try:
        a = np.asarray(x).ravel()
        return str(a[0]) if a.size else ""
    except Exception:
        return ""


def select_lots(wafers, lots_file, n_lots, seed):
    # use the same 200 lots as the wafer yield analysis if a list is given
    if lots_file:
        with open(lots_file) as f:
            lots = [ln.strip() for ln in f if ln.strip()]
        sel = wafers[wafers["lot"].isin(set(lots))]
        missing = set(lots) - set(sel["lot"])
        if missing:
            print(f"warning: {len(missing)} lots not found, e.g. {sorted(missing)[:3]}")
        return sel.reset_index(drop=True)

    rng = np.random.default_rng(seed)
    all_lots = np.array(sorted(wafers["lot"].unique()))
    pick = set(rng.choice(all_lots, size=min(n_lots, len(all_lots)), replace=False))
    return wafers[wafers["lot"].isin(pick)].reset_index(drop=True)


# ---------- per-die features ----------

def die_features(wmap):
    """wafer map: 0 = no die, 1 = pass, 2 = fail.

    edge_ring: distance (in dies) to the nearest empty cell, 1 = outermost ring.
               I count in dies instead of using radius cutoffs (r = 0.5 / 0.8 in the
               earlier analysis) so it works the same for small and large dies.
    nbr_fail:  number of failing dies among the 8 neighbors.
    """
    w = np.asarray(wmap)
    die = w > 0
    fail = (w == 2).astype(np.int16)

    padded = np.pad(die, 1, constant_values=False)   # outside the map counts as empty
    ring = ndimage.distance_transform_cdt(padded, metric="chessboard")[1:-1, 1:-1]
    nbr_fail = ndimage.convolve(fail, KERNEL, mode="constant", cval=0)
    nbr_die = ndimage.convolve(die.astype(np.int16), KERNEL, mode="constant", cval=0)

    rr, cc = np.nonzero(die)
    dist = np.hypot(rr - rr.mean(), cc - cc.mean())
    r = dist / dist.max() if dist.max() > 0 else dist

    return {
        "row": rr, "col": cc,
        "fail": fail[rr, cc].astype(np.int8),
        "edge_ring": ring[rr, cc].astype(np.int16),
        "nbr_fail": nbr_fail[rr, cc].astype(np.int8),
        "nbr_die": nbr_die[rr, cc].astype(np.int8),
        "r": r.astype(np.float32),
    }


def build_die_table(wafers):
    parts = []
    for wid, (lot, widx, wmap) in enumerate(zip(wafers["lot"], wafers["wafer_index"], wafers["wafer_map"])):
        f = die_features(wmap)
        n = len(f["fail"])
        if n == 0:
            continue
        parts.append(pd.DataFrame({
            "lot": np.repeat(lot, n),
            "wafer_id": np.full(n, wid, dtype=np.int32),
            "wafer_index": np.full(n, widx, dtype=np.int16),
            "row": f["row"].astype(np.int16),
            "col": f["col"].astype(np.int16),
            "r": f["r"],
            "edge_ring": f["edge_ring"],
            "nbr_fail": f["nbr_fail"],
            "nbr_die": f["nbr_die"],
            "fail": f["fail"],
        }))
    die = pd.concat(parts, ignore_index=True)
    die["lot"] = die["lot"].astype("category")
    return add_classes(die)


def add_classes(die):
    die["ring_b"] = np.minimum(die["edge_ring"], RING_CAP).astype(np.int8)
    die["nbr_b"] = np.minimum(die["nbr_fail"], NBR_CAP).astype(np.int8)
    return die


# ---------- risk model ----------

def class_rates(die, min_n=500):
    """Fail rate for each (ring, failing neighbors) class.
    Classes with fewer than min_n dies use the rate pooled over rings instead."""
    g = (die.groupby(["ring_b", "nbr_b"], observed=True)["fail"]
            .agg(n_die="size", n_fail="sum").reset_index())
    g["p_obs_raw"] = g["n_fail"] / g["n_die"]
    pooled = die.groupby("nbr_b", observed=True)["fail"].mean().rename("p_pool")
    g = g.merge(pooled, left_on="nbr_b", right_index=True, how="left")
    g["sparse"] = g["n_die"] < min_n
    g["p_obs"] = np.where(g["sparse"], g["p_pool"], g["p_obs_raw"])
    return g


def latent_risk(p_obs, ring_b, eps, edge_mult=1.0):
    p_obs = np.clip(np.asarray(p_obs, dtype=float), 0.0, 0.999)
    eps_c = np.where(np.asarray(ring_b) == 1, eps * edge_mult, eps)
    eps_c = np.clip(eps_c, 0.0, 0.95)
    p_def = np.clip(p_obs / (1.0 - eps_c), 0.0, 1.0)
    return np.clip(p_def * eps_c / (1.0 - p_obs), 0.0, 1.0)


def lookup_p_obs(dies, rates):
    key = rates.set_index(["ring_b", "nbr_b"])["p_obs"]
    idx = pd.MultiIndex.from_arrays([dies["ring_b"].values, dies["nbr_b"].values])
    p = key.reindex(idx).values.astype(float)
    if np.isnan(p).any():
        # class not seen in the other half -> pooled rate
        pool = rates.groupby("nbr_b")["p_pool"].first()
        p = np.where(np.isnan(p), pool.reindex(dies["nbr_b"].values).values, p)
    return p


def cross_fit_p_obs(die, seed, min_n=500):
    """Split lots into two halves and score each half with the rates from the other
    half, so a die's own result is never used to predict its risk."""
    rng = np.random.default_rng(seed)
    lots = np.array(sorted(die["lot"].astype(str).unique()))
    rng.shuffle(lots)
    in_a = die["lot"].astype(str).isin(set(lots[: len(lots) // 2])).values

    rates_a = class_rates(die[in_a], min_n)
    rates_b = class_rates(die[~in_a], min_n)
    p = np.empty(len(die))
    p[in_a] = lookup_p_obs(die[in_a], rates_b)
    p[~in_a] = lookup_p_obs(die[~in_a], rates_a)
    return p, rates_a, rates_b, in_a


def attach_risk(die_pass, rates, eps, edge_mult):
    p = lookup_p_obs(die_pass, rates)
    return latent_risk(p, die_pass["ring_b"].values, eps, edge_mult)


# ---------- KGD rules ----------

def rule_masks(die_pass, gdbn_k=2):
    """True = die is kept as KGD."""
    outer = die_pass["edge_ring"].values == 1
    bad_nbr = die_pass["nbr_fail"].values >= gdbn_k
    return {
        "all_pass": np.ones(len(die_pass), dtype=bool),
        "drop_outer_ring": ~outer,
        f"drop_gdbn{gdbn_k}": ~bad_nbr,
        "drop_both": ~outer & ~bad_nbr,
    }


def breakeven_mask(q, n_high, iters=5):
    """Keep a die only if it increases expected good stacks.

    good stacks ~ K * mean(q)^N, so adding one die with good-probability q helps if
    q > mean(q) * (1 - 1/N), roughly risk < 1/N. The mean changes after dropping,
    so repeat a few times."""
    keep = np.ones(len(q), dtype=bool)
    for _ in range(iters):
        new = q > q[keep].mean() * (1 - 1 / n_high)
        if np.array_equal(new, keep):
            break
        keep = new
    return keep


# ---------- stack yield ----------

def stack_metrics(q, n_wafers, n_high, y_bond, tiered=False):
    """q = P(good) for each kept die.

    random stacking: dies from many wafers mixed at random, die yield of a stack = mean(q)^N
    tiered: sort dies by risk and stack similar ones together
    base die is assumed good; y_bond = yield per die-to-die bond (assumed)."""
    k = len(q)
    n_stacks = k // n_high
    bond = y_bond ** n_high

    if n_stacks == 0:
        die_y, good = np.nan, 0.0
    elif tiered:
        qs = np.sort(q)[::-1][: n_stacks * n_high].reshape(n_stacks, n_high)
        per_stack = np.exp(np.log(np.clip(qs, 1e-300, 1.0)).sum(axis=1))
        die_y = per_stack.mean()
        good = per_stack.sum() * bond
    else:
        die_y = float(np.mean(q)) ** n_high
        good = n_stacks * die_y * bond

    return {
        "kept_per_wafer": k / n_wafers,
        "stacks_per_wafer": n_stacks / n_wafers,
        "die_escape_yield": die_y,
        "bond_yield": bond,
        "stack_yield": die_y * bond if n_stacks else np.nan,
        "good_stacks_per_wafer": good / n_wafers,
        "escaped_bad_dies_per_stack": n_high * (1 - float(np.mean(q))) if k else np.nan,
    }


def monte_carlo_random(q, n_wafers, n_high, y_bond, reps, rng, truth_bad=None):
    """Actually build random stacks and count the good ones (to check stack_metrics).
    In the synthetic test truth_bad gives the real hidden bad dies."""
    k = len(q)
    n_stacks = k // n_high
    out = np.empty(reps)
    for i in range(reps):
        perm = rng.permutation(k)[: n_stacks * n_high]
        if truth_bad is not None:
            bad = truth_bad[perm]
        else:
            bad = rng.random(len(perm)) > q[perm]
        bond_fail = rng.random(len(perm)) > y_bond
        stack_bad = (bad | bond_fail).reshape(n_stacks, n_high).any(axis=1)
        out[i] = (~stack_bad).sum() / n_wafers
    return out


# ---------- bootstrap over lots ----------

def lot_aggregates(die_pass, risk, masks):
    lots = die_pass["lot"].astype(str).values
    wid = die_pass["wafer_id"].values
    q = 1.0 - risk
    wafers_per_lot = pd.Series(wid).groupby(lots).nunique()
    rows = []
    for name, m in masks.items():
        s = (pd.DataFrame({"lot": lots[m], "q": q[m]})
               .groupby("lot")["q"].agg(kept="size", sum_q="sum"))
        s = s.reindex(wafers_per_lot.index, fill_value=0)
        s["n_wafers"] = wafers_per_lot
        s["rule"] = name
        rows.append(s.reset_index().rename(columns={"index": "lot"}))
    return pd.concat(rows, ignore_index=True)


def good_from_aggregates(kept, sum_q, n_wafers, n_high, y_bond):
    if kept < n_high:
        return 0.0
    return (kept // n_high) * (sum_q / kept) ** n_high * y_bond ** n_high / n_wafers


def paired_lot_bootstrap(agg, rule, base, n_high, y_bond, reps, rng):
    """(rule - base) good stacks per wafer, resampling whole lots. Returns point, 2.5%, 97.5%."""
    a = agg[agg["rule"] == rule].set_index("lot")
    b = agg[agg["rule"] == base].set_index("lot").loc[a.index]
    A = a[["kept", "sum_q", "n_wafers"]].values.astype(float)
    B = b[["kept", "sum_q", "n_wafers"]].values.astype(float)

    def diff(ix):
        sa, sb = A[ix].sum(axis=0), B[ix].sum(axis=0)
        return good_from_aggregates(*sa, n_high, y_bond) - good_from_aggregates(*sb, n_high, y_bond)

    n = len(a)
    point = diff(np.arange(n))
    boots = np.array([diff(rng.integers(0, n, n)) for _ in range(reps)])
    return point, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


# ---------- where do stack defects come from ----------

def loss_breakdown(die_pass, risk, keep, n_high, y_bond, gdbn_k=2):
    """Expected defects per 100 stacks by source (simple sum, small-probability approx)."""
    r = risk[keep]
    outer = die_pass["edge_ring"].values[keep] == 1
    bad_nbr = (die_pass["nbr_fail"].values[keep] >= gdbn_k) & ~outer
    clean = ~outer & ~bad_nbr
    k = keep.sum()
    rows = [
        ("Escape, outer ring die", 100 * n_high * r[outer].sum() / k, outer.mean()),
        (f"Escape, die with >={gdbn_k} failing neighbors", 100 * n_high * r[bad_nbr].sum() / k, bad_nbr.mean()),
        ("Escape, other dies", 100 * n_high * r[clean].sum() / k, clean.mean()),
        ("Bond / stacking (assumed)", 100 * n_high * (1 - y_bond), np.nan),
    ]
    out = pd.DataFrame(rows, columns=["source", "defects_per_100_stacks", "share_of_kept_dies"])
    out = out.sort_values("defects_per_100_stacks", ascending=False).reset_index(drop=True)
    out["cum_share"] = out["defects_per_100_stacks"].cumsum() / out["defects_per_100_stacks"].sum()
    return out


def read_sql_blocks(path):
    """Split a .sql file into queries by '-- name:' lines."""
    blocks, name, buf = {}, None, []
    with open(path) as f:
        for line in f:
            if line.strip().lower().startswith("-- name:"):
                if name:
                    blocks[name] = "".join(buf).strip()
                name, buf = line.split(":", 1)[1].strip(), []
            elif name:
                buf.append(line)
    if name:
        blocks[name] = "".join(buf).strip()
    return blocks
