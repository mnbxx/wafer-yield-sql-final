# Findings: wafer-map yield analysis (WM-811K)

Numbers come from `summary_lots.md` and `summary_pattern.md` (written by `analyze.py`) and from
`findings.py`. Two samples are used. Lots mode loads whole lots (200 lots, 3,482 wafers, 5,109,206
dies) and is the source of every yield and lot number below. Per-class mode loads a balanced sample
of each failure label (7,570 wafers) and is used only to compare patterns; its overall yield is not a
real yield.

## Yield is lost broadly, not in a few bad wafers

Overall die yield is 92.7 % and the median wafer yield is 91.6 %. The worst 10 % of wafers hold only
23.5 % of all fail dies, so most of the loss is spread across ordinary wafers rather than concentrated
in a few bad ones (see `fig1_wafer_yield_hist.png`).

## Five low lots, three different stories

Five lots fall below the mean lot yield by more than 2σ, and the robust rule (median and MAD,
robust z < −3) flags the same five. Looking at each one changed the conclusion:

- Two are single-wafer lots, so a lot-level call is not possible. One of them, lot15135, sits at 0 %
  yield, which points to a test or data problem before a process one.
- lot14401 has three wafers that fail in the same place, a vertical band through the center. A
  repeated, position-dependent fail like this is systematic, not random.
- Two lots are low on every wafer, so they are the lot-level excursion candidates. lot2688 has 24
  wafers at 11–63 % yield, 12 of them below 50 %. lot23046 has only 4 wafers, but all of them sit at
  18–26 %. lot2688 has more wafers behind it; lot23046 is lower and more uniform. WM-811K has no
  process history, so I cannot say what caused either one.

The first version of the lot table labeled single-wafer lots as "whole lot low", and the 0 % lot
dragged the mean and σ. The table now shows the wafer count, marks single-wafer lots as "cannot
judge", and adds the robust rule (`fig5_lowest_lots.png`).

## Normal wafers already lose yield at the edge

Wafers labeled "none" lose 5.7 points from center to edge, and the outermost ring fails at 23.9 %,
four times the lowest ring (6.0 %). Pattern effects are therefore measured as the excess over this
baseline. Edge-Ring's center-to-edge gap falls from 20.5 to 14.8 points once the baseline is removed;
Edge-Loc's excess is 10.5 points (`fig2_zone_yield_by_pattern.png`).

Excess fails peak at r ≈ 0.22 for Center, 0.39 for Donut and 0.97 for Edge-Ring, where r runs from
0 at the center to 1 at the edge (`fig3_radial_profile_by_pattern.png`).

## Checking the zone metric against the labels

A simple metric (center minus edge yield, at least 5 points) agreed with only 49.9 % of Center-labeled
wafers. The cause was the normal edge loss above: it cancels part of a center loss. Comparing center
with mid radius, after subtracting the "none" baseline, raised Center agreement to 84.7 %.

| Label | Simple metric | Baseline-adjusted metric |
|---|---|---|
| Center | 49.9 % | 84.7 % |
| Edge-Ring | 99.7 % | 94.3 % |
| Edge-Loc | 95.3 % | 79.8 % |
| Donut | 92.4 % | 83.8 % |

Agreement dropped for the other labels, so I looked at the wafers that still disagree
(`fig6_label_check.png`). Most are cases the zone metric cannot see: a thin edge ring, a small cluster
on one side of the edge, or a donut at an unusual radius. Only a few look mislabeled. Next steps would
be an edge band defined by die count, angular sectors for Edge-Loc, and a radius-peak test for Donut.

## Yield and die count

On wafers without a pattern, yield rises with the number of dies per wafer: 69.2 % below 500 dies
(25 wafers), 86.8 % for 500–1,000, 92.4 % for 1,000–2,000 and 96.8 % at 2,000 or more. Fewer dies per
wafer means larger dies, so this matches a defect-density (Poisson) yield model, although product
differences may also be mixed in.

## From pattern to cause

`pattern_cause_hypotheses.md` lists, for each pattern, the process steps to check first and the
test-side causes to rule out. They are hypotheses: WM-811K has no process history.

## Limits

- No process history, so causes are hypotheses only.
- Zone boundaries (r 0.5 and 0.8) and thresholds are my own choices, not fab standards.
- Some lots are incomplete (12 single-wafer lots).
- Labels were assigned by people, and some disagree with the maps.
