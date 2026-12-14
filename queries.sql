-- Analysis queries. Each block starts with "-- name: <id>" so
-- analyze.py can run them one by one and save each result as CSV.

-- name: check_counts
-- Cross-check: SQL die counts must equal the counts computed in Python at load time.
SELECT COUNT(*)                                          AS n_wafers,
       SUM(CASE WHEN s.n_die  = w.n_die_py  THEN 0 ELSE 1 END) AS die_mismatch,
       SUM(CASE WHEN s.n_fail = w.n_fail_py THEN 0 ELSE 1 END) AS fail_mismatch
FROM wafer w
JOIN (SELECT wafer_key,
             COUNT(*)                   AS n_die,
             SUM(status = 2)            AS n_fail
      FROM die GROUP BY wafer_key) s USING (wafer_key);

-- name: wafer_yield
-- Die yield of every wafer.
SELECT w.wafer_key,
       w.lot_name,
       w.wafer_index,
       COALESCE(w.failure_type, 'unlabeled')       AS failure_type,
       COUNT(*)                                     AS n_die,
       SUM(d.status = 2)                            AS n_fail,
       ROUND(1.0 * SUM(d.status = 1) / COUNT(*), 4) AS die_yield
FROM wafer w
JOIN die d USING (wafer_key)
GROUP BY w.wafer_key
ORDER BY die_yield;

-- name: lot_yield
-- Lot yield = pass dies / all dies in the lot, plus the wafer-to-wafer spread.
WITH wy AS (
    SELECT w.lot_name,
           w.wafer_key,
           COUNT(*)          AS n_die,
           SUM(d.status = 1) AS n_pass
    FROM wafer w JOIN die d USING (wafer_key)
    GROUP BY w.wafer_key
)
SELECT lot_name,
       COUNT(*)                                       AS n_wafers,
       SUM(n_die)                                     AS n_die,
       ROUND(1.0 * SUM(n_pass) / SUM(n_die), 4)       AS lot_yield,
       ROUND(MIN(1.0 * n_pass / n_die), 4)            AS worst_wafer_yield,
       ROUND(MAX(1.0 * n_pass / n_die), 4)            AS best_wafer_yield
FROM wy
GROUP BY lot_name
ORDER BY lot_yield;

-- name: bottom_lots
-- Lots more than 2 standard deviations below the mean lot yield (candidates for review).
WITH ly AS (
    SELECT w.lot_name,
           1.0 * SUM(d.status = 1) / COUNT(*) AS lot_yield
    FROM wafer w JOIN die d USING (wafer_key)
    GROUP BY w.lot_name
),
stats AS (
    SELECT AVG(lot_yield) AS mu,
           AVG(lot_yield * lot_yield) - AVG(lot_yield) * AVG(lot_yield) AS var
    FROM ly
)
-- SQLite has no SQRT() by default, so compare squared deviation with 4 * variance.
SELECT ly.lot_name,
       ROUND(ly.lot_yield, 4)            AS lot_yield,
       ROUND(stats.mu, 4)                AS mean_lot_yield,
       ROUND(ly.lot_yield - stats.mu, 4) AS deviation
FROM ly CROSS JOIN stats
WHERE ly.lot_yield < stats.mu
  AND (ly.lot_yield - stats.mu) * (ly.lot_yield - stats.mu) > 4 * stats.var
ORDER BY ly.lot_yield;

-- name: zone_yield_by_pattern
-- Yield in the center / mid / edge zone for each failure pattern.
SELECT COALESCE(w.failure_type, 'unlabeled') AS failure_type,
       z.zone,
       COUNT(*)                               AS n_die,
       ROUND(1.0 * SUM(z.status = 1) / COUNT(*), 4) AS zone_yield
FROM die_zone z
JOIN wafer w USING (wafer_key)
GROUP BY failure_type, z.zone
ORDER BY failure_type, CASE z.zone WHEN 'center' THEN 1 WHEN 'mid' THEN 2 ELSE 3 END;

-- name: edge_loss_by_wafer
-- Edge yield loss per wafer: center-zone yield minus edge-zone yield.
-- A large positive value means the wafer loses dies mainly at the edge.
SELECT w.wafer_key,
       w.lot_name,
       COALESCE(w.failure_type, 'unlabeled') AS failure_type,
       ROUND(AVG(CASE WHEN z.zone = 'center' THEN (z.status = 1) END), 4) AS center_yield,
       ROUND(AVG(CASE WHEN z.zone = 'edge'   THEN (z.status = 1) END), 4) AS edge_yield,
       ROUND(AVG(CASE WHEN z.zone = 'center' THEN (z.status = 1) END)
           - AVG(CASE WHEN z.zone = 'edge'   THEN (z.status = 1) END), 4) AS edge_loss
FROM die_zone z
JOIN wafer w USING (wafer_key)
GROUP BY w.wafer_key
ORDER BY edge_loss DESC;

-- name: radial_profile_by_pattern
-- Fail rate in 10 equal-area rings (bins of r^2; 0 = center, 9 = outermost) per pattern.
-- Equal-area rings hold similar die counts, so every point has a comparable sample size.
SELECT COALESCE(w.failure_type, 'unlabeled')       AS failure_type,
       MIN(CAST(z.r2 * 100 AS INTEGER) / 10, 9)    AS r2_bin,
       COUNT(*)                                    AS n_die,
       ROUND(1.0 * SUM(z.status = 2) / COUNT(*), 4) AS fail_rate
FROM die_zone z
JOIN wafer w USING (wafer_key)
WHERE z.r2 <= 1.0
GROUP BY failure_type, r2_bin
ORDER BY failure_type, r2_bin;

-- name: pattern_summary
-- How many wafers of each pattern, and their mean / worst yield.
WITH wy AS (
    SELECT w.wafer_key,
           COALESCE(w.failure_type, 'unlabeled') AS failure_type,
           1.0 * SUM(d.status = 1) / COUNT(*)    AS y
    FROM wafer w JOIN die d USING (wafer_key)
    GROUP BY w.wafer_key
)
SELECT failure_type,
       COUNT(*)            AS n_wafers,
       ROUND(AVG(y), 4)    AS mean_yield,
       ROUND(MIN(y), 4)    AS worst_yield
FROM wy
GROUP BY failure_type
ORDER BY mean_yield;
