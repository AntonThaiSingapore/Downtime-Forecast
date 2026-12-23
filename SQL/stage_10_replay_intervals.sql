-- Compute the start of the continuous state before trimming to replay dates.
-- Carry an interval active at the first clock tick into Day 1.
WITH history AS (
    SELECT *, LAG(end_ms) OVER chronology AS previous_end,
              LAG(state) OVER chronology AS previous_state
    FROM machine_states
    WHERE start_ms < ?
    WINDOW chronology AS (PARTITION BY equipment_id ORDER BY start_ms)
), runs AS (
    SELECT *, MAX(CASE WHEN previous_end IS DISTINCT FROM start_ms OR previous_state IS DISTINCT FROM state
                     THEN start_ms END) OVER (PARTITION BY equipment_id ORDER BY start_ms) AS state_start_ms
    FROM history
), bounds AS (
    SELECT ?::BIGINT AS at_start, ?::BIGINT AS at_end
)
SELECT r.equipment_id, r.start_ms, LEAST(r.end_ms, b.at_end) AS end_ms, r.state_start_ms,
       r.state, r.logged_alarm, r.csv_line,
       CASE WHEN r.end_ms < b.at_end THEN src.reported_speed END AS reported_speed,
       CASE WHEN r.end_ms < b.at_end THEN src.pi END AS pi,
       CASE WHEN r.end_ms < b.at_end THEN src.po END AS po,
       CASE WHEN r.end_ms < b.at_end THEN ctr.output_delta END AS output_delta,
       CASE WHEN r.end_ms < b.at_end AND ctr.output_delta IS NOT NULL THEN ctr.previous_start_ms END AS previous_start_ms
FROM runs r CROSS JOIN bounds b
LEFT JOIN validated_intervals src USING (csv_line)
LEFT JOIN production_counters ctr USING (csv_line)
WHERE r.end_ms > b.at_start
ORDER BY r.equipment_id, r.start_ms;
