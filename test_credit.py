from copy import deepcopy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from credit_model import verify_credit


class CreditCertificateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "credit.json"
            runner = Path(__file__).with_name("credit_benchmark.py")
            subprocess.run([sys.executable, str(runner), "--output", str(report)], check=True)
            cls.generated = json.loads(report.read_text())

    def setUp(self):
        self.report = deepcopy(self.generated)

    def test_policies(self):
        verify_credit(self.report)

    def test_changed_budget_price(self):
        self.report["runs"][0]["budget_price_bp"] += 1000
        with self.assertRaisesRegex(ValueError, "upper bound"):
            verify_credit(self.report)

    def test_missing_policy(self):
        self.report["runs"].pop()
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify_credit(self.report)

    def test_altered_holding(self):
        self.report["runs"][0]["holdings_usd"][0] += 1
        with self.assertRaisesRegex(ValueError, "budget"):
            verify_credit(self.report)
