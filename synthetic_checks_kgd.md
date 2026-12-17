# Checks on synthetic wafers

seed 7, escape fraction 0.05

| # | check | result | detail |
|---|---|---|---|
| 1 | edge ring and neighbor count match a brute-force loop | pass | 156 dies |
| 2 | predicted escape rate vs true, by ring and by neighbors | pass | pred/true 0.89 to 1.06 (13 groups), 916,800 dies, 4204 true escapes |
| 3 | outer ring escapes 3x: wrong vs right assumption | pass | outer ring pred/true 0.29 with x1, 0.98 with x3 |
| 4 | good stacks per wafer: formula vs stacking true bad dies | pass | 166.547 vs 166.442 (-0.06%) |
| 5 | dies next to 2+ failing dies hold more escapes | pass | 0.0166 vs 0.0035 (4.7x), 11.4% of passing dies |
| 6 | tiered stacking >= random stacking | pass | 12-high 108.876 vs 108.417 |

By edge ring:

| ring_b | n_pass | pred_rate | true_rate | true_escapes | pred/true |
|---|---|---|---|---|---|
| 1 | 8.858e+04 | 0.008692 | 0.009156 | 811 | 0.9494 |
| 2 | 8.844e+04 | 0.006071 | 0.005914 | 523 | 1.027 |
| 3 | 8.596e+04 | 0.004741 | 0.004711 | 405 | 1.006 |
| 4 | 5.755e+05 | 0.004222 | 0.004284 | 2465 | 0.9856 |

By failing neighbors:

| nbr_b | n_pass | pred_rate | true_rate | true_escapes | pred/true |
|---|---|---|---|---|---|
| 0 | 5.28e+05 | 0.002856 | 0.002844 | 1502 | 1.004 |
| 1 | 2.15e+05 | 0.004959 | 0.005182 | 1114 | 0.9568 |
| 2 | 6.526e+04 | 0.008258 | 0.00875 | 571 | 0.9439 |
| 3 | 1.886e+04 | 0.01593 | 0.01527 | 288 | 1.043 |
| 4 | 6357 | 0.03342 | 0.03382 | 215 | 0.9882 |
| 5 | 2701 | 0.06368 | 0.05998 | 162 | 1.062 |
| 6 | 1370 | 0.105 | 0.1015 | 139 | 1.035 |
| 7 | 654 | 0.1894 | 0.1911 | 125 | 0.9907 |
| 8 | 231 | 0.3399 | 0.381 | 88 | 0.8923 |

