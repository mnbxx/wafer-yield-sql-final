# Wafer-map yield analysis with SQL (WM-811K)

Personal project on public data, developed September–December 2026 and uploaded to GitHub in
December 2026. It loads die-level wafer maps into SQLite, computes wafer, lot and radial-zone yield in
SQL, flags low lots, and links each spatial fail pattern to candidate process and test causes.

Results and interpretation are in [FINDINGS.md](FINDINGS.md). In short: most yield loss is spread
across ordinary wafers; of five flagged low lots, two were single-wafer lots (one likely a test or data
problem), one showed a repeated position-dependent fail, and two were low on every wafer (24 wafers at
11–63 %, 4 wafers at 18–26 %), which makes them lot-level excursion candidates. A zone
metric that ignored the normal edge loss matched only half of the Center labels; subtracting that
baseline raised agreement from 49.9 % to 84.7 %.

![Zone yield by pattern](fig2_zone_yield_by_pattern.png)

## Data

WM-811K (`LSWMD.pkl`): 811,457 wafer maps from 46,393 lots, with values 0 = no die, 1 = pass, 2 = fail.
About 173k wafers carry one of nine pattern labels (Center, Donut, Edge-Loc, Edge-Ring, Loc, Random,
Scratch, Near-full, none). Download it from Kaggle (search "WM-811K wafer map") and save it as
`data/LSWMD.pkl`. The data file is not committed.

## Run

All files sit in the repository root; run the commands from there.

```bash
pip install -r requirements.txt

# test the pipeline on synthetic data first
python make_synthetic.py data/synthetic_LSWMD.pkl --lots 60
python build_db.py data/synthetic_LSWMD.pkl --mode lots --n 60 --db output/test.db
python analyze.py --db output/test.db --out output/test

# real data: whole lots, for lot-level yield
python build_db.py data/LSWMD.pkl --mode lots --n 200 --db output/wafer_lots.db
python analyze.py --db output/wafer_lots.db --out output/lots

# real data: balanced sample per pattern, for pattern comparison
python build_db.py data/LSWMD.pkl --mode per-class --n 1000 --db output/wafer_pattern.db
python analyze.py --db output/wafer_pattern.db --out output/pattern

# key numbers from both runs, plus fig6
python findings.py --lots output/lots --pattern output/pattern --pattern-db output/wafer_pattern.db
```

If `LSWMD.pkl` does not open with your pandas version, convert it once in an environment with an older
pandas (see `load_wm811k.py`).

## Files

- `schema.sql`: `wafer` and `die` tables and the `die_zone` view (center, mid, edge by normalized radius)
- `queries.sql`: wafer, lot, low-lot, zone, edge-loss and radial-profile queries
- `build_db.py`: sampling and bulk load into SQLite
- `analyze.py`: runs every query, saves CSVs and figures, writes `summary.md` to the output folder
- `findings.py`: collects the key numbers from both runs and draws `fig6_label_check.png`
- `make_synthetic.py`, `load_wm811k.py`: synthetic test data and loading helpers
- `summary_lots.md`, `summary_pattern.md`, `fig1`–`fig6`: outputs from the real-data runs
- `pattern_cause_hypotheses.md`: pattern to candidate process and test causes

## Checks

- Die and fail counts aggregated in SQL must equal the counts computed in Python at load time, or
  `analyze.py` stops.
- Edge-Ring wafers should show the largest center-to-edge yield gap and Center and Donut the most
  negative one; the pipeline was run on synthetic wafers with known patterns before the real data.

## Limits

- Zone boundaries (r ≤ 0.5, 0.5–0.8, > 0.8 of the map half-width) are my own choice, not a fab standard.
- WM-811K has no process history, so cause links are hypotheses only.
- Per-class mode is a balanced sample, so its overall yield is not a real yield.

## KGD selection and stack yield

Uses the same die-level sort results to look at a backend question: if passing dies are
stacked 8 or 12 high, which ones should be left out, and how many good stacks does that cost?
Sort fail rate by edge ring and failing neighbors is measured from the maps. Escape fraction,
bond yield and stacking cost are not in WM-811K, so they are inputs and I swept them.

```
python make_synthetic_kgd.py          # checks on fake wafers with known bad dies
python run_kgd_stack.py --pkl data/LSWMD.pkl --lots-file lots_200.txt   # writes results_kgd/
python make_figures_kgd.py --res results_kgd
```

Files: `kgd_lib.py`, `run_kgd_stack.py`, `kgd_queries.sql`, `make_synthetic_kgd.py`,
`make_figures_kgd.py`, `lots_200.txt` (the 200 lots used in both analyses). The committed results are
`summary_kgd_stack.md` and the `kgd_*.csv` files in the repository root; the write-up is in
`FINDINGS_kgd_stack.md`.
