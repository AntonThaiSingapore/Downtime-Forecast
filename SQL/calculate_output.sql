-- SQLite. Load data/raw/raw_data.csv into the raw_data table in CSV row order.
-- This query returns the full CSV with its output column recalculated.
WITH machine_readings AS (
    SELECT
        raw_data.*,
        rowid AS source_row,
        ROW_NUMBER() OVER machine_timeline AS reading_number,
        CAST(NULLIF(po, '') AS INTEGER) AS current_po,
        LAG(CAST(NULLIF(po, '') AS INTEGER)) OVER machine_timeline AS previous_po
    FROM raw_data
    WINDOW machine_timeline AS (
        -- Compare readings on the same machine in timestamp order.
        -- Use the original row order to break any timestamp ties.
        PARTITION BY equipment_ID
        ORDER BY CAST("start" AS REAL), rowid
    )
)
SELECT
    interval_start,
    equipment_ID,
    alarm,
    type,
    "start",
    "end",
    elapsed,
    pi,
    po,
    speed,
    is_imputed,
    CASE
        -- Initialize each machine's first interval at zero.
        -- A missing counter produces NULL, which exports as a blank CSV field.
        WHEN reading_number = 1 THEN 0
        ELSE current_po - previous_po
    END AS output
FROM machine_readings
ORDER BY source_row;
