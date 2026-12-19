-- SQLite. Load data/raw/raw_data.csv into the raw_data table in CSV row order.
-- Audit the reviewed s_2 counter jumps and the s_4 counter decreases.
DROP VIEW IF EXISTS temp.raw_data_clean_output;
DROP VIEW IF EXISTS temp.s2_scheduled_output_outliers;
DROP VIEW IF EXISTS temp.carton_output_outliers;

CREATE TEMP VIEW carton_output_outliers AS
WITH counter_history AS (
    SELECT
        rowid AS source_row,
        interval_start,
        equipment_ID,
        type,
        CAST(NULLIF(pi, '') AS INTEGER) AS pi,
        CAST(NULLIF(po, '') AS INTEGER) AS po,
        LAG(rowid) OVER timeline AS previous_source_row,
        LAG(interval_start) OVER timeline AS previous_interval_start,
        LAG(CAST(NULLIF(pi, '') AS INTEGER)) OVER timeline AS previous_pi,
        LAG(CAST(NULLIF(po, '') AS INTEGER)) OVER timeline AS previous_po
    FROM raw_data
    WHERE equipment_ID IN ('s_2', 's_4')
    -- Include every state so LAG sees the actual preceding reading for each machine.
    WINDOW timeline AS (PARTITION BY equipment_ID ORDER BY CAST("start" AS REAL), rowid)
)
SELECT *, po - previous_po AS output
FROM counter_history
WHERE (
    equipment_ID = 's_2'
    AND type = 'scheduled_downtime'
    -- Match the reviewed timestamps and changes so other readings remain eligible.
    AND (
        (interval_start = '2020-08-05 09:07:40.552000+00:00' AND po - previous_po = 338175389)
        OR (interval_start = '2020-08-14 13:08:26.825000+00:00' AND po - previous_po = -10747904)
    )
)
-- A falling s_4 counter leaves the carton count between the readings unknown.
OR (equipment_ID = 's_4' AND po < previous_po);

CREATE TEMP VIEW s2_scheduled_output_outliers AS
SELECT source_row, interval_start, type, pi, po, previous_source_row,
       previous_interval_start, previous_pi, previous_po, output
FROM carton_output_outliers
WHERE equipment_ID = 's_2';

CREATE TEMP VIEW raw_data_clean_output AS
SELECT
    r.interval_start,
    r.equipment_ID,
    r.alarm,
    r.type,
    r."start",
    r."end",
    r.elapsed,
    r.pi,
    r.po,
    r.speed,
    r.is_imputed,
    -- SUM skips NULL outputs. The interval still contributes its duration.
    CASE WHEN o.source_row IS NULL THEN CAST(NULLIF(r.output, '') AS INTEGER) END AS output
FROM raw_data AS r
LEFT JOIN carton_output_outliers AS o ON o.source_row = r.rowid
ORDER BY r.rowid;

-- Display the counter readings used to verify each excluded output.
SELECT
    equipment_ID,
    type,
    source_row + 1 AS csv_line,
    previous_source_row + 1 AS previous_csv_line,
    previous_interval_start,
    previous_pi,
    previous_po,
    interval_start,
    pi,
    po,
    output AS excluded_output
FROM carton_output_outliers
ORDER BY source_row;
