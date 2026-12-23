-- The audit registers the bounds, frozen Parquet tables, and named sample clocks.
-- Build the comparison tables from the authoritative DuckDB timeline.
CREATE TEMP TABLE audit_timeline AS
WITH neighbours AS (
    SELECT *, LAG(end_ms) OVER timeline AS previous_end,
           LAG(state) OVER timeline AS previous_state, LAG(logged_alarm) OVER timeline AS previous_alarm
    FROM machine_states
    WINDOW timeline AS (PARTITION BY equipment_id ORDER BY start_ms)
)
SELECT *, MAX(CASE WHEN previous_end IS DISTINCT FROM start_ms OR previous_state IS DISTINCT FROM state
                   THEN start_ms END) OVER (PARTITION BY equipment_id ORDER BY start_ms) AS state_start_ms
FROM neighbours;

CREATE TEMP TABLE replay_source_intervals AS
SELECT t.equipment_id, t.start_ms, LEAST(t.end_ms, b.replay_end) AS end_ms, t.state_start_ms,
       t.state, t.logged_alarm, t.csv_line,
       CASE WHEN t.end_ms < b.replay_end THEN v.reported_speed END AS reported_speed,
       CASE WHEN t.end_ms < b.replay_end THEN v.pi END AS pi,
       CASE WHEN t.end_ms < b.replay_end THEN v.po END AS po,
       CASE WHEN t.end_ms < b.replay_end THEN c.output_delta END AS output_delta,
       CASE WHEN t.end_ms < b.replay_end AND c.output_delta IS NOT NULL THEN c.previous_start_ms END AS previous_start_ms
FROM audit_timeline t CROSS JOIN audit_bounds b
LEFT JOIN validated_intervals v ON t.csv_line = v.csv_line
LEFT JOIN production_counters c ON t.csv_line = c.csv_line
WHERE t.start_ms < b.replay_end AND t.end_ms > b.replay_start;

CREATE TEMP TABLE near_replay AS
SELECT t.* FROM audit_timeline t CROSS JOIN audit_bounds b
WHERE t.start_ms < b.replay_end + 7200000 AND t.end_ms > b.replay_start - 3600000;

CREATE TEMP TABLE replay_source_origins AS
WITH triggers AS (
    SELECT s.equipment_id, r.tick AS origin_ms, TRUE AS scheduled, FALSE AS event
    FROM audit_bounds b, range(b.replay_start, b.replay_end, 900000) r(tick)
    JOIN near_replay s ON s.start_ms <= r.tick AND s.end_ms > r.tick
    UNION ALL
    SELECT t.equipment_id, t.start_ms, FALSE, TRUE
    FROM near_replay t CROSS JOIN audit_bounds b
    WHERE t.start_ms >= b.replay_start AND t.start_ms < b.replay_end AND t.previous_end = t.start_ms
      AND (t.state <> t.previous_state OR t.logged_alarm <> t.previous_alarm)
)
SELECT equipment_id, origin_ms,
       CASE WHEN BOOL_OR(scheduled) AND BOOL_OR(event) THEN 'both'
            WHEN BOOL_OR(scheduled) THEN 'scheduled' ELSE 'event' END AS trigger_type
FROM triggers GROUP BY equipment_id, origin_ms;

-- Independently intersect each requested future window with the original states.
CREATE TEMP TABLE replay_source_labels AS
WITH windows AS (
    SELECT o.equipment_id, o.origin_ms, h.horizon_minutes, o.origin_ms + h.horizon_minutes * 60000 AS window_end_ms
    FROM replay_source_origins o CROSS JOIN (VALUES (60), (120)) h(horizon_minutes)
), slices AS (
    SELECT w.*, t.state, LEAST(t.end_ms, w.window_end_ms) - GREATEST(t.start_ms, w.origin_ms) AS observed_ms
    FROM windows w JOIN near_replay t ON t.equipment_id = w.equipment_id
      AND t.start_ms < w.window_end_ms AND t.end_ms > w.origin_ms
), totals AS (
    SELECT equipment_id, origin_ms, horizon_minutes, window_end_ms, SUM(observed_ms)::BIGINT AS known_future_ms,
           COALESCE(SUM(observed_ms) FILTER (WHERE state = 'downtime'), 0)::BIGINT AS downtime_ms,
           COALESCE(SUM(observed_ms) FILTER (WHERE state = 'performance_loss'), 0)::BIGINT AS loss_ms
    FROM slices GROUP BY equipment_id, origin_ms, horizon_minutes, window_end_ms
)
SELECT equipment_id, origin_ms, horizon_minutes, window_end_ms, known_future_ms,
       CASE WHEN known_future_ms = horizon_minutes * 60000 THEN downtime_ms END AS unscheduled_downtime_ms,
       CASE WHEN known_future_ms = horizon_minutes * 60000 THEN loss_ms END AS performance_loss_ms,
       CASE WHEN known_future_ms = horizon_minutes * 60000 THEN downtime_ms + loss_ms END AS operational_downtime_ms,
       CASE WHEN known_future_ms = horizon_minutes * 60000 THEN (downtime_ms + loss_ms >= 600000)::INTEGER END AS target,
       CASE WHEN known_future_ms = horizon_minutes * 60000 THEN 'labeled' ELSE 'incomplete_future' END AS outcome_status
FROM totals;

-- Read historical features from intervals entirely at or before the prediction origin.
CREATE TEMP TABLE replay_source_features AS
WITH history AS (
    SELECT o.equipment_id, o.origin_ms, t.state, t.logged_alarm,
           LEAST(t.end_ms, o.origin_ms) - GREATEST(t.start_ms, o.origin_ms - 900000) AS overlap_15,
           LEAST(t.end_ms, o.origin_ms) - GREATEST(t.start_ms, o.origin_ms - 3600000) AS overlap_60
    FROM replay_source_origins o JOIN near_replay t ON t.equipment_id = o.equipment_id
      AND t.end_ms > o.origin_ms - 3600000 AND t.start_ms < o.origin_ms
), durations AS (
    SELECT equipment_id, origin_ms,
           SUM(GREATEST(0, overlap_15)) AS observed_15, SUM(overlap_60) AS observed_60,
           SUM(overlap_60) FILTER (WHERE logged_alarm IS NOT NULL) AS observed_alarm,
           COALESCE(SUM(GREATEST(0, overlap_15)) FILTER (WHERE state = 'downtime'), 0) AS downtime_15,
           COALESCE(SUM(GREATEST(0, overlap_15)) FILTER (WHERE state = 'performance_loss'), 0) AS loss_15,
           COALESCE(SUM(overlap_60) FILTER (WHERE state = 'downtime'), 0) AS downtime_60,
           COALESCE(SUM(overlap_60) FILTER (WHERE state = 'performance_loss'), 0) AS loss_60
    FROM history GROUP BY equipment_id, origin_ms
), counts AS (
    SELECT o.equipment_id, o.origin_ms,
           COUNT(*) FILTER (WHERE t.state = 'downtime' AND t.previous_state <> t.state) AS downtime_starts,
           COUNT(*) FILTER (WHERE t.logged_alarm <> 'A_000' AND t.previous_alarm <> t.logged_alarm) AS activations
    FROM replay_source_origins o LEFT JOIN near_replay t ON t.equipment_id = o.equipment_id
      AND t.previous_end = t.start_ms AND t.start_ms > o.origin_ms - 3600000 AND t.start_ms <= o.origin_ms
    GROUP BY o.equipment_id, o.origin_ms
), counters AS (
    SELECT o.equipment_id, o.origin_ms, SUM(c.start_ms - c.previous_start_ms) AS exposure, SUM(c.output_delta) AS cartons
    FROM replay_source_origins o LEFT JOIN production_counters c ON c.equipment_id = o.equipment_id
      AND c.counter_quality = 'valid' AND c.previous_start_ms >= o.origin_ms - 3600000 AND c.available_at_ms <= o.origin_ms
    GROUP BY o.equipment_id, o.origin_ms
), speeds AS (SELECT equipment_id, end_ms, reported_speed FROM validated_intervals WHERE reported_speed >= 0)
SELECT o.equipment_id, o.origin_ms, t.state AS current_state, (o.origin_ms - t.state_start_ms) / 1000 AS state_elapsed_seconds,
       CASE WHEN d.observed_15 = 900000 THEN d.downtime_15 / 1000 END AS unscheduled_downtime_seconds_15m,
       CASE WHEN d.observed_15 = 900000 THEN d.loss_15 / 1000 END AS performance_loss_seconds_15m,
       CASE WHEN d.observed_60 = 3600000 THEN d.downtime_60 / 1000 END AS unscheduled_downtime_seconds_60m,
       CASE WHEN d.observed_60 = 3600000 THEN d.loss_60 / 1000 END AS performance_loss_seconds_60m,
       CASE WHEN d.observed_60 = 3600000 THEN q.downtime_starts END AS downtime_start_count_60m,
       CASE WHEN d.observed_60 = 3600000 AND d.observed_alarm > 0 THEN q.activations END AS alarm_activation_count_60m,
       c.cartons * 3600000 / c.exposure AS output_cartons_per_hour_60m,
       COALESCE(c.exposure, 0) / 1000 AS counter_measured_seconds_60m,
       s.reported_speed AS latest_reported_speed, (o.origin_ms - s.end_ms) / 1000 AS latest_speed_age_seconds
FROM replay_source_origins o JOIN near_replay t ON t.equipment_id = o.equipment_id
  AND t.start_ms <= o.origin_ms AND t.end_ms > o.origin_ms
JOIN durations d ON d.equipment_id = o.equipment_id AND d.origin_ms = o.origin_ms
JOIN counts q ON q.equipment_id = o.equipment_id AND q.origin_ms = o.origin_ms
JOIN counters c ON c.equipment_id = o.equipment_id AND c.origin_ms = o.origin_ms
ASOF LEFT JOIN speeds s ON s.equipment_id = o.equipment_id AND o.origin_ms >= s.end_ms;
