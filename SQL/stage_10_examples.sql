-- Run from the project folder using the local read-only DuckDB connection.

-- 1. Count both saved forecast horizons across the ten Singapore-time replay days.
SELECT date_diff('day', DATE '2021-12-01', CAST(origin_sgt AS DATE)) + 1 AS replay_day,
       COUNT(DISTINCT (equipment_id, origin_ms)) AS forecast_origins,
       COUNT(*) AS forecasts
FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
GROUP BY replay_day
ORDER BY replay_day;

-- 2. Verify the state and both most recent forecasts across the s_1 event boundary.
WITH times(at_sgt) AS (
    VALUES (TIMESTAMP '2021-12-01 10:15:58.417'), (TIMESTAMP '2021-12-01 10:15:58.418')
), horizons(minutes) AS (
    VALUES (60), (120)
)
SELECT t.at_sgt, s.state, h.minutes, f.origin_sgt, f.trigger_type, ROUND(100 * f.probability, 2) AS risk_percent
FROM times t CROSS JOIN horizons h
JOIN machine_states s ON s.equipment_id = 's_1' AND s.start_sgt <= t.at_sgt AND s.end_sgt > t.at_sgt
JOIN LATERAL (
    SELECT origin_sgt, trigger_type, probability
    FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
    WHERE equipment_id = 's_1' AND origin_sgt <= t.at_sgt AND horizon_minutes = h.minutes
    ORDER BY origin_ms DESC LIMIT 1
) f ON TRUE
ORDER BY t.at_sgt, h.minutes;

-- 3. Count targets whose windows can end during the ten displayed days.
SELECT horizon_minutes, COUNT(*) AS issued,
       COUNT(*) FILTER (WHERE window_end_ms < epoch_ms(TIMESTAMPTZ '2021-12-11 00:00:00+08')) AS matured,
       COUNT(*) FILTER (WHERE window_end_ms >= epoch_ms(TIMESTAMPTZ '2021-12-11 00:00:00+08')) AS after_replay
FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
WHERE is_replay
GROUP BY horizon_minutes
ORDER BY horizon_minutes;

-- 4. Sum actually observed disruption over the last hour at two replay times.
-- The model's historical inputs stay fixed at issue while the observed total advances.
WITH times(at_sgt) AS (
    VALUES (TIMESTAMP '2021-12-01 10:15:58.418'), (TIMESTAMP '2021-12-01 10:16:01')
), clocks AS (
    SELECT at_sgt, epoch_ms(at_sgt - INTERVAL '8 hours') AS at_ms FROM times
)
SELECT c.at_sgt, SUM(overlap_ms(s.start_ms, s.end_ms, c.at_ms - 3600000, c.at_ms)) / 1000
                   AS observed_disruption_seconds
FROM clocks c JOIN machine_states s ON s.equipment_id = 's_1'
  AND s.end_ms > c.at_ms - 3600000 AND s.start_ms < c.at_ms
WHERE s.state IN ('downtime', 'performance_loss')
GROUP BY c.at_sgt ORDER BY c.at_sgt;
