-- queries on kgd_die (one row per die, made by run_kgd_stack.py)
-- edge_ring: 1 = outermost ring of dies
-- nbr_fail: failing dies among the 8 neighbors
-- fail: 1 = failed wafer sort

-- name: class_rates
-- fail rate by edge ring x failing neighbors (ring 4 = 4 and above)
SELECT MIN(edge_ring, 4)   AS ring_b,
       nbr_fail            AS nbr_b,
       COUNT(*)            AS n_die,
       SUM(fail)           AS n_fail,
       ROUND(AVG(fail), 6) AS p_fail
FROM kgd_die
GROUP BY ring_b, nbr_b
ORDER BY ring_b, nbr_b;

-- name: kgd_pool_share
-- passing dies: how many are on the outer ring / next to 2+ fails
SELECT COUNT(*) AS pass_dies,
       ROUND(AVG(CASE WHEN edge_ring = 1 THEN 1.0 ELSE 0 END), 4) AS share_outer_ring,
       ROUND(AVG(CASE WHEN nbr_fail >= 2 THEN 1.0 ELSE 0 END), 4) AS share_2plus_fail_nbrs,
       ROUND(AVG(CASE WHEN edge_ring = 1 OR nbr_fail >= 2 THEN 1.0 ELSE 0 END), 4) AS share_either
FROM kgd_die
WHERE fail = 0;

-- name: wafer_kgd
-- per wafer: sort yield and passing dies each rule would remove
SELECT lot, wafer_id,
       COUNT(*) AS dies,
       SUM(1 - fail) AS pass_dies,
       ROUND(1.0 * SUM(1 - fail) / COUNT(*), 4) AS sort_yield,
       SUM(CASE WHEN fail = 0 AND edge_ring = 1 THEN 1 ELSE 0 END) AS pass_outer_ring,
       SUM(CASE WHEN fail = 0 AND nbr_fail >= 2 THEN 1 ELSE 0 END) AS pass_2plus_fail_nbrs
FROM kgd_die
GROUP BY lot, wafer_id
ORDER BY sort_yield;

-- name: ring_fail_rate
-- fail rate by edge ring (compare with the radius zone result in FINDINGS.md)
SELECT edge_ring, COUNT(*) AS n_die, ROUND(AVG(fail), 4) AS p_fail
FROM kgd_die
WHERE edge_ring <= 8
GROUP BY edge_ring
ORDER BY edge_ring;
