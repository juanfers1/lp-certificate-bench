"""Exact small-instance specialization of the manuscript's price-and-recover algorithm."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass, asdict
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, product
import json
from math import lcm
from pathlib import Path

from solve import dot, eliminate, rational, read_program, verified_result


class Unsupported(ValueError):
    """The explicit small-market assumptions could not be established."""


def reduce_rows(rows, width, pivots_before=None):
    """Rational Gauss-Jordan reduction, retaining a signed pivot product."""
    data = [list(map(Q, row)) for row in rows]
    pivots, determinant = [], Q(1)
    for j in range(width if pivots_before is None else pivots_before):
        k = len(pivots)
        pivot = next((i for i in range(k, len(data)) if data[i][j]), None)
        if pivot is None:
            continue
        if k != pivot:
            data[k], data[pivot] = data[pivot], data[k]
            determinant = -determinant
        scale = data[k][j]
        determinant *= scale
        data[k] = [x / scale for x in data[k]]
        for i, row in enumerate(data):
            if i != k and row[j]:
                data[i] = [x - row[j] * y for x, y in zip(row, data[k])]
        pivots.append(j)
    return data[:len(pivots)], pivots, determinant


def kernel(rows, n):
    basis, pivots, _ = reduce_rows(rows, n)
    generators = []
    for free in sorted(set(range(n)) - set(pivots)):
        v = [Q(0)] * n
        v[free] = Q(1)
        for row, pivot in zip(basis, pivots):
            v[pivot] = -row[free]
        generators.append(v)
    return generators


def restrict(basis, zeros):
    equations = [[row[j] for row in basis] for j in zeros]
    return [[dot(coeffs, col) for col in zip(*basis)]
            for coeffs in kernel(equations, len(basis))]


class Box:
    """Vertices of the paper's positive-slot box for an exactly scaled row space."""
    def __init__(self, basis, n, *, direct=False):
        self.n = n
        self.rank = r = len(basis)
        self.charts = []
        volumes = defaultdict(list)
        for cols in combinations(range(n), r):
            augmented = [[row[j] for j in cols] + list(row) for row in basis]
            reduced, pivots, determinant = reduce_rows(augmented, n + r, r)
            if len(pivots) == r:
                for omit in range(r):
                    volumes[cols[:omit] + cols[omit+1:]].append((cols[omit], abs(determinant)))
                self.charts.append((cols, tuple(zip(*(row[r:] for row in reduced)))))
        self.direct = direct
        self.radius = 1
        self.cache = {}
        if direct:
            # Adjacent maximal minor ratios bound component ratios of circuits
            # on both sides, by complementary minors for the orthogonal side.
            ratio = max((max(v for _, v in group) / min(v for _, v in group)
                         for group in volumes.values()), default=Q(1))
            power = Q(9, 4)
            while power <= ratio:
                self.radius += 1
                power *= Q(9, 4)
            return
        # Exchanging one column describes ratios on elementary vectors of the
        # row space and, by complementary minors, its orthogonal complement.
        # Find D_i such that v_i D_i <= 3 v_j D_j on every exchange.
        bounds = {}
        for exchanges in volumes.values():
            for i, vi in exchanges:
                for j, vj in exchanges:
                    k = 3 * vj / vi
                    bounds[i, j] = min(k, bounds.get((i, j), k))
        scales = [Q(1)] * n
        for _ in range(n):
            changed = False
            for (i, j), k in bounds.items():
                if scales[i] > k * scales[j]:
                    scales[i] = k * scales[j]
                    changed = True
            if not changed:
                break
        if any(scales[i] > k * scales[j] for (i, j), k in bounds.items()):
            raise Unsupported("A single reciprocal diagonal cannot meet the circuit ratio bound.")
        self.base_scales = scales

    def labels(self, positive):
        if positive not in self.cache:
            self.cache[positive] = self.labels_at(tuple(2 if positive & (1 << j) else -2
                                                       for j in range(self.n)))
        return self.cache[positive]

    def labels_at(self, twice_prices):
        n, r = self.n, self.rank
        if r == 0:
            return 0
        if r == n:
            return (1 << n) - 1
        # Common rescaling of the positive block has no effect on its space.
        # A price of +1 multiplies by 1/4, a price of -1 by 4.
        if self.direct:
            scales = [Q(3, 2) ** (-p) for p in twice_prices]
        else:
            scales = [s * (1 << (max(twice_prices) - p))
                      for s, p in zip(self.base_scales, twice_prices, strict=True)]
        unit = 1 << (1000 * n * n)  # measure y in units of epsilon
        upper = 2 * unit
        visible = 0
        for cols, columns in self.charts:
            recon = []
            for j, column in enumerate(columns):
                ratios = [v * Q(scales[j], scales[k]) for v, k in zip(column, cols)]
                den = lcm(*(v.denominator for v in ratios))
                recon.append(([int(v * den) for v in ratios], den))
            for corners in product((False, True), repeat=r):
                vertex = 0
                for j, (coeffs, den) in enumerate(recon):
                    high = sum(a for a, at_upper in zip(coeffs, corners) if at_upper)
                    # low coordinates equal -1 and high coordinates equal upper
                    num = high * upper - (sum(coeffs) - high)
                    if not -den <= num <= upper * den:
                        break
                    if 4 * num >= unit * den:
                        vertex |= 1 << j
                else:
                    visible |= vertex
                    if visible == (1 << n) - 1:
                        return visible
        return visible


@dataclass
class Counts:
    feasibility_calls: int = 0
    price_searches: int = 0
    price_queries: int = 0
    distinct_box_probes: int = 0
    elimination_calls: int = 0
    elimination_instructions: int = 0


def side_prices(basis, n, stats):
    """One expert per nonempty single-side support, with positive circuit demand 1."""
    box = Box(basis, n)
    stats.price_searches += 1
    all_bits = (1 << n) - 1
    # Indices are support masks. The empty support has zero weight.
    plus, minus = [0] + [1] * all_bits, [0] + [1] * all_bits
    votes = [0] * n
    rounds, power, count = 1, 3, 2 * all_bits
    while power <= count * count * (2 ** rounds):
        rounds += 2
        power *= 9
    for _ in range(rounds):
        # Subset sums give the wealth with zero utility at each cube corner.
        def subset_sums(weights):
            totals = weights.copy()
            for j in range(n):
                bit = 1 << j
                for s in range(all_bits + 1):
                    if s & bit:
                        totals[s] += totals[s ^ bit]
            return totals

        win_plus, win_minus = subset_sums(plus), subset_sums(minus)
        p = max(range(all_bits + 1), key=lambda s: win_plus[s] + win_minus[all_bits ^ s])
        z = box.labels(p)
        for j in range(n):
            votes[j] += bool(p & (1 << j))
        for weights, unmet, wrong in ((plus, all_bits ^ p, all_bits ^ z), (minus, p, z)):
            for s in range(1, all_bits + 1):
                active = s & unmet
                bad = (active or s) & wrong
                gain = -1 if bad else int(bool(active))
                weights[s] *= 2 + gain  # twice (1 + gain/2), common to all experts
    stats.price_queries += rounds
    stats.distinct_box_probes += len(box.cache)
    return [1 if 2 * v > rounds else -1 for v in votes]


@lru_cache(maxsize=1)
def recovery_program():
    return read_program(Path(__file__).with_name("openai_elimination.jsonl"))


def feasibility(A, b, stats, max_steps, price_solver):
    m, d = len(b), len(A[0])
    n = m + 1
    if n > 8:
        raise Unsupported(f"The explicit market supports at most 8 slack coordinates, got {n}.")
    stats.feasibility_calls += 1
    generators = [[-v for v in column] + [0] for column in zip(*A)] + [list(b) + [1]]
    primal, _, _ = reduce_rows(generators, n)
    positive = price_solver(primal, n, stats)[-1] == 1
    side = primal if positive else kernel(primal, n)
    zeros = []
    line = side
    for j in range(m):
        trial = restrict(side, zeros + [j])
        if price_solver(trial, n, stats)[-1] == 1:
            zeros.append(j)
            line = trial
    if len(line) != 1 or not line[0][-1]:
        raise ArithmeticError("Support recovery did not produce a witness line.")
    v = [x / line[0][-1] for x in line[0]]
    if any(x < 0 for x in v):
        raise ArithmeticError("Recovered circuit has mixed signs.")
    if not positive:
        y = v[:-1]
        if any(dot(y, col) for col in zip(*A)) or dot(b, y) != -1:
            raise ArithmeticError("Invalid Farkas certificate.")
        return False, y
    rhs = [bound - slack for bound, slack in zip(b, v)]
    system = {"A": [[str(q) for q in row] for row in A], "b": list(map(str, rhs))}
    result = eliminate(recovery_program(), system, max_steps)
    if result["status"] != "solution":
        raise ArithmeticError("Slack reconstruction is inconsistent.")
    stats.elimination_calls += 1
    stats.elimination_instructions += result["instructions"]
    return True, list(result["point"])


def optimize_small(instance, max_steps=10_000_000, *, price_solver=side_prices):
    A = [list(map(rational, row)) for row in instance["A"]]
    b, c = list(map(rational, instance["b"])), tuple(map(rational, instance["c"]))
    m, d = len(b), len(c)
    if min(m, d) == 0 or len(A) != m or any(len(row) != d for row in A):
        raise ValueError("Expected nonempty compatible A, b, c.")
    stats = Counts()
    feasible, base = feasibility(A, b, stats, max_steps, price_solver)
    if not feasible:
        tag, tape = 0, base
    else:
        joint = [row + [0] * m for row in A]
        joint += [[0] * d + [-int(i == j) for j in range(m)] for i in range(m)]
        for sign in (1, -1):
            joint += [[0] * d + [sign * v for v in col] for col in zip(*A)]
        joint.append([-v for v in c] + b)
        rhs = b + [0] * m + list(c) + [-v for v in c] + [0]
        finite, z = feasibility(joint, rhs, stats, max_steps, price_solver)
        if finite:
            tag, tape = 1, z + [dot(c, z[:d])]
        else:
            off = 2 * m
            f = [z[off+j] - z[off+d+j] for j in range(d)]
            gain = dot(c, f)
            if gain >= 0:
                raise ArithmeticError("Joint Farkas certificate has invalid ray denominator.")
            tag, tape = 2, base + [v / gain for v in f]
    result = verified_result(A, b, c, tag, dict(enumerate(tape)))
    method = getattr(price_solver, "method", "explicit-single-side-market")
    return {"method": method, **result, **asdict(stats)}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("instance", type=Path)
    parser.add_argument("--max-steps", type=int, default=10_000_000,
                        help="instruction budget per upstream equation solve")
    args = parser.parse_args()
    try:
        result = optimize_small(json.loads(args.instance.read_text()), args.max_steps)
    except (Unsupported, TimeoutError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(result, default=str))
