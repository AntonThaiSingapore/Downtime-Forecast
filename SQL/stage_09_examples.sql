-- Run from the project folder after exporting the Stage 09 snapshot.

-- 1. Reproduce the default fleet snapshot from the frozen model evidence.
SELECT equipment_id, origin_sgt, horizon_minutes,
       ROUND(100 * probability, 2) AS risk_percent,
       ROUND(100 * threshold, 2) AS cutoff_percent, alert, current_state, trigger_type
FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
WHERE origin_sgt = TIMESTAMP '2021-12-01 10:15:00'
ORDER BY horizon_minutes, probability DESC;

-- 2. Verify the risk, cutoff, and anomaly score used for s_1 on the dashboard.
SELECT p.horizon_minutes, p.probability, p.threshold, p.alert, a.anomaly_score, a.anomaly_cutoff, a.is_anomaly
FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet') p
JOIN read_parquet('outputs/anomaly/stage_08_anomaly_scores.parquet') a USING (equipment_id, origin_ms)
WHERE p.equipment_id = 's_1' AND p.origin_sgt = TIMESTAMP '2021-12-01 10:15:00'
ORDER BY p.horizon_minutes;

-- 3. Recount eligible retrospective outcomes from the independent test.
SELECT equipment_id, horizon_minutes, COUNT(*) AS completed_windows
FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
WHERE origin_sgt >= TIMESTAMP '2021-12-01 07:15:00'
  AND origin_sgt + horizon_minutes * INTERVAL '1 minute' <= TIMESTAMP '2021-12-01 10:15:00'
GROUP BY equipment_id, horizon_minutes ORDER BY equipment_id, horizon_minutes;
