-- Run after the Stage 08 build in the project directory.

-- 1. Reconstruct the calibrated forecast from the reference and grouped SHAP values.
-- Machine identity has an attribution for the pooled model and is NULL for separate models.
WITH replay_example AS (
    SELECT equipment_id, origin_ms, origin_sgt, horizon_minutes, reference_probability, probability,
           COLUMNS('^shap_')
    FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
    WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-12-01 10:15:00'
), long_contributions AS (
    UNPIVOT replay_example ON COLUMNS('^shap_') INTO NAME feature VALUE contribution
)
SELECT equipment_id, origin_sgt, horizon_minutes, reference_probability, SUM(contribution) AS change,
       reference_probability + SUM(contribution) AS reconstructed_risk, probability
FROM long_contributions
GROUP BY equipment_id, origin_sgt, horizon_minutes, reference_probability, probability
ORDER BY horizon_minutes;

-- 2. Find the signed contributions and the matching raw inputs for one forecast.
-- The source inputs are still in seconds, counts, and recorded engineering units.
WITH picked AS (
    SELECT *
    FROM read_parquet('outputs/shap/stage_08_replay_shap.parquet')
    WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-12-01 10:15:00'
), inputs AS (
    SELECT horizon_minutes, JSON_OBJECT(
        'current_state', current_state, 'equipment_id', equipment_id,
        'state_elapsed_seconds', state_elapsed_seconds,
        'unscheduled_downtime_seconds_15m', unscheduled_downtime_seconds_15m,
        'performance_loss_seconds_15m', performance_loss_seconds_15m,
        'unscheduled_downtime_seconds_60m', unscheduled_downtime_seconds_60m,
        'performance_loss_seconds_60m', performance_loss_seconds_60m,
        'downtime_start_count_60m', downtime_start_count_60m,
        'alarm_activation_count_60m', alarm_activation_count_60m,
        'output_cartons_per_hour_60m', output_cartons_per_hour_60m,
        'counter_measured_seconds_60m', counter_measured_seconds_60m,
        'latest_reported_speed', latest_reported_speed, 'latest_speed_age_seconds', latest_speed_age_seconds
    ) AS recorded
    FROM picked
), replay_example AS (
    SELECT horizon_minutes, COLUMNS('^shap_') FROM picked
), long_contributions AS (
    UNPIVOT replay_example ON COLUMNS('^shap_') INTO NAME feature VALUE contribution
)
SELECT horizon_minutes, SUBSTR(feature, 6) AS feature,
       JSON_EXTRACT_STRING(recorded, SUBSTR(feature, 6)) AS observed_value,
       ROUND(100 * contribution, 3) AS contribution_percentage_points
FROM long_contributions JOIN inputs USING (horizon_minutes)
ORDER BY horizon_minutes, ABS(contribution) DESC;

-- 3. Compare average SHAP magnitude on replay to the AP drop from a late-October shuffle.
SELECT g.horizon_minutes, g.feature, g.rank, ROUND(100 * g.mean_abs_shap, 3) AS mean_absolute_pp,
       ROUND(p.mean_ap_drop, 5) AS mean_ap_drop, ROUND(p.sd_ap_drop, 5) AS sd_ap_drop,
       p.shuffle_scope
FROM read_csv_auto('outputs/shap/stage_08_global_shap.csv') g
JOIN read_csv_auto('outputs/evaluation/stage_08_permutation_importance.csv') p USING (horizon_minutes, feature)
WHERE g.equipment_id = 'fleet' AND g.rank <= 5
ORDER BY g.horizon_minutes, g.rank;

-- 4. Find replay origins with an unusual pattern and a clear one-hour forecast.
SELECT a.equipment_id, a.origin_sgt, a.current_state, a.anomaly_score, a.anomaly_cutoff,
       p.probability AS one_hour_risk, p.threshold AS one_hour_cutoff
FROM read_parquet('outputs/anomaly/stage_08_anomaly_scores.parquet') a
JOIN read_parquet('outputs/predictions/stage_07_test_predictions.parquet') p USING (equipment_id, origin_ms)
WHERE a.is_replay AND a.is_anomaly AND p.horizon_minutes = 60 AND NOT p.alert
ORDER BY a.anomaly_score - a.anomaly_cutoff DESC, a.equipment_id, a.origin_ms LIMIT 5;

-- 5. Recount anomaly flags from the saved machine-specific cutoffs.
SELECT equipment_id, COUNT(*) AS replay_origins, COUNT(*) FILTER (WHERE is_anomaly) AS flagged,
       AVG(is_anomaly::INT) AS flag_rate,
       COUNT(*) FILTER (WHERE is_anomaly IS DISTINCT FROM (anomaly_score > anomaly_cutoff)) AS mismatches
FROM read_parquet('outputs/anomaly/stage_08_anomaly_scores.parquet')
WHERE is_replay GROUP BY equipment_id ORDER BY equipment_id;
