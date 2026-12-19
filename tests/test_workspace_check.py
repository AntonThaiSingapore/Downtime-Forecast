"""Small file fixtures for the Stage 01 workspace check."""

import json
from pathlib import Path
import tempfile
import unittest

from src.check_workspace import inspect_csv, write_report


class WorkspaceCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_counts_data_rows_and_imputed_records(self):
        path = self.root / "intervals.csv"
        path.write_text("equipment_ID,is_imputed\ns_1,false\ns_2,true\n", encoding="utf-8")

        result = inspect_csv(path)

        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["columns"], 2)
        self.assertEqual(result["imputed_rows"], 1)
        self.assertEqual(result["machines"], ["s_1", "s_2"])

    def test_reports_the_line_with_the_wrong_number_of_fields(self):
        path = self.root / "intervals.csv"
        path.write_text("equipment_ID,is_imputed\ns_1\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "line 2: expected 2 fields, found 1"):
            inspect_csv(path)

    def test_rejects_an_invalid_imputation_flag(self):
        path = self.root / "intervals.csv"
        path.write_text("equipment_ID,is_imputed\ns_1,maybe\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "invalid is_imputed value"):
            inspect_csv(path)

    def test_report_can_be_regenerated(self):
        path = self.root / "outputs" / "report.json"
        write_report({"input_integrity": "Fail"}, path)
        write_report({"input_integrity": "Pass"}, path)

        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"input_integrity": "Pass"})
