"""Build the SQLite wafer-map database from WM-811K.

The full dataset (811k wafers, several hundred million dies) is too large for a
laptop SQLite file, so pick a sample:

  --mode lots       N whole lots (all wafers of each lot) - use for lot-yield analysis
  --mode per-class  up to N labeled wafers per failure pattern - use for pattern analysis

Examples
  python build_db.py data/LSWMD.pkl --mode lots --n 1000
  python build_db.py data/LSWMD.pkl --mode per-class --n 1000 --db output/wafer_pattern.db
"""
from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from load_wm811k import load

HERE = Path(__file__).resolve().parent   # schema.sql sits next to this script


def sample(df: pd.DataFrame, mode: str, n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    if mode == "lots":
        lots = df["lot_name"].unique()
        chosen = rng.choice(lots, size=min(n, len(lots)), replace=False)
        return df[df["lot_name"].isin(chosen)]
    if mode == "per-class":
        labeled = df[df["failure_type"].notna()]
        picks = [g.sample(n=min(n, len(g)), random_state=seed).index
                 for _, g in labeled.groupby("failure_type")]
        return labeled.loc[np.concatenate(picks)]
    raise ValueError(mode)


def die_rows(wafer_key: int, wmap: np.ndarray):
    ys, xs = np.nonzero(wmap)
    status = wmap[ys, xs]
    return zip([wafer_key] * len(xs), xs.tolist(), ys.tolist(), status.tolist())


def build(df: pd.DataFrame, db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript((HERE / "schema.sql").read_text())

    wafers, n_die_total = [], 0
    t0 = time.time()
    with con:
        for key, row in enumerate(df.itertuples(index=False)):
            wmap = row.wafer_map
            n_die = int((wmap > 0).sum())
            n_fail = int((wmap == 2).sum())
            wafers.append((key, row.lot_name, row.wafer_index, wmap.shape[0], wmap.shape[1],
                           row.die_size, row.failure_type, row.split, n_die, n_fail))
            con.executemany("INSERT INTO die VALUES (?, ?, ?, ?)", die_rows(key, wmap))
            n_die_total += n_die
        con.executemany("INSERT INTO wafer VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", wafers)
    con.execute("CREATE INDEX idx_die_wafer ON die(wafer_key)")
    con.execute("CREATE INDEX idx_wafer_lot ON wafer(lot_name)")
    con.execute("ANALYZE")
    con.close()
    print(f"loaded {len(wafers):,} wafers / {n_die_total:,} dies "
          f"from {df['lot_name'].nunique():,} lots in {time.time() - t0:.1f}s -> {db_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pickle", help="LSWMD.pkl or a cleaned pickle")
    ap.add_argument("--mode", choices=["lots", "per-class"], default="lots")
    ap.add_argument("--n", type=int, default=1000, help="lots (mode=lots) or wafers per class")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--db", default="output/wafer.db")
    args = ap.parse_args()

    df = load(args.pickle)
    df = df[df["wafer_map"].map(lambda m: m.ndim == 2 and m.size > 0)]
    build(sample(df, args.mode, args.n, args.seed), Path(args.db))


if __name__ == "__main__":
    main()
