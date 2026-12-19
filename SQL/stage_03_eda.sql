-- The Python runner supplies eda_settings.end_ms as an exclusive SGT calendar boundary.
-- These tables are temporary. The Stage 02 database remains open in read-only mode.
CREATE TEMP TABLE eda_spans AS
SELECT s.equipment_id, s.start_ms, LEAST(s.end_ms, end_limit.end_ms) AS end_ms,
       s.start_sgt, s.coverage, s.state
FROM machine_states AS s CROSS JOIN eda_settings AS end_limit
WHERE s.start_ms < end_limit.end_ms;

CREATE TEMP TABLE eda_valid_pairs AS
SELECT equipment_id, previous_logged_state, previous_start_ms, start_ms, available_at_ms,
       DATE_TRUNC('day', make_timestamp(previous_start_ms * 1000) + INTERVAL '8 hours')::DATE AS day_sgt,
       start_ms - previous_start_ms AS measured_ms, input_delta, output_delta
FROM production_counters AS c CROSS JOIN eda_settings AS end_limit
WHERE counter_quality = 'valid' AND available_at_ms < end_limit.end_ms;

CREATE TEMP TABLE eda_alarm_episodes AS
SELECT equipment_id, alarm_code, start_ms, LEAST(a.end_ms, cut.end_ms) - start_ms AS clipped_ms,
       DATE_TRUNC('day', make_timestamp(start_ms * 1000) + INTERVAL '8 hours')::DATE AS day_sgt,
       activation_observed
FROM alarm_events AS a CROSS JOIN eda_settings AS cut
WHERE start_ms < cut.end_ms;

-- Split each span across the SGT days it touches. Using end_ms - 1 excludes a
-- second day when the span ends exactly at its midnight boundary.
CREATE TEMP TABLE eda_daily AS
WITH daily_pieces AS (
    SELECT equipment_id, days.day_sgt::DATE AS day_sgt, coverage, state,
           overlap_ms(start_ms, end_ms,
                      epoch_ms(days.day_sgt - INTERVAL '8 hours'),
                      epoch_ms(days.day_sgt + INTERVAL '16 hours')) AS clipped_ms
    FROM eda_spans
    CROSS JOIN LATERAL generate_series(
        DATE_TRUNC('day', start_sgt),
        DATE_TRUNC('day', make_timestamp((end_ms - 1) * 1000) + INTERVAL '8 hours'),
        INTERVAL '1 day'
    ) AS days(day_sgt)
), exposure AS (
    SELECT equipment_id, day_sgt, SUM(clipped_ms) AS exposure_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE coverage = 'observed'), 0) AS observed_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE coverage = 'imputed'), 0) AS imputed_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE coverage = 'uncovered'), 0) AS uncovered_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE state = 'production'), 0) AS production_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE state = 'idle'), 0) AS idle_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE state = 'scheduled_downtime'), 0) AS scheduled_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE state = 'downtime'), 0) AS unscheduled_ms,
           COALESCE(SUM(clipped_ms) FILTER (WHERE state = 'performance_loss'), 0) AS performance_loss_ms
    FROM daily_pieces
    GROUP BY equipment_id, day_sgt
), alarms AS (
    SELECT equipment_id, day_sgt, COUNT(*) AS alarm_episodes,
           COUNT(*) FILTER (WHERE activation_observed) AS confirmed_alarm_activations
    FROM eda_alarm_episodes
    GROUP BY equipment_id, day_sgt
), counters AS (
    -- Keep a whole measured counter pair in one day. The export does not say
    -- how to distribute the cartons across midnight for a pair that crosses it.
    SELECT equipment_id, day_sgt, COUNT(*) AS valid_pairs, SUM(measured_ms) AS measured_ms,
           SUM(output_delta) AS measured_output
    FROM eda_valid_pairs
    WHERE start_ms <= epoch_ms(day_sgt::TIMESTAMP + INTERVAL '16 hours')
    GROUP BY equipment_id, day_sgt
)
SELECT e.*, e.unscheduled_ms + e.performance_loss_ms AS operational_ms,
       100.0 * e.observed_ms / NULLIF(e.exposure_ms, 0) AS observed_pct,
       100.0 * e.production_ms / NULLIF(e.observed_ms, 0) AS production_pct_observed,
       100.0 * (e.unscheduled_ms + e.performance_loss_ms) / NULLIF(e.observed_ms, 0)
           AS operational_pct_observed,
       COALESCE(a.alarm_episodes, 0) AS alarm_episodes,
       COALESCE(a.confirmed_alarm_activations, 0) AS confirmed_alarm_activations,
       COALESCE(a.confirmed_alarm_activations, 0) * 3600000.0 / NULLIF(e.observed_ms, 0)
           AS confirmed_alarms_per_observed_hour,
       COALESCE(c.valid_pairs, 0) AS valid_counter_pairs,
       COALESCE(c.measured_ms, 0) AS counter_measured_ms,
       c.measured_output AS measured_output,
       c.measured_output * 3600000.0 / NULLIF(c.measured_ms, 0) AS cartons_per_measured_hour
FROM exposure AS e
LEFT JOIN alarms AS a USING (equipment_id, day_sgt)
LEFT JOIN counters AS c USING (equipment_id, day_sgt);

CREATE TEMP VIEW eda_machine_summary AS
WITH totals AS (
    SELECT equipment_id, SUM(exposure_ms) AS exposure_ms, SUM(observed_ms) AS observed_ms,
           SUM(imputed_ms) AS imputed_ms, SUM(uncovered_ms) AS uncovered_ms,
           SUM(production_ms) AS production_ms, SUM(idle_ms) AS idle_ms,
           SUM(scheduled_ms) AS scheduled_ms, SUM(unscheduled_ms) AS unscheduled_ms,
           SUM(performance_loss_ms) AS performance_loss_ms, SUM(operational_ms) AS operational_ms
    FROM eda_daily
    GROUP BY equipment_id
)
SELECT *, 100.0 * observed_ms / NULLIF(exposure_ms, 0) AS observed_pct,
       100.0 * production_ms / NULLIF(observed_ms, 0) AS production_pct_observed,
       100.0 * operational_ms / NULLIF(observed_ms, 0) AS operational_pct_observed
FROM totals;

CREATE TEMP VIEW eda_monthly_trends AS
SELECT equipment_id, DATE_TRUNC('month', day_sgt)::DATE AS month_sgt,
       SUM(exposure_ms) AS exposure_ms, SUM(observed_ms) AS observed_ms,
       SUM(production_ms) AS production_ms, SUM(unscheduled_ms) AS unscheduled_ms,
       SUM(performance_loss_ms) AS performance_loss_ms, SUM(operational_ms) AS operational_ms,
       SUM(imputed_ms + uncovered_ms) AS unknown_ms,
       100.0 * SUM(observed_ms) / NULLIF(SUM(exposure_ms), 0) AS observed_pct,
       100.0 * SUM(operational_ms) / NULLIF(SUM(observed_ms), 0) AS operational_pct_observed
FROM eda_daily
GROUP BY equipment_id, DATE_TRUNC('month', day_sgt);

CREATE TEMP VIEW eda_alarm_pareto AS
WITH counts AS (
    SELECT COALESCE(equipment_id, 'fleet') AS equipment_id, alarm_code,
           COUNT(*) AS episodes, COUNT(*) FILTER (WHERE activation_observed) AS confirmed_activations,
           COUNT(*) - COUNT(DISTINCT equipment_id) AS repeat_episodes,
           SUM(clipped_ms) AS duration_ms, MEDIAN(clipped_ms) AS median_duration_ms
    FROM eda_alarm_episodes
    GROUP BY GROUPING SETS ((equipment_id, alarm_code), (alarm_code))
)
SELECT *,
       ROW_NUMBER() OVER by_frequency AS frequency_rank,
       100.0 * episodes / SUM(episodes) OVER (PARTITION BY equipment_id) AS episode_pct,
       100.0 * SUM(episodes) OVER by_frequency / SUM(episodes) OVER (PARTITION BY equipment_id)
           AS cumulative_episode_pct
FROM counts
WINDOW by_frequency AS (
    PARTITION BY equipment_id ORDER BY episodes DESC, alarm_code ROWS UNBOUNDED PRECEDING
);

CREATE TEMP VIEW eda_transitions AS
WITH counts AS (
    SELECT COALESCE(equipment_id, 'fleet') AS equipment_id, previous_state, new_state,
           COUNT(*) AS transitions
    FROM state_transitions CROSS JOIN eda_settings AS cut
    WHERE transition_ms < cut.end_ms
    GROUP BY GROUPING SETS ((equipment_id, previous_state, new_state), (previous_state, new_state))
)
SELECT *, 100.0 * transitions / SUM(transitions) OVER (PARTITION BY equipment_id, previous_state)
              AS pct_of_departures
FROM counts;

CREATE TEMP VIEW eda_counter_quality AS
SELECT equipment_id, counter_quality, COUNT(*) AS rows,
       COUNT(raw_output_delta) AS recorded_output_deltas,
       COUNT(*) FILTER (WHERE raw_output_delta < 0) AS negative_output_deltas,
       MIN(raw_output_delta) AS min_raw_output_delta, MAX(raw_output_delta) AS max_raw_output_delta,
       COUNT(output_delta) FILTER (WHERE available_at_ms < cut.end_ms) AS available_output_deltas
FROM production_counters AS c CROSS JOIN eda_settings AS cut
WHERE c.start_ms < cut.end_ms
GROUP BY equipment_id, counter_quality;

CREATE TEMP VIEW eda_throughput AS
SELECT equipment_id, COALESCE(previous_logged_state, 'all_states') AS preceding_state,
       COUNT(*) AS valid_pairs, SUM(measured_ms) AS measured_ms,
       SUM(input_delta) AS measured_input, SUM(output_delta) AS measured_output,
       SUM(output_delta) * 3600000.0 / NULLIF(SUM(measured_ms), 0) AS cartons_per_measured_hour
FROM eda_valid_pairs
GROUP BY GROUPING SETS ((equipment_id, previous_logged_state), (equipment_id));
