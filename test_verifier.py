"""Regression checks for false acceptance of damaged benchmark reports."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from verify_results import verify


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "results" / "anchor-plus-8.json"
        cls.report = json.loads(path.read_text(encoding="utf-8"))

    def test_bundled_report(self):
        self.assertGreater(verify(self.report), 0)

    def test_missing_and_duplicated_trials(self):
        report = deepcopy(self.report)
        last = report["trials"].pop()
        with self.assertRaisesRegex(ValueError, "count"):
            verify(report)
        report["trials"].append(report["trials"][0])
        self.assertNotEqual(last, report["trials"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify(report)

    def test_altered_optimum_and_witnesses(self):
        for field in ("exact_value", "primal", "dual", "model_sha256"):
            with self.subTest(field=field):
                report = deepcopy(self.report)
                ref = report["references"]["stigler"]
                if field in ("primal", "dual"):
                    ref[field] = ["0"] * len(ref[field])
                else:
                    ref[field] = "0"
                with self.assertRaises(ValueError):
                    verify(report)


if __name__ == "__main__":
    unittest.main()
