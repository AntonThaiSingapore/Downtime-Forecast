-- Stage 02. The Python builder loads the interval CSV and the hourly reference first.
-- Convert the numeric timestamps to integer milliseconds before comparing intervals.
CREATE TABLE validated_intervals AS
WITH typed AS (
    SELECT
        r.csv_line,
        r.equipment_ID AS equipment_id,
        r.interval_start AS source_interval_start,
        ROUND(CAST(r."start" AS DECIMAL(24, 7)) * 1000)::BIGINT AS start_ms,
        ROUND(CAST(r."end" AS DECIMAL(24, 7)) * 1000)::BIGINT AS end_ms,
        r.elapsed::BIGINT AS reported_elapsed_ms,
        r.type AS logged_state,
        r.alarm AS logged_alarm,
        r.pi::BIGINT AS pi,
        r.po::BIGINT AS po,
        r.speed::INTEGER AS reported_speed,
        r.output::BIGINT AS stored_output
    FROM raw_intervals AS r
)
SELECT *,
       make_timestamp(start_ms * 1000) AS start_utc,
       make_timestamp(end_ms * 1000) AS end_utc,
       end_ms - start_ms AS duration_ms,
       NULLIF(logged_alarm, 'A_000') AS active_alarm
FROM typed;

ALTER TABLE validated_intervals ADD PRIMARY KEY (csv_line);
CREATE UNIQUE INDEX machine_interval_start ON validated_intervals (equipment_id, start_ms);

-- Intersect [interval_start, interval_end) with [window_start, window_end).
CREATE MACRO overlap_ms(interval_start, interval_end, window_start, window_end) AS (
    CASE
        WHEN interval_start IS NULL OR interval_end IS NULL
          OR window_start IS NULL OR window_end IS NULL THEN NULL
        ELSE GREATEST(0, LEAST(interval_end, window_end) - GREATEST(interval_start, window_start))
    END
);

-- Use the state on each CSV row. The remaining internal gaps were confirmed as idle.
CREATE VIEW machine_states AS
WITH boundaries AS (
    SELECT equipment_id, start_ms, end_ms, csv_line, logged_state, logged_alarm, active_alarm,
           LEAD(start_ms) OVER (PARTITION BY equipment_id ORDER BY start_ms) AS next_start_ms
    FROM validated_intervals
), timeline AS (
    SELECT equipment_id, start_ms, end_ms, csv_line, logged_state AS state, logged_alarm, active_alarm
    FROM boundaries
    UNION ALL
    SELECT equipment_id, end_ms, next_start_ms, NULL, 'idle', NULL, NULL
    FROM boundaries
    WHERE next_start_ms > end_ms
)
SELECT equipment_id, start_ms, end_ms,
       make_timestamp(start_ms * 1000) + INTERVAL '8 hours' AS start_sgt,
       make_timestamp(end_ms * 1000) + INTERVAL '8 hours' AS end_sgt,
       end_ms - start_ms AS duration_ms, csv_line, state, logged_alarm, active_alarm
FROM timeline;

-- A new state starts where two adjacent timeline intervals touch.
CREATE VIEW state_transitions AS
WITH pairs AS (
    SELECT equipment_id, start_ms, csv_line, state, active_alarm,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(csv_line) OVER timeline AS previous_csv_line,
           LAG(state) OVER timeline AS previous_state
    FROM machine_states
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
)
SELECT equipment_id, start_ms AS transition_ms,
       make_timestamp(start_ms * 1000) + INTERVAL '8 hours' AS transition_sgt,
       previous_csv_line, csv_line, previous_state, state AS new_state, active_alarm
FROM pairs
WHERE previous_end_ms = start_ms AND previous_state <> state;

-- Join adjacent spans with the same recorded active alarm into one episode.
-- Activation and closure require a recorded alarm value on each side of the boundary.
CREATE VIEW alarm_events AS
WITH neighbours AS (
    SELECT *,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(logged_alarm) OVER timeline AS previous_logged_alarm,
           LAG(active_alarm) OVER timeline AS previous_alarm,
           LEAD(start_ms) OVER timeline AS next_start_ms,
           LEAD(logged_alarm) OVER timeline AS next_logged_alarm,
           LEAD(active_alarm) OVER timeline AS next_alarm
    FROM machine_states
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
), markers AS (
    SELECT *,
           active_alarm IS NOT NULL AND (
               previous_end_ms IS DISTINCT FROM start_ms OR previous_alarm IS DISTINCT FROM active_alarm
           ) AS begins_episode,
           COALESCE(previous_end_ms = start_ms AND previous_logged_alarm IS NOT NULL
               AND previous_alarm IS DISTINCT FROM active_alarm, FALSE) AS observed_activation,
           COALESCE(end_ms = next_start_ms AND next_logged_alarm IS NOT NULL
               AND next_alarm IS DISTINCT FROM active_alarm, FALSE) AS observed_closure
    FROM neighbours
), numbered AS (
    SELECT *,
           SUM(begins_episode::INTEGER) OVER (
               PARTITION BY equipment_id ORDER BY start_ms ROWS UNBOUNDED PRECEDING
           ) AS episode_number
    FROM markers
)
SELECT equipment_id, active_alarm AS alarm_code,
       MIN(start_ms) AS start_ms, MAX(end_ms) AS end_ms, SUM(duration_ms) AS duration_ms,
       FIRST(csv_line ORDER BY start_ms) AS first_csv_line,
       LAST(csv_line ORDER BY start_ms) AS last_csv_line,
       COUNT(*) AS intervals,
       FIRST(observed_activation ORDER BY start_ms) AS activation_observed,
       LAST(observed_closure ORDER BY start_ms) AS closure_observed
FROM numbered
WHERE active_alarm IS NOT NULL
GROUP BY equipment_id, episode_number, active_alarm;

-- Compare snapshots within a machine. Keep the raw changes for reconciliation.
CREATE VIEW production_counters AS
WITH pairs AS (
    SELECT equipment_id, csv_line, source_interval_start, start_ms, end_ms,
           logged_state, pi, po, reported_speed, stored_output,
           LAG(csv_line) OVER timeline AS previous_csv_line,
           LAG(start_ms) OVER timeline AS previous_start_ms,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(logged_state) OVER timeline AS previous_logged_state,
           LAG(pi) OVER timeline AS previous_pi,
           LAG(po) OVER timeline AS previous_po
    FROM validated_intervals
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
), changes AS (
    SELECT *, pi - previous_pi AS raw_input_delta, po - previous_po AS raw_output_delta
    FROM pairs
), reviewed AS (
    SELECT *, COALESCE(
        -- Port the two reviewed s_2 jumps and the s_4 rule from clean_output_outliers.sql.
        (equipment_id = 's_2' AND logged_state = 'scheduled_downtime' AND (
            (source_interval_start = '2020-08-05 09:07:40.552000+00:00' AND raw_output_delta = 338175389)
            OR (source_interval_start = '2020-08-14 13:08:26.825000+00:00' AND raw_output_delta = -10747904)
        )) OR (equipment_id = 's_4' AND raw_output_delta < 0), FALSE
    ) AS reviewed_output_exclusion
    FROM changes
), classified AS (
    SELECT *, CASE
        WHEN previous_csv_line IS NULL THEN 'first_reading'
        WHEN previous_end_ms <> start_ms THEN 'gap_between_readings'
        WHEN reviewed_output_exclusion THEN 'reviewed_discontinuity'
        WHEN raw_input_delta IS NULL OR raw_output_delta IS NULL THEN 'missing_counter'
        WHEN raw_input_delta < 0 OR raw_output_delta < 0 THEN 'counter_decrease'
        ELSE 'valid'
    END AS counter_quality
    FROM reviewed
)
SELECT *,
       CASE WHEN counter_quality = 'valid' THEN raw_input_delta END AS input_delta,
       CASE WHEN counter_quality = 'valid' THEN raw_output_delta END AS output_delta,
       -- The export gives interval times. Use the current row's closure as a conservative availability time.
       CASE WHEN counter_quality = 'valid' THEN end_ms END AS available_at_ms
FROM classified;

-- Sum all state intervals, including the idle intervals confirmed during cleanup.
CREATE VIEW machine_summary AS
SELECT equipment_id,
       MIN(start_ms) AS first_start_ms, MAX(end_ms) AS last_end_ms,
       SUM(duration_ms) AS exposure_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'production'), 0) AS production_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'idle'), 0) AS idle_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'scheduled_downtime'), 0) AS scheduled_downtime_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'downtime'), 0) AS unscheduled_downtime_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'performance_loss'), 0) AS performance_loss_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state IN ('downtime', 'performance_loss')), 0)
           AS operational_downtime_ms
FROM machine_states
GROUP BY equipment_id;
