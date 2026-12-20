-- Run these queries from the project folder after training Stage 06.

-- 1. Derive the two prevalence probabilities from training labels.
SELECT horizon_minutes, COUNT(*) AS training_origins, SUM(target) AS positive,
       AVG(target) AS prevalence_probability
FROM read_parquet('data/features/stage_05_targets.parquet')
WHERE split = 'train' AND outcome_status = 'labeled'
GROUP BY horizon_minutes ORDER BY horizon_minutes;

-- 2. Reproduce the persistence groups using the matching historical window.
WITH previous_windows AS (
    SELECT t.horizon_minutes, t.target,
           CASE WHEN t.horizon_minutes = 60 THEN f.operational_seconds_60m
                ELSE f.operational_seconds_120m END AS past_seconds
    FROM read_parquet('data/features/stage_04_features.parquet') AS f
    JOIN read_parquet('data/features/stage_05_targets.parquet') AS t USING (equipment_id, origin_ms)
    WHERE t.split = 'train' AND t.outcome_status = 'labeled'
), groups AS (
    SELECT *,
           CASE WHEN past_seconds IS NULL THEN 'unavailable'
                WHEN past_seconds >= 600 THEN 'at_least_10_minutes'
                ELSE 'below_10_minutes' END AS recent_disruption
    FROM previous_windows
)
SELECT horizon_minutes, recent_disruption, COUNT(*) AS training_origins,
       SUM(target) AS positive, AVG(target) AS persistence_probability
FROM groups GROUP BY ALL ORDER BY horizon_minutes, recent_disruption;

-- 3. Inspect one labeled September forecast across the pooled candidates.
SELECT equipment_id, origin_sgt, current_state, horizon_minutes, algorithm, probability, target
FROM read_parquet('outputs/predictions/stage_06_validation_predictions.parquet')
WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-09-01 00:45:00' AND scope = 'pooled'
ORDER BY horizon_minutes, algorithm;

-- 4. Recalculate the Brier score as the mean squared probability error.
SELECT horizon_minutes, algorithm, scope, COUNT(*) AS origins,
       AVG(POWER(probability - target, 2)) AS brier_score
FROM read_parquet('outputs/predictions/stage_06_validation_predictions.parquet')
GROUP BY ALL ORDER BY horizon_minutes, brier_score;
