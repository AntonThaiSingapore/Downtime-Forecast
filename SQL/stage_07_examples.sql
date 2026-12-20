-- Run from the project folder after both Stage 07 commands finish.

-- 1. Compare the October policies. Only the rows marked selected go to independent testing.
SELECT horizon_minutes, algorithm, scope, policy, selected,
       ROUND(f1, 4) AS f1, ROUND(precision, 4) AS alert_precision,
       ROUND(recall, 4) AS recall, alert_rows, alert_runs, false_alert_runs
FROM read_csv_auto('outputs/evaluation/stage_07_policy_comparison.csv')
WHERE equipment_id = 'fleet'
ORDER BY horizon_minutes, selected DESC, algorithm, scope, policy;

-- 2. Rebuild the test confusion matrix, score availability and Brier error.
-- Unknown outcomes still have forecasts. NULL comparisons omit them from accuracy.
SELECT horizon_minutes,
       COUNT(*) AS eligible_origins, COUNT(probability) AS scored_origins,
       COUNT(target) AS labeled_origins,
       COUNT(*) FILTER (WHERE alert AND target = 1) AS true_positive,
       COUNT(*) FILTER (WHERE alert AND target = 0) AS false_positive,
       COUNT(*) FILTER (WHERE NOT alert AND target = 1) AS false_negative,
       COUNT(*) FILTER (WHERE NOT alert AND target = 0) AS true_negative,
       AVG(POWER(raw_probability - target, 2)) AS raw_brier_score,
       AVG(POWER(probability - target, 2)) AS brier_score
FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
GROUP BY horizon_minutes ORDER BY horizon_minutes;

-- 3. Recompute average precision at every distinct test score.
-- Each score contributes the precision after the tied rows enter, weighted by their positives.
WITH score_groups AS (
    SELECT horizon_minutes, probability, COUNT(*) AS origins, SUM(target) AS positives
    FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
    WHERE target IS NOT NULL
    GROUP BY horizon_minutes, probability
), ranked AS (
    SELECT *,
           SUM(positives) OVER descending_score AS positives_so_far,
           SUM(origins) OVER descending_score AS origins_so_far
    FROM score_groups
    WINDOW descending_score AS (PARTITION BY horizon_minutes ORDER BY probability DESC)
)
SELECT horizon_minutes,
       SUM(positives * (positives_so_far::DOUBLE / origins_so_far)) / SUM(positives) AS average_precision
FROM ranked GROUP BY horizon_minutes ORDER BY horizon_minutes;

-- 4. Read one paired forecast at a regular replay origin. The timestamp is Singapore time.
SELECT equipment_id, origin_sgt, current_state, trigger_type, horizon_minutes,
       raw_probability, probability, threshold, alert, target, outcome_status
FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
WHERE is_replay AND equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-12-01 10:15:00'
ORDER BY horizon_minutes;

-- 5. Group test alert rows by machine and horizon to estimate repeat workload.
WITH neighbours AS (
    SELECT *,
           LAG(alert, 1, FALSE) OVER machine_time AS previous_alert,
           origin_ms - LAG(origin_ms) OVER machine_time AS gap_ms
    FROM read_parquet('outputs/predictions/stage_07_test_predictions.parquet')
    WINDOW machine_time AS (PARTITION BY equipment_id, horizon_minutes ORDER BY origin_ms)
), with_runs AS (
    SELECT *, SUM(CASE WHEN alert AND (NOT previous_alert OR gap_ms > 900000)
                       THEN 1 ELSE 0 END) OVER (
        PARTITION BY equipment_id, horizon_minutes ORDER BY origin_ms
    ) AS run_id
    FROM neighbours
), runs AS (
    SELECT horizon_minutes, equipment_id, run_id, COUNT(*) AS alert_rows,
           MAX(target) AS max_target, COUNT(target) AS labeled
    FROM with_runs WHERE alert
    GROUP BY horizon_minutes, equipment_id, run_id
)
SELECT horizon_minutes, SUM(alert_rows) AS alert_rows, COUNT(*) AS alert_runs,
       SUM(alert_rows) - COUNT(*) AS repeat_alert_rows,
       COUNT(*) FILTER (WHERE max_target = 1) AS positive_runs,
       COUNT(*) FILTER (WHERE max_target = 0 AND labeled = alert_rows) AS false_alert_runs,
       COUNT(*) FILTER (WHERE COALESCE(max_target, 0) = 0 AND labeled < alert_rows) AS unknown_runs
FROM runs GROUP BY horizon_minutes ORDER BY horizon_minutes;
