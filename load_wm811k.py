"""Load the WM-811K wafer-map dataset (LSWMD.pkl) into a clean pandas DataFrame.

The original LSWMD.pkl was pickled with a very old pandas, so recent pandas
versions often fail to read it. This module tries a plain load first, then a
few compatibility aliases. If that still fails, run the conversion once in an
old-pandas environment:

    python -m venv .venv-old && .venv-old/bin/pip install "pandas==1.5.3" "numpy<2"
    .venv-old/bin/python load_wm811k.py --convert data/LSWMD.pkl data/wm811k_clean.pkl

and point build_db.py at data/wm811k_clean.pkl afterwards.

Clean columns:
    lot_name (str), wafer_index (int), die_size (float),
    failure_type (str | None), split (str | None), wafer_map (np.ndarray uint8)
WM-811K wafer_map values: 0 = no die, 1 = pass die, 2 = fail die.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

CLEAN_COLS = ["lot_name", "wafer_index", "die_size", "failure_type", "split", "wafer_map"]


def _label(value) -> str | None:
    """WM-811K stores labels as nested arrays, e.g. array([['Edge-Ring']]) or array([])."""
    if value is None:
        return None
    arr = np.asarray(value, dtype=object).ravel()
    if arr.size == 0:
        return None
    text = str(arr[0]).strip()
    return text or None


def _read_raw(path: str) -> pd.DataFrame:
    try:
        return pd.read_pickle(path)
    except (ModuleNotFoundError, AttributeError, ImportError):
        pass
    # Compatibility aliases for pickles written by pandas < 0.20.
    import pandas.core.indexes as _indexes
    import pandas.core.indexes.base as _base

    sys.modules.setdefault("pandas.indexes", _indexes)
    sys.modules.setdefault("pandas.indexes.base", _base)
    sys.modules.setdefault("pandas.core.indexes.numeric", _base)
    try:
        return pd.read_pickle(path)
    except Exception as exc:  # pragma: no cover - depends on local pandas
        raise RuntimeError(
            "Could not read the original pickle with this pandas version. "
            "Convert it once in an old-pandas environment (see module docstring)."
        ) from exc


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    split_col = "trianTestLabel" if "trianTestLabel" in raw.columns else "trainTestLabel"
    df = pd.DataFrame(
        {
            "lot_name": raw["lotName"].astype(str),
            "wafer_index": raw["waferIndex"].astype(float).astype(int),
            "die_size": raw["dieSize"].astype(float),
            "failure_type": raw["failureType"].map(_label),
            "split": raw[split_col].map(_label),
            "wafer_map": raw["waferMap"].map(lambda m: np.asarray(m, dtype=np.uint8)),
        }
    )
    return df[CLEAN_COLS].reset_index(drop=True)


def load(path: str) -> pd.DataFrame:
    """Load either the original LSWMD.pkl or an already-cleaned pickle."""
    raw = _read_raw(path)
    if list(raw.columns) == CLEAN_COLS:
        return raw
    return clean(raw)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--convert", nargs=2, metavar=("SRC_PKL", "DST_PKL"),
                    help="read the original pickle and save a clean one")
    args = ap.parse_args()
    if not args.convert:
        ap.print_help()
        return
    src, dst = args.convert
    df = load(src)
    df.to_pickle(dst)
    labeled = df["failure_type"].notna().sum()
    print(f"saved {len(df):,} wafers ({labeled:,} labeled) from {df['lot_name'].nunique():,} lots -> {dst}")


if __name__ == "__main__":
    main()
