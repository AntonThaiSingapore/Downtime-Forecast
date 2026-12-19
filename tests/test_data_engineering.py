"""Independent interval and counter examples for the Stage 02 DuckDB rules."""

from datetime import datetime, timezone
import unittest

import duckdb

from src.data_engineering.build_database import PROJECT_ROOT, SCHEMA_SQL, invalid_row_counts


def example_intervals():
    # The 150–180 span is imputed. The 210–240 span has no row.
    return [
        (0, 60, "production", "A_000", 1000, 900, False, 0),
        (60, 90, "downtime", "A_001", 1011, 911, False, 11),
        (90, 120, "downtime", "A_001", 1011, 911, False, 0),
        (120, 150, "performance_loss", "A_000", 1011, 911, False, 0),
        (150, 180, "idle", None, None, None, True, None),
        (180, 210, "downtime", "A_001", 1020, 917, False, None),
        (240, 270, "idle", "A_000", 1030, 925, False, 8),
        (270, 300, "production", "A_000", 55, 50, False, -875),
        (300, 360, "scheduled_downtime", "A_000", 57, 52, False, 2),
    ]


class DataEngineeringTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect(config={"threads": 2})
        self.addCleanup(self.db.close)
        self.db.execute("SET TimeZone = 'UTC'")
        self.db.execute("""
            CREATE TABLE raw_intervals (
                csv_line BIGINT, interval_start VARCHAR, equipment_ID VARCHAR, alarm VARCHAR,
                type VARCHAR, "start" VARCHAR, "end" VARCHAR, elapsed BIGINT, pi BIGINT,
                po BIGINT, speed INTEGER, is_imputed VARCHAR, output BIGINT
            )
        """)
        rows = [
            (line, datetime.fromtimestamp(start, timezone.utc).isoformat(), "s_1", alarm, state,
             str(start), str(end), (end - start) * 1000, pi, po, 4000, str(imputed).lower(), output)
            for line, (start, end, state, alarm, pi, po, imputed, output)
            in enumerate(example_intervals(), start=2)
        ]
        self.db.executemany("INSERT INTO raw_intervals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        self.db.execute("""
            CREATE TABLE original_intervals AS
            SELECT * EXCLUDE (is_imputed, output) FROM raw_intervals WHERE is_imputed = 'false'
        """)
        self.db.execute((PROJECT_ROOT / SCHEMA_SQL).read_text(encoding="utf-8"))

    def test_timestamp_duration_and_original_line(self):
        row = self.db.execute("""
            SELECT start_ms, end_ms, duration_ms, original_csv_line, start_utc, observed_state
            FROM validated_intervals
            WHERE csv_line = 3
        """).fetchone()
        self.assertEqual(row[:4], (60_000, 90_000, 30_000, 3))
        self.assertEqual(row[4].isoformat(), "1970-01-01T00:01:00")
        self.assertEqual(row[5], "downtime")

    def test_unobserved_spans_and_combined_duration(self):
        self.assertEqual(self.db.execute("""
            SELECT start_ms, end_ms, coverage, state FROM machine_states
            WHERE coverage <> 'observed' ORDER BY start_ms
        """).fetchall(), [
            (150_000, 180_000, "imputed", "Unknown"),
            (210_000, 240_000, "uncovered", "Unknown"),
        ])
        self.assertEqual(self.db.execute("""
            SELECT exposure_ms, observed_ms, imputed_ms, uncovered_ms,
                   unscheduled_downtime_ms, performance_loss_ms, operational_downtime_ms FROM machine_summary
        """).fetchone(), (360_000, 300_000, 30_000, 30_000, 90_000, 30_000, 120_000))

    def test_gap_clipping_and_half_open_boundaries(self):
        self.assertEqual(self.db.execute("""
            SELECT overlap_ms(0, 60, 60, 90),
                   overlap_ms(60, 90, 65, 95),
                   overlap_ms(NULL, 90, 65, 95)
        """).fetchone(), (0, 25, None))

    def test_counter_alignment_reset_and_first_reading(self):
        rows = self.db.execute("""
            SELECT start_ms, previous_logged_state, raw_output_delta, output_delta, counter_quality, available_at_ms
            FROM production_counters ORDER BY start_ms
        """).fetchall()
        self.assertEqual(rows[0], (0, None, None, None, "first_reading", None))
        self.assertEqual(rows[1], (60_000, "production", 11, 11, "valid", 90_000))
        self.assertEqual(rows[6], (240_000, "downtime", 8, None, "uncovered_boundary", None))
        self.assertEqual(rows[7], (270_000, "idle", -875, None, "counter_decrease", None))
        self.assertEqual(rows[8], (300_000, "production", 2, 2, "valid", 360_000))

    def test_alarm_episodes_and_observed_transitions(self):
        self.assertEqual(self.db.execute("""
            SELECT start_ms, end_ms, intervals, activation_observed, closure_observed
            FROM alarm_events ORDER BY start_ms
        """).fetchall(), [(60_000, 120_000, 2, True, True), (180_000, 210_000, 1, False, False)])
        transitions = self.db.execute("""
            SELECT transition_ms FROM state_transitions ORDER BY transition_ms
        """).fetchall()
        self.assertEqual(transitions, [(60_000,), (120_000,), (270_000,), (300_000,)])

    def test_audit_detects_overlap(self):
        self.assertEqual(sum(invalid_row_counts(self.db).values()), 0)
        self.db.execute("UPDATE validated_intervals SET end_ms = 61000 WHERE start_ms = 0")
        self.assertEqual(invalid_row_counts(self.db)["overlap"], 1)
