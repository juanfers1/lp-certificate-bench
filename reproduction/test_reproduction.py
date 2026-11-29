"""Tests for the exact market specialization, paper tree and Lean-exported prefix."""
import unittest
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

from recursive_prices import Search, option_value, schedule, signed
from small_lp import Box, Unsupported, optimize_small
from solve import execute, read_program


class ReproductionTests(unittest.TestCase):
    def test_prefix(self):
        prefix = read_program(Path(__file__).with_name("optimizer_prefix.jsonl"))
        self.assertEqual(len(prefix), 60)
        for m, d in ((1, 1), (2, 1), (3, 2), (7, 5)):
            # The synthetic halt only observes the state at the prefix boundary.
            _, data, index, _ = execute(prefix + [("halt", 0)], [m, d], [Q(-3)], 100_000)
            primal = m*d + m
            src = 3 + 2*(2*primal+d)
            self.assertEqual([index[j] for j in (9, 11, 15, 19, 13, 17)],
                             [m, d, primal, primal+d, src, src])
            self.assertEqual(data, {0: Q(-3)})

    def test_all_optimization_branches(self):
        cases = [([[1], [-1]], [1, 0], [1], "optimal", "objective", 1),
                 ([[1], [-1]], [0, -1], [1], "infeasible", "multipliers", (1, 1)),
                 ([[-1]], [0], [1], "unbounded", "ray", (1,)),
                 ([[0]], [0], [0], "optimal", "objective", 0),
                 ([[2]], ["3/5"], [1], "optimal", "objective", Q(3, 10)),
                 ([[1, 1]], [1], [1, 1], "optimal", "objective", 1)]
        for a, b, c, status, key, expected in cases:
            with self.subTest(a=a, b=b, c=c):
                result = optimize_small({"A": a, "b": b, "c": c})
                self.assertEqual((result["status"], result[key]), (status, expected))
                self.assertEqual(result["feasibility_calls"], 1 if status == "infeasible" else 2)

    def test_visibility_and_scaling(self):
        box = Box([[1, 1000]], 2)
        self.assertLessEqual(Q(1000)*box.base_scales[1], 3 * box.base_scales[0])
        self.assertEqual(box.labels_at((0, 0)), 3)
        self.assertEqual(Box([[1, -1]], 2).labels_at((0, 0)), 0)
        # A projective cross ratio too extreme for a single diagonal.
        with self.assertRaises(Unsupported):
            Box([[1, 0, 1, 1], [0, 1, 1, 1000]], 4)

    def test_explicit_recursive_market(self):
        self.assertEqual(schedule(2, 1), (7, 524289, 588801, 1762560))
        search = Search(1, 1)
        history = ((1,),)
        menus, groups, prices, values = search.market(history)
        grouped = [0] * len(menus)
        for i, w in zip(groups, search.initial):
            grouped[i] += w
        # Independent literal expansion of each of the four guessed positions.
        # Future pivots contribute zero at this level.
        options = list(product(range(2), (-1, 0, 1)))
        for (price,), value in zip(prices, values):
            total = 0
            for bets in product(options, repeat=4):
                raw = max(2*bid - signed((price,), s) for s, bid in bets)
                total += max(0, raw)
                total += sum(max(0, raw - 2*b + signed(history[0], s)) for s, b in options)
            self.assertEqual(sum(a*b for a, b in zip(grouped, value)), total)
        self.assertEqual(option_value((0, 0), (0,)), (0, 7))

    def test_recursive_returns_and_child_wealth(self):
        search = Search(1, 1)
        # Shorten ONLY this unit test so the parent can consume finished children.
        search.depth, search.r, search.root_rounds = 2, 1, 1
        gen = search.run()
        level, _, p1, x1 = next(gen)
        self.assertEqual((level, p1, x1), (1, (0,), (0,)))
        level, _, p0, x0 = gen.send((1,))
        self.assertEqual((level, p0, x0), (0, (0,), (0,)))
        with self.assertRaises(StopIteration) as done:
            gen.send((-1,))
        returned, wealth, den = done.exception.value
        self.assertEqual(returned, (0,))
        for (menu, pivot), initial, actual in zip(search.classes, search.initial, wealth):
            def gain(depth, label):
                if pivot is not None and pivot[0] >= depth:
                    return 0
                shift = 0 if pivot is None else 2*pivot[1][1]
                utilities = [(0, 0)] + [(b-shift, signed((label,), i))
                                        for i, b in enumerate(menu) if b is not None]
                return min(g for u, g in utilities if u == max(a for a, _ in utilities))
            c, eta = Q(1, 2**14), Q(1, 16)
            child = (1-c)*(1+eta*gain(1, 1)) + c
            expected = initial*((1-c)*(1+eta*gain(0, -1)) + c*child)
            self.assertEqual(Q(actual, den), expected)


if __name__ == "__main__":
    unittest.main()
