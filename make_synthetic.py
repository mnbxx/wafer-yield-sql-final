"""Generate a small synthetic dataset in the same format as WM-811K's LSWMD.pkl.

Use it only to test the pipeline before the real data is downloaded. Results
from synthetic data must never be reported as findings.

    python make_synthetic.py data/synthetic_LSWMD.pkl --lots 60
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PATTERNS = ["none", "Center", "Donut", "Edge-Loc", "Edge-Ring", "Loc", "Random", "Scratch", "Near-full"]
WEIGHTS = [0.80, 0.04, 0.01, 0.04, 0.05, 0.03, 0.01, 0.015, 0.005]


def disk(size: int):
    yy, xx = np.mgrid[0:size, 0:size]
    c = size / 2.0
    r = np.sqrt(((xx + 0.5 - c) / c) ** 2 + ((yy + 0.5 - c) / c) ** 2)
    theta = np.arctan2(yy + 0.5 - c, xx + 0.5 - c)
    return r, theta, xx, yy


def make_map(pattern: str, rng: np.random.Generator) -> np.ndarray:
    size = int(rng.integers(26, 52))
    r, theta, xx, yy = disk(size)
    inside = r <= 1.0
    p_fail = np.full(r.shape, rng.uniform(0.01, 0.05))
    if pattern == "Center":
        p_fail += 0.75 * (r < rng.uniform(0.25, 0.4))
    elif pattern == "Donut":
        p_fail += 0.7 * ((r > 0.35) & (r < 0.6))
    elif pattern == "Edge-Ring":
        p_fail += 0.75 * (r > rng.uniform(0.82, 0.9))
    elif pattern == "Edge-Loc":
        a0 = rng.uniform(-np.pi, np.pi)
        p_fail += 0.75 * ((r > 0.75) & (np.abs(np.angle(np.exp(1j * (theta - a0)))) < 0.6))
    elif pattern == "Loc":
        cx, cy = rng.uniform(0.3, 0.7, 2) * size
        p_fail += 0.75 * (np.hypot(xx - cx, yy - cy) < size * 0.12)
    elif pattern == "Random":
        p_fail += 0.25
    elif pattern == "Scratch":
        a = rng.uniform(0, np.pi)
        d = np.abs((xx - size / 2) * np.sin(a) - (yy - size / 2) * np.cos(a))
        p_fail += 0.85 * ((d < 0.8) & (r < 0.8))
    elif pattern == "Near-full":
        p_fail += 0.85
    fail = rng.random(r.shape) < np.clip(p_fail, 0, 1)
    wmap = np.zeros(r.shape, dtype=np.uint8)
    wmap[inside] = np.where(fail[inside], 2, 1)
    return wmap


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--lots", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    rows = []
    for lot in range(args.lots):
        lot_shift = rng.normal(0, 0.6)  # some lots are worse than others
        for idx in range(1, 26):
            w = np.array(WEIGHTS) * np.exp(np.array([0] + [lot_shift] * 8))
            pattern = rng.choice(PATTERNS, p=w / w.sum())
            wmap = make_map(pattern, rng)
            labeled = rng.random() < 0.6
            label = np.array([[pattern]]) if labeled else np.array([])
            split = np.array([["Training" if rng.random() < 0.7 else "Test"]]) if labeled else np.array([])
            rows.append({"waferMap": wmap, "dieSize": float((wmap > 0).sum()),
                         "lotName": f"lot{lot + 1:05d}", "waferIndex": float(idx),
                         "trianTestLabel": split, "failureType": label})
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_pickle(args.out)
    print(f"wrote {len(rows):,} synthetic wafers from {args.lots} lots -> {args.out}")


if __name__ == "__main__":
    main()
