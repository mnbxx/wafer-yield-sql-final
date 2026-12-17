# KGD selection and stack yield: results

200 lots, 3,482 wafers, 5,109,206 dies, sort yield 92.68%, seed 0.
Risk for each half of the lots uses class rates from the other half.

## 1. From the wafer maps

Fail rate by number of failing neighbors:

| nbr_b | n_die | p_fail | vs_0_nbrs |
|---|---|---|---|
| 0 | 3,487,312 | 0.0364 | 1.0x |
| 1 | 1,037,227 | 0.0961 | 2.6x |
| 2 | 356,488 | 0.1698 | 4.7x |
| 3 | 128,445 | 0.2536 | 7.0x |
| 4 | 48,928 | 0.3686 | 10.1x |
| 5 | 22,066 | 0.5683 | 15.6x |
| 6 | 10,938 | 0.6840 | 18.8x |
| 7 | 7,480 | 0.8374 | 23.0x |
| 8 | 10,322 | 0.9547 | 26.3x |

Fail rate by edge ring and failing neighbors:

| ring \ failing nbrs | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.1116 | 0.2281 | 0.3221 | 0.4296 | 0.5797 | 0.7691 | 0.8387 | 0.9715 |  |
| 2 | 0.0441 | 0.0895 | 0.1352 | 0.1835 | 0.2504 | 0.4014 | 0.6182 | 0.8087 | 0.9737 |
| 3 | 0.0415 | 0.0832 | 0.1286 | 0.1754 | 0.2706 | 0.4817 | 0.7515 | 0.8567 | 0.9681 |
| 4+ | 0.0272 | 0.0678 | 0.1246 | 0.2057 | 0.3188 | 0.5353 | 0.6577 | 0.8043 | 0.9362 |

Fail rate by edge ring (1 = outermost):

| edge_ring | n_die | p_fail |
|---|---|---|
| 1 | 557,739 | 0.2128 |
| 2 | 522,764 | 0.0934 |
| 3 | 490,256 | 0.0727 |
| 4 | 453,745 | 0.0631 |
| 5 | 418,851 | 0.0581 |
| 6 | 383,870 | 0.0568 |
| 7 | 343,459 | 0.0566 |
| 8 | 303,321 | 0.0585 |

Passing dies: 4,735,456. On the outer ring: 9.27%.
Next to 2+ failing dies: 9.24%. Either: 16.86%.

## 2. Baseline case

eps 0.01, outer ring x1.0, bond yield 0.999 per die,
stacking overhead 4.0 dies. Random stacking unless "tiered".

| stack | rule | stacking | kept_per_wafer | stack_yield | good_stacks_per_wafer | change_vs_all_pass_pct | escaped_bad_dies_per_stack | cost_per_good_stack |
|---|---|---|---|---|---|---|---|---|
| 8 | all_pass | random | 1360.0 | 0.9857 | 167.57 | +0.00% | 0.0064 | 12.81 |
| 8 | drop_outer_ring | random | 1233.9 | 0.9872 | 152.27 | -9.13% | 0.0048 | 13.69 |
| 8 | drop_gdbn2 | random | 1234.4 | 0.9878 | 152.41 | -9.04% | 0.0043 | 13.68 |
| 8 | drop_both | random | 1130.6 | 0.9887 | 139.74 | -16.61% | 0.0033 | 14.55 |
| 8 | drop_above_breakeven | random | 1359.8 | 0.9860 | 167.59 | +0.01% | 0.0061 | 12.81 |
| 8 | all_pass | tiered | 1360.0 | 0.9859 | 167.60 | +0.02% | 0.0064 | 12.81 |
| 8 | drop_both | tiered | 1130.6 | 0.9888 | 139.74 | -16.61% | 0.0033 | 14.55 |
| 12 | all_pass | random | 1360.0 | 0.9786 | 110.91 | +0.00% | 0.0096 | 17.32 |
| 12 | drop_outer_ring | random | 1233.9 | 0.9809 | 100.86 | -9.06% | 0.0073 | 18.63 |
| 12 | drop_gdbn2 | random | 1234.4 | 0.9818 | 100.99 | -8.95% | 0.0064 | 18.60 |
| 12 | drop_both | random | 1130.6 | 0.9832 | 92.63 | -16.48% | 0.0050 | 19.91 |
| 12 | drop_above_breakeven | random | 1359.8 | 0.9790 | 110.94 | +0.03% | 0.0092 | 17.31 |
| 12 | all_pass | tiered | 1360.0 | 0.9790 | 110.96 | +0.04% | 0.0096 | 17.31 |
| 12 | drop_both | tiered | 1130.6 | 0.9832 | 92.63 | -16.48% | 0.0050 | 19.91 |

cost_per_good_stack = (dies per wafer + stacks per wafer x overhead) / good stacks per wafer.

Difference from keeping all passing dies, good stacks per wafer (lot bootstrap, 500 resamples):

| stack | rule | diff_good_stacks_per_wafer | ci95_lo | ci95_hi |
|---|---|---|---|---|
| 8 | drop_outer_ring | -15.305 | -16.667 | -14.097 |
| 8 | drop_gdbn2 | -15.159 | -16.507 | -13.719 |
| 8 | drop_both | -27.838 | -29.530 | -26.518 |
| 12 | drop_outer_ring | -10.052 | -10.984 | -9.285 |
| 12 | drop_gdbn2 | -9.927 | -10.875 | -8.975 |
| 12 | drop_both | -18.283 | -19.331 | -17.299 |

Formula vs. building the stacks (20 runs):

| stack | rule | formula | simulated | sim_sd | z |
|---|---|---|---|---|---|
| 8 | all_pass | 167.569 | 167.570 | 0.025 | +0.25 |
| 8 | drop_both | 139.739 | 139.738 | 0.028 | -0.10 |

Defects per 100 stacks by source:

| rule | stack | source | defects_per_100_stacks | share_of_kept_dies | cum_share |
|---|---|---|---|---|---|
| all_pass | 8 | Bond / stacking (assumed) | 0.800 |  | 0.56 |
| all_pass | 8 | Escape, other dies | 0.275 | 0.831 | 0.75 |
| all_pass | 8 | Escape, outer ring die | 0.200 | 0.093 | 0.89 |
| all_pass | 8 | Escape, die with >=2 failing neighbors | 0.163 | 0.076 | 1.00 |
| all_pass | 12 | Bond / stacking (assumed) | 1.200 |  | 0.56 |
| all_pass | 12 | Escape, other dies | 0.413 | 0.831 | 0.75 |
| all_pass | 12 | Escape, outer ring die | 0.300 | 0.093 | 0.89 |
| all_pass | 12 | Escape, die with >=2 failing neighbors | 0.245 | 0.076 | 1.00 |
| drop_both | 8 | Bond / stacking (assumed) | 0.800 |  | 0.71 |
| drop_both | 8 | Escape, other dies | 0.331 | 1.000 | 1.00 |
| drop_both | 8 | Escape, die with >=2 failing neighbors | 0.000 | 0.000 | 1.00 |
| drop_both | 8 | Escape, outer ring die | 0.000 | 0.000 | 1.00 |
| drop_both | 12 | Bond / stacking (assumed) | 1.200 |  | 0.71 |
| drop_both | 12 | Escape, other dies | 0.496 | 1.000 | 1.00 |
| drop_both | 12 | Escape, die with >=2 failing neighbors | 0.000 | 0.000 | 1.00 |
| drop_both | 12 | Escape, outer ring die | 0.000 | 0.000 | 1.00 |

## 3. Sensitivity

Good stacks per wafer vs. keeping all passing dies (outer ring x1, bond 0.999):

| eps | stack | best_rule_supply | chg_drop_outer_ring_pct | chg_drop_gdbn2_pct | chg_drop_both_pct | chg_tiered_all_pass_pct | chg_drop_above_breakeven_pct | breakeven_share_dropped |
|---|---|---|---|---|---|---|---|---|
| 0.002 | 8 | tiered_all_pass | -9.24% | -9.20% | -16.81% | +0.00% | +0.00% | 0.00% |
| 0.002 | 12 | tiered_all_pass | -9.23% | -9.18% | -16.79% | +0.00% | +0.00% | 0.00% |
| 0.005 | 8 | tiered_all_pass | -9.20% | -9.14% | -16.74% | +0.01% | +0.00% | 0.01% |
| 0.005 | 12 | tiered_all_pass | -9.17% | -9.09% | -16.67% | +0.01% | +0.01% | 0.01% |
| 0.01 | 8 | tiered_all_pass | -9.13% | -9.04% | -16.61% | +0.02% | +0.01% | 0.01% |
| 0.01 | 12 | tiered_all_pass | -9.06% | -8.95% | -16.48% | +0.04% | +0.03% | 0.01% |
| 0.02 | 8 | tiered_all_pass | -8.99% | -8.85% | -16.35% | +0.06% | +0.04% | 0.01% |
| 0.02 | 12 | tiered_all_pass | -8.84% | -8.65% | -16.09% | +0.11% | +0.07% | 0.03% |
| 0.05 | 8 | tiered_all_pass | -8.53% | -8.27% | -15.56% | +0.20% | +0.10% | 0.05% |
| 0.05 | 12 | tiered_all_pass | -8.16% | -7.78% | -14.90% | +0.39% | +0.18% | 0.16% |
| 0.1 | 8 | tiered_all_pass | -7.69% | -7.25% | -14.15% | +0.58% | +0.25% | 0.22% |
| 0.1 | 12 | tiered_all_pass | -6.89% | -6.24% | -12.75% | +1.15% | +0.51% | 0.33% |

drop_above_breakeven removes only dies with risk above about 1/N.

Cost per good stack vs. keeping all passing dies (overhead 4.0, negative = cheaper):

| eps | stack | best_rule_cost | costchg_drop_outer_ring_pct | costchg_drop_gdbn2_pct | costchg_drop_both_pct | costchg_tiered_all_pass_pct |
|---|---|---|---|---|---|---|
| 0.002 | 8 | tiered_all_pass | +6.95% | +6.91% | +13.79% | -0.00% |
| 0.002 | 12 | tiered_all_pass | +7.76% | +7.71% | +15.39% | -0.00% |
| 0.005 | 8 | tiered_all_pass | +6.90% | +6.84% | +13.69% | -0.01% |
| 0.005 | 12 | tiered_all_pass | +7.68% | +7.60% | +15.23% | -0.01% |
| 0.01 | 8 | tiered_all_pass | +6.82% | +6.73% | +13.51% | -0.02% |
| 0.01 | 12 | tiered_all_pass | +7.56% | +7.43% | +14.97% | -0.04% |
| 0.02 | 8 | tiered_all_pass | +6.65% | +6.50% | +13.16% | -0.06% |
| 0.02 | 12 | tiered_all_pass | +7.30% | +7.08% | +14.43% | -0.11% |
| 0.05 | 8 | tiered_all_pass | +6.12% | +5.82% | +12.10% | -0.20% |
| 0.05 | 12 | tiered_all_pass | +6.50% | +6.07% | +12.83% | -0.39% |
| 0.1 | 8 | tiered_all_pass | +5.15% | +4.66% | +10.26% | -0.57% |
| 0.1 | 12 | tiered_all_pass | +5.04% | +4.33% | +10.06% | -1.14% |

Best rule for good stacks per wafer, count over eps x bond yield:

| stack | edge_mult | best_rule_supply |
|---|---|---|
| 8 | 1 | tiered_all_pass: 12 |
| 8 | 2 | tiered_all_pass: 12 |
| 8 | 3 | tiered_all_pass: 12 |
| 12 | 1 | tiered_all_pass: 12 |
| 12 | 2 | tiered_all_pass: 12 |
| 12 | 3 | tiered_all_pass: 12 |

Best rule for cost per good stack, count over eps x outer ring multiplier x bond yield:

| stack | overhead | best_rule_cost |
|---|---|---|
| 8 | 0 | tiered_all_pass: 36 |
| 8 | 4 | tiered_all_pass: 36 |
| 8 | 16 | tiered_all_pass: 30, drop_above_breakeven: 4, drop_outer_ring: 2 |
| 12 | 0 | tiered_all_pass: 36 |
| 12 | 4 | tiered_all_pass: 36 |
| 12 | 16 | tiered_all_pass: 32, drop_above_breakeven: 2, drop_outer_ring: 2 |

Bond yield scales every rule by the same factor, so it does not change which rule gives the
most good stacks. Section 1 is measured; sections 2 and 3 depend on the assumed inputs.

(176 s)
