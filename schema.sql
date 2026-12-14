-- Wafer-map yield database (SQLite)
-- die.status: 1 = pass, 2 = fail (WM-811K convention; 0 = no die is not stored)

DROP VIEW  IF EXISTS die_zone;
DROP TABLE IF EXISTS die;
DROP TABLE IF EXISTS wafer;

CREATE TABLE wafer (
    wafer_key     INTEGER PRIMARY KEY,
    lot_name      TEXT    NOT NULL,
    wafer_index   INTEGER NOT NULL,
    n_rows        INTEGER NOT NULL,      -- map height (y)
    n_cols        INTEGER NOT NULL,      -- map width  (x)
    die_size      REAL,
    failure_type  TEXT,                  -- NULL = unlabeled
    split         TEXT,                  -- Training / Test / NULL
    n_die_py      INTEGER NOT NULL,      -- counts computed in Python at load time,
    n_fail_py     INTEGER NOT NULL       -- kept only to cross-check the SQL results
);

CREATE TABLE die (
    wafer_key  INTEGER NOT NULL REFERENCES wafer(wafer_key),
    x          INTEGER NOT NULL,
    y          INTEGER NOT NULL,
    status     INTEGER NOT NULL CHECK (status IN (1, 2))
);

-- Radial zone of every die, from its normalized distance to the map center.
-- r^2 is compared directly so no sqrt() is needed in SQLite.
--   center: r <= 0.5   mid: 0.5 < r <= 0.8   edge: r > 0.8
CREATE VIEW die_zone AS
SELECT d.wafer_key,
       d.x,
       d.y,
       d.status,
       r2,
       CASE
           WHEN r2 <= 0.25 THEN 'center'
           WHEN r2 <= 0.64 THEN 'mid'
           ELSE 'edge'
       END AS zone
FROM (
    SELECT d.*,
           ((d.x + 0.5 - w.n_cols / 2.0) / (w.n_cols / 2.0)) * ((d.x + 0.5 - w.n_cols / 2.0) / (w.n_cols / 2.0))
         + ((d.y + 0.5 - w.n_rows / 2.0) / (w.n_rows / 2.0)) * ((d.y + 0.5 - w.n_rows / 2.0) / (w.n_rows / 2.0)) AS r2
    FROM die d
    JOIN wafer w USING (wafer_key)
) AS d;
