"""Compare the compressed market with literal expert enumeration at every query."""
from fractions import Fraction
from itertools import product
import unittest

from finite_experts import run_market
from paper_market import PaperMarket, QueryBudget
from recursive_prices import option_value, signed
from small_lp import optimize_small


class AllHypothesesTests(unittest.TestCase):
    def test_full_transcript(self):
        n = 2
        menus = [m for m in product((None, -2, 0, 2), repeat=2*n) if any(v is not None for v in m)]
        table = {p: [option_value(m, p) for m in menus]
                 for p in product(range(-2, 3), repeat=n)}
        weights, consistent = [1]*len(menus), [True]*len(menus)
        answers = ((1, 1), (1, -1), (-1, 1), (1, 1), (-1, -1))
        transcript = []

        def query(p):
            def objective(q):
                return sum(w*u for w, (u, _) in zip(weights, table[q]))
            self.assertEqual(objective(p), min(map(objective, table)))
            z = answers[len(transcript) % len(answers)]
            wrong = sum(1 << s for s in range(2*n) if signed(z, s) < 0)
            for i, (_, active) in enumerate(table[p]):
                bad = bool(active & wrong)
                consistent[i] &= not bad
                weights[i] *= 1 if bad else 2 if active & (1 << (2*n)) else 3
            transcript.append(p)
            return z

        result = run_market(n, 1, query, 5000)
        self.assertEqual(len(transcript), 29)
        self.assertTrue(all(not keep or option_value(m, result)[0] == 0
                            for m, keep in zip(menus, consistent)))

    def test_outcomes_and_budget(self):
        cases = [([[1], [-1]], [1, 0], [1], "optimal", "objective", 1),
                 ([[-1]], [0], [1], "unbounded", "ray", (1,)),
                 ([[1], [-1]], [0, -4], [1], "infeasible", "multipliers",
                  (Fraction(1, 4), Fraction(1, 4)))]
        for a, b, c, status, key, expected in cases:
            result = optimize_small(dict(A=a, b=b, c=c), price_solver=PaperMarket())
            self.assertEqual((result["status"], result[key]), (status, expected))
        with self.assertRaisesRegex(QueryBudget, "3 real label queries"):
            optimize_small(dict(A=[[0]], b=[-1], c=[1]),
                           price_solver=PaperMarket("recursive", 3))


if __name__ == "__main__":
    unittest.main()
