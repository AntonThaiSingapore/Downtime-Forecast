-- Stage 02. The Python builder loads the three CSV tables before running this file.
-- Convert the numeric timestamps to integer milliseconds before comparing intervals.
CREATE TABLE validated_intervals AS
WITH typed AS (
    SELECT
        r.csv_line,
        o.csv_line AS original_csv_line,
        r.equipment_ID AS equipment_id,
        r.interval_start AS source_interval_start,
        ROUND(CAST(r."start" AS DECIMAL(24, 7)) * 1000)::BIGINT AS start_ms,
        ROUND(CAST(r."end" AS DECIMAL(24, 7)) * 1000)::BIGINT AS end_ms,
        r.elapsed::BIGINT AS reported_elapsed_ms,
        r.type AS logged_state,
        r.alarm AS logged_alarm,
        r.is_imputed::BOOLEAN AS is_imputed,
        r.pi::BIGINT AS pi,
        r.po::BIGINT AS po,
        r.speed::INTEGER AS reported_speed,
        r.output::BIGINT AS stored_output
    FROM raw_intervals AS r
    LEFT JOIN original_intervals AS o
      ON r.equipment_ID = o.equipment_ID AND r."start" = o."start" AND r.is_imputed = 'false'
)
SELECT *,
       make_timestamp(start_ms * 1000) AS start_utc,
       make_timestamp(end_ms * 1000) AS end_utc,
       end_ms - start_ms AS duration_ms,
       CASE WHEN NOT is_imputed THEN logged_state END AS observed_state,
       CASE WHEN NOT is_imputed THEN NULLIF(logged_alarm, 'A_000') END AS active_alarm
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

-- An imputed source row and a gap between source rows are both unobserved.
CREATE VIEW observation_coverage AS
WITH boundaries AS (
    SELECT equipment_id, start_ms, end_ms, csv_line, is_imputed,
           LEAD(start_ms) OVER (PARTITION BY equipment_id ORDER BY start_ms) AS next_start_ms
    FROM validated_intervals
)
SELECT equipment_id, start_ms, end_ms, end_ms - start_ms AS duration_ms, csv_line,
       CASE WHEN is_imputed THEN 'imputed' ELSE 'observed' END AS coverage
FROM boundaries
UNION ALL
SELECT equipment_id, end_ms, next_start_ms, next_start_ms - end_ms, NULL, 'uncovered'
FROM boundaries
WHERE next_start_ms > end_ms;

CREATE VIEW machine_states AS
SELECT c.equipment_id, c.start_ms, c.end_ms,
       make_timestamp(c.start_ms * 1000) + INTERVAL '8 hours' AS start_sgt,
       make_timestamp(c.end_ms * 1000) + INTERVAL '8 hours' AS end_sgt,
       c.duration_ms, c.coverage, c.csv_line, v.original_csv_line,
       v.logged_state, COALESCE(v.observed_state, 'Unknown') AS state, v.active_alarm
FROM observation_coverage AS c
LEFT JOIN validated_intervals AS v USING (csv_line);

-- Count a state transition only when both records are observed and touch.
CREATE VIEW state_transitions AS
WITH pairs AS (
    SELECT equipment_id, start_ms, csv_line, observed_state, active_alarm,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(csv_line) OVER timeline AS previous_csv_line,
           LAG(observed_state) OVER timeline AS previous_state
    FROM validated_intervals
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
)
SELECT equipment_id, start_ms AS transition_ms,
       make_timestamp(start_ms * 1000) + INTERVAL '8 hours' AS transition_sgt,
       previous_csv_line, csv_line, previous_state, observed_state AS new_state, active_alarm
FROM pairs
WHERE previous_end_ms = start_ms AND previous_state <> observed_state;

-- Join adjacent observed spans carrying the same active alarm into one episode.
-- A gap breaks an episode. The activation and closure flags record observed changes.
CREATE VIEW alarm_events AS
WITH neighbours AS (
    SELECT *,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(coverage) OVER timeline AS previous_coverage,
           LAG(active_alarm) OVER timeline AS previous_alarm,
           LEAD(start_ms) OVER timeline AS next_start_ms,
           LEAD(coverage) OVER timeline AS next_coverage,
           LEAD(active_alarm) OVER timeline AS next_alarm
    FROM machine_states
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
), markers AS (
    SELECT *,
           active_alarm IS NOT NULL AND (
               previous_end_ms IS DISTINCT FROM start_ms OR previous_alarm IS DISTINCT FROM active_alarm
           ) AS begins_episode,
           COALESCE(previous_end_ms = start_ms AND previous_coverage = 'observed'
               AND previous_alarm IS DISTINCT FROM active_alarm, FALSE) AS observed_activation,
           COALESCE(end_ms = next_start_ms AND next_coverage = 'observed'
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
           logged_state, is_imputed, pi, po, reported_speed, stored_output,
           LAG(csv_line) OVER timeline AS previous_csv_line,
           LAG(start_ms) OVER timeline AS previous_start_ms,
           LAG(end_ms) OVER timeline AS previous_end_ms,
           LAG(logged_state) OVER timeline AS previous_logged_state,
           LAG(is_imputed) OVER timeline AS previous_is_imputed,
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
        WHEN is_imputed OR previous_is_imputed THEN 'imputed_boundary'
        WHEN previous_end_ms <> start_ms THEN 'uncovered_boundary'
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

-- Summarize validated state durations. Unknown time contributes to exposure and coverage only.
CREATE VIEW machine_summary AS
SELECT equipment_id,
       MIN(start_ms) AS first_start_ms, MAX(end_ms) AS last_end_ms,
       SUM(duration_ms) AS exposure_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE coverage = 'observed'), 0) AS observed_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE coverage = 'imputed'), 0) AS imputed_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE coverage = 'uncovered'), 0) AS uncovered_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'production'), 0) AS production_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'idle'), 0) AS idle_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'scheduled_downtime'), 0) AS scheduled_downtime_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'downtime'), 0) AS unscheduled_downtime_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state = 'performance_loss'), 0) AS performance_loss_ms,
       COALESCE(SUM(duration_ms) FILTER (WHERE state IN ('downtime', 'performance_loss')), 0)
           AS operational_downtime_ms
FROM machine_states
GROUP BY equipment_id;
