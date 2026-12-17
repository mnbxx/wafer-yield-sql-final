# KGD selection and stack yield from wafer sort maps

## Question

If passing dies from these wafers were stacked 8 or 12 high, as in HBM, one bad die that
passed sort ruins the whole stack. Should some passing dies (outer ring, dies next to fails)
be left out, and what does that cost in good stacks per wafer?

WM-811K only has sort results. It has no final test, burn-in or stack data, so I split the
work into what I can measure and what I have to assume.

Data: the same 200 lots as the wafer yield analysis (3,482 wafers, 5,109,206 dies, sort yield 92.7%).

## Measured on the wafer maps

- A die with no failing neighbors fails sort 3.6% of the time. With 4 failing neighbors it
  fails 36.9% (10x), and with all 8 failing, 95.5%. (fig_kgd_1)
- The outermost ring fails 21.3%, against about 5.7% from ring 5 inward (3.7x). This matches
  the radius zone result in FINDINGS.md, where the edge zone had the largest loss.
- The edge effect is not just clustering: with zero failing neighbors, an outer ring die
  still fails 11.2%, against 2.7% for dies 4+ rings in.
- Of 4,735,456 passing dies, 9.3% are on the outer ring and 9.2% are next to 2+ failing dies
  (16.9% either). A rule that drops these dies gives up that much supply.

## Under assumed inputs

How I turned sort results into a risk for each passing die: defects cluster, so I take the
fail rate of dies in the same position class (edge ring x failing neighbors) and assume sort
misses a fixed fraction eps of bad dies. Then P(bad | passed) = p/(1-eps) x eps/(1-p).
Class rates come from the other half of the lots. eps, an extra escape factor for the outer
ring, bond yield and stacking cost are inputs that I swept.

Baseline (eps 1%, outer ring x1, bond yield 99.9% per die), 12-high:

- Keeping every passing die: 110.9 good stacks per wafer, stack yield 97.9%.
- Bad dies are concentrated: the outer ring and dies next to 2+ fails are 16.9% of the
  kept dies but hold 57% of the expected escapes (31% and 26%). (fig_kgd_3)
- Dropping the outer ring / dies with 2+ failing neighbors / both cuts bad dies per stack
  by 24% / 33% / 48%, but also cuts good stacks by 9.1% / 9.0% / 16.5%. For dropping both,
  that is -18.3 stacks per wafer (lot bootstrap 95% CI -19.3 to -17.3). (fig_kgd_2)
- Dropping only dies above the break-even risk (about 1/N) removes 0.01% of dies, almost all
  with nearly every neighbor failing, and changes good stacks by +0.03%.
- In this setup the assumed bond loss (1.2 defects per 100 stacks) is larger than all die
  escapes together (0.96 per 100 stacks).

Over the whole range (eps 0.2% to 10%, outer ring x1 to x3, 8 and 12 high, fig_kgd_4):

- None of the blanket rules gave more good stacks per wafer anywhere in the range. At eps 10%
  and 12-high, dropping both groups still loses 12.8%.
- Keeping all dies but stacking dies of similar risk together was the best option in every
  case. The gain is small: +0.04% at eps 1%, +1.2% at eps 10% (12-high).
- On cost per good stack, dropping dies only won when one stacking run was assumed to cost
  as much as 16 core dies, and then only in 6 of 36 settings for 8-high and 4 of 36 for 12-high.

## What I took from it

- The neighbor and edge signals are strong in real sort data, and they do point at where
  escapes would sit. But even the riskiest classes have a low absolute risk (well below 1/N),
  so throwing those dies away costs more stacks than the bad stacks it prevents.
- So dropping the edge or bad-neighborhood dies is a quality decision (fewer escapes per stack,
  lower risk of a later field fail), not a yield decision. It has to be justified by what an
  escape costs after stacking, which this model does not include.
- Sorting dies by risk before stacking keeps every die and still helps a little, more when
  escapes are frequent and stacks are tall.

## What I would need from a real line

- Sort-pass dies that fail at stack or final test, grouped by edge ring and neighbor count.
  That gives eps directly instead of assuming it.
- Whether escapes follow the same clustering as sort fails. My model assumes they do. I only
  checked that on synthetic data.
- The cost of an escape found after stacking or in the field, the value of dropped dies in
  other products, and the real bond yield per layer.

## Checks and limits

- Before using real data I ran the method on synthetic wafers where the hidden bad dies are
  known (synthetic_checks_kgd.md): predicted vs. true escape rate, a wrong outer ring
  assumption, formula vs. actually stacking the bad dies.
- SQL class counts are compared with pandas and the run stops if they differ. The stack
  formula matched building the stacks at random (z = +0.25 and -0.10, 20 runs).
- Everything after "Measured" depends on the assumed inputs. WM-811K is public data with no
  product type, so this is not HBM data.
- I used an AI coding assistant for parts of the code and checked each step with the tests above.
