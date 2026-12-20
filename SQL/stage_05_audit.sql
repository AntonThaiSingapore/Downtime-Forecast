-- The runner supplies the checked outcome table and the duration thresholds.
CREATE TEMP VIEW stage_05_label_counts AS
WITH cohorts AS (
    SELECT *,
           CASE WHEN issue_state IN ('downtime', 'performance_loss') THEN 'already_disrupted'
                ELSE 'other_state' END AS issue_group
    FROM stage_05_output
), counts AS (
    SELECT horizon_minutes, split, equipment_id, issue_state, issue_group, trigger_type,
           COUNT(*) AS origins, COUNT(target) AS labeled,
           COUNT(*) FILTER (WHERE outcome_status = 'crosses_partition') AS crosses_partition,
           COUNT(*) FILTER (WHERE outcome_status = 'incomplete_future') AS incomplete_future,
           COUNT(*) FILTER (WHERE outcome_status = 'outside_study') AS outside_study,
           COUNT(*) FILTER (WHERE target = 1) AS positive,
           COUNT(*) FILTER (WHERE target = 0) AS negative
    FROM cohorts
    GROUP BY GROUPING SETS (
        (horizon_minutes),
        (horizon_minutes, split),
        (horizon_minutes, split, equipment_id),
        (horizon_minutes, split, issue_state),
        (horizon_minutes, split, issue_group),
        (horizon_minutes, split, trigger_type)
    )
)
SELECT horizon_minutes, COALESCE(split, 'all') AS split,
       equipment_id, issue_state, issue_group, trigger_type, origins,
       labeled, origins - labeled AS excluded,
       crosses_partition, incomplete_future, outside_study,
       100.0 * (origins - labeled) / origins AS excluded_pct,
       100.0 * crosses_partition / origins AS crosses_partition_pct,
       100.0 * incomplete_future / origins AS incomplete_future_pct,
       100.0 * outside_study / origins AS outside_study_pct,
       CASE WHEN split IN ('train', 'validation', 'calibration') THEN positive END AS positive,
       CASE WHEN split IN ('train', 'validation', 'calibration') THEN negative END AS negative,
       CASE WHEN split IN ('train', 'validation', 'calibration')
            THEN 100.0 * positive / NULLIF(labeled, 0) END AS positive_pct
FROM counts;

-- Compare both target definitions on the same complete September windows.
CREATE TEMP VIEW stage_05_sensitivity AS
WITH counts AS (
    SELECT horizon_minutes, threshold_minutes, COALESCE(equipment_id, 'fleet') AS equipment_id,
           COUNT(*) AS labeled,
           COUNT(*) FILTER (WHERE unscheduled_downtime_ms >= threshold_minutes * 60000)
               AS downtime_only_positive,
           COUNT(*) FILTER (WHERE operational_downtime_ms >= threshold_minutes * 60000)
               AS combined_positive
    FROM stage_05_output CROSS JOIN stage_05_thresholds
    WHERE split = 'validation' AND target IS NOT NULL
    GROUP BY GROUPING SETS (
        (horizon_minutes, threshold_minutes),
        (horizon_minutes, threshold_minutes, equipment_id)
    )
)
SELECT *, 100.0 * downtime_only_positive / labeled AS downtime_only_positive_pct,
          100.0 * combined_positive / labeled AS combined_positive_pct
FROM counts;

-- Count overlap with the preceding labeled origin for the same machine and horizon.
CREATE TEMP VIEW stage_05_window_overlap AS
WITH neighbours AS (
    SELECT split, horizon_minutes, origin_ms,
           LAG(window_end_ms) OVER (PARTITION BY split, equipment_id, horizon_minutes ORDER BY origin_ms)
               AS previous_window_end
    FROM stage_05_output
    WHERE target IS NOT NULL
)
SELECT split, horizon_minutes, COUNT(previous_window_end) AS adjacent_pairs,
       COUNT(*) FILTER (WHERE origin_ms < previous_window_end) AS overlapping_pairs,
       100.0 * overlapping_pairs / NULLIF(adjacent_pairs, 0) AS overlapping_pct
FROM neighbours GROUP BY split, horizon_minutes;
