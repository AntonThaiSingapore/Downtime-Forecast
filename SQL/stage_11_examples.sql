-- Run from the project root with the read-only DuckDB connection.

-- 1. Reconcile the Copilot's two saved forecast origins and time-in-state contributions.
WITH latest AS (
    SELECT origin_sgt, origin_ms, probability, threshold, reference_probability,
           shap_state_elapsed_seconds
    FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
    WHERE equipment_id = 's_1' AND horizon_minutes = 120
      AND origin_ms <= epoch_ms(TIMESTAMPTZ '2021-12-01 10:16:01+08')
    ORDER BY origin_ms DESC LIMIT 2
)
SELECT origin_sgt, ROUND(100 * probability, 4) AS risk_percent,
       ROUND(100 * threshold, 4) AS cutoff_percent,
       ROUND(100 * reference_probability, 4) AS reference_percent,
       ROUND(100 * (probability - LAG(probability) OVER chron), 4) AS risk_change_pp,
       ROUND(100 * (shap_state_elapsed_seconds - LAG(shap_state_elapsed_seconds) OVER chron), 4) AS elapsed_change_pp
FROM latest WINDOW chron AS (ORDER BY origin_ms) ORDER BY origin_ms;

-- 2. Recalculate the historical state durations directly from authoritative machine intervals.
WITH clock AS (SELECT epoch_ms(TIMESTAMPTZ '2021-12-01 10:16:01+08') AS at_ms),
     windows(minutes) AS (VALUES (60), (360)),
     duration AS (
        SELECT minutes, state, overlap_ms(start_ms, end_ms, at_ms - minutes * 60000, at_ms) AS ms
        FROM clock CROSS JOIN windows
        JOIN machine_states ON equipment_id = 's_1' AND start_ms < at_ms AND end_ms > at_ms - minutes * 60000
     )
SELECT minutes, SUM(ms) FILTER (WHERE state = 'downtime') / 1000 AS downtime_seconds,
       COALESCE(SUM(ms) FILTER (WHERE state = 'performance_loss'), 0) / 1000 AS performance_loss_seconds,
       SUM(ms) FILTER (WHERE state IN ('downtime', 'performance_loss')) / 1000 AS disruption_seconds,
       SUM(ms) / 1000 AS observed_seconds
FROM duration GROUP BY minutes ORDER BY minutes;

-- 3. Count confirmed activations over (lookback start, answer time].
WITH clock AS (SELECT epoch_ms(TIMESTAMPTZ '2021-12-01 10:16:01+08') AS at_ms)
SELECT alarm_code, COUNT(*) AS activations, MAX(start_ms) AS latest_activation_ms
FROM clock JOIN alarm_events ON equipment_id = 's_1' AND activation_observed
 WHERE start_ms > at_ms - 180 * 60000 AND start_ms <= at_ms
GROUP BY alarm_code ORDER BY activations DESC, alarm_code;

-- 4. Check the source line before the event, during the open interval, and at closure.
WITH clocks(sgt) AS (
    VALUES (TIMESTAMP '2021-12-01 10:15:58.417'), (TIMESTAMP '2021-12-01 10:16:01.000'),
           (TIMESTAMP '2021-12-01 10:16:02.318')
), origins AS (SELECT sgt, epoch_ms(sgt - INTERVAL '8 hours') AS at_ms FROM clocks)
SELECT sgt, m.csv_line, m.state, m.logged_alarm,
       CASE WHEN m.csv_line IS NULL THEN 'Unavailable' WHEN m.end_ms > at_ms THEN 'Open' ELSE 'Closed' END AS reading_status,
       overlap_ms(m.start_ms, m.end_ms, m.start_ms, at_ms) / 1000 AS observed_duration_seconds,
       v.pi, v.po, v.reported_speed
FROM origins
LEFT JOIN machine_states m ON m.csv_line = 122415 AND m.equipment_id = 's_1' AND m.start_ms <= at_ms
LEFT JOIN validated_intervals v ON v.csv_line = m.csv_line AND m.end_ms <= at_ms
ORDER BY sgt;
