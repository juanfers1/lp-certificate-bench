"""Execute a bounded trace of the manuscript's recursive price search, N <= 2."""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
from fractions import Fraction
from itertools import combinations, product
import json

from small_lp import Box, reduce_rows


def schedule(n, radius):
    depth = 1
    while 5 ** depth <= 2 * n * 4 ** depth:
        depth += 2
    choices = 2 * n * (2 * radius + 1)
    experts = choices ** 4 * (1 + depth * choices)
    r = 2 ** 19 + 1
    return depth, r, r + 3072 * experts.bit_length(), experts


def median(hist):
    remaining = sum(hist.values()) // 2
    for v, count in sorted(hist.items()):
        if remaining < count:
            return v
        remaining -= count
    raise ValueError("Empty price history.")


def signed(vector, slot):
    return vector[slot // 2] * (1 if slot % 2 else -1)


def option_value(menu, price):
    # All prices and bids in this file are twice their actual values.
    best, active = 0, 1 << len(menu)
    for s, bid in enumerate(menu):
        if bid is None:
            continue
        u = bid - signed(price, s)
        if u > best:
            best, active = u, 1 << s
        elif u == best:
            active |= 1 << s
    return best, active


def vertices(menus, n):
    # Include every possible epigraph vertex price. Inactive tie lines can
    # introduce extra candidates. The lexicographically first global minimizer
    # is an extreme point of the bounded optimal price face.
    lines = set()
    for menu in menus:
        options = [((0,) * n, 0)]
        for s, bid in enumerate(menu):
            if bid is not None:
                vec = [0] * n
                vec[s // 2] = 1 if s % 2 else -1
                options.append((vec, bid))
        for (u, b), (v, c) in combinations(options, 2):
            a = tuple(x - y for x, y in zip(u, v))
            lines.add((a, b - c))
    if n == 1:
        return sorted({(b // a,) for (a,), b in lines if a and b % a == 0})
    points = set()
    for ((a, b), k), ((c, d), l) in combinations(lines, 2):
        det = a*d - b*c
        if det:
            x, y = k*d - b*l, a*l - k*c
            if x % det == y % det == 0:
                points.add((x // det, y // det))
    return sorted(points)


class Search:
    def __init__(self, n, radius):
        if n not in (1, 2) or radius < 1:
            raise ValueError("Explicit vertex enumeration supports N=1,2 and positive integer R.")
        self.n = n
        self.depth, self.r, self.root_rounds, self.experts = schedule(n, radius)
        options = list(product(range(2*n), range(-radius, radius+1)))
        counts = Counter()
        for bets in product(options, repeat=4):
            menu = [None] * (2*n)
            for s, bid in bets:
                menu[s] = 2 * bid if menu[s] is None else max(menu[s], 2 * bid)
            counts[tuple(menu)] += 1
        pivots = [None] + list(product(range(self.depth), options))
        self.classes = [(menu, pivot) for menu in counts for pivot in pivots]
        self.initial = [counts[menu] for menu, _ in self.classes]
        assert sum(self.initial) == self.experts

    @lru_cache(maxsize=10)
    def market(self, history):
        menus, group = {}, []
        for menu, pivot in self.classes:
            key = menu
            if pivot is not None:
                level, (s, guess) = pivot
                if level >= len(history):
                    key = (None,) * (2*self.n)
                else:
                    shift = 2 * guess - signed(history[level], s)
                    key = tuple(None if b is None else b - shift for b in menu)
            group.append(menus.setdefault(key, len(menus)))
        points = vertices(menus, self.n)
        values = [[option_value(menu, p)[0] for menu in menus] for p in points]
        return tuple(menus), group, points, values

    def node(self, history, weights, denominator):
        level = len(history)
        if level == self.depth:
            prices = tuple(median(Counter(col)) for col in zip(*history))
            return prices, weights, denominator

        menus, group, points, values = self.market(history)
        hist = [Counter() for _ in range(self.n)]
        for probe in range(self.root_rounds if level == 0 else self.r):
            totals = [0] * len(menus)
            for i, w in zip(group, weights):
                totals[i] += w
            best = min(range(len(points)), key=lambda j: sum(a*b for a, b in zip(values[j], totals)))
            proposal = points[best]
            x, child, child_den = yield from self.node(history + (proposal,), weights, denominator)
            z = yield level, probe + 1, proposal, x
            feedback = tuple((a > b) - (a < b) if a != b else label
                             for a, b, label in zip(x, proposal, z))
            for h, coordinate in zip(hist, x):
                h[coordinate] += 1
            paid = [signed(feedback, s) for s in range(2*self.n)] + [0]
            gains = []
            for menu in menus:
                _, active = option_value(menu, proposal)
                gains.append(min(pay for s, pay in enumerate(paid) if active & (1 << s)))
            # Child wealth was measured in units of its 2^-14 investment.
            # All numerators share a common denominator, so every update is exact.
            adjust = ((1 << 14) - 1) * (child_den // denominator)
            weights = [w * adjust * (16 + gains[i]) + 16 * returned
                       for w, i, returned in zip(weights, group, child)]
            denominator = (1 << 18) * child_den
        return tuple(median(h) for h in hist), weights, denominator

    def run(self):
        return self.node((), self.initial, 1)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--inequality", nargs=2, metavar=("A", "B"), default=("1", "1"),
                        help="price the homogenized slack space of A*x <= B, with R=1")
    parser.add_argument("--queries", type=int, default=3)
    args = parser.parse_args()
    if args.queries < 1:
        parser.error("--queries must be positive")
    a, b = map(Fraction, args.inequality)
    rows, _, _ = reduce_rows([[-a, 0], [b, 1]], 2)
    box = Box(rows, 2)
    search = Search(2, 1)
    leaves = search.root_rounds * search.r ** (search.depth - 1)
    print(json.dumps({"depth": search.depth, "experts": search.experts,
                      "root_probes": search.root_rounds, "leaf_returns_scheduled": leaves}))
    gen = search.run()
    event = next(gen)
    for index in range(args.queries):
        level, probe, proposal, x = event
        bits = box.labels_at(x)
        z = tuple(1 if bits & (1 << j) else -1 for j in range(2))
        print(json.dumps({"query": index + 1, "level": level, "probe": probe,
                          "proposal": [str(Fraction(v, 2)) for v in proposal],
                          "returned": [str(Fraction(v, 2)) for v in x], "label": z}), flush=True)
        # Deliver the last label too. The generator suspends at the next query.
        try:
            event = gen.send(z)
        except StopIteration as done:
            print(json.dumps({"tree_complete": True, "twice_prices": done.value[0]}))
            return
    gen.close()
    print(json.dumps({"tree_complete": False, "queries_answered": args.queries}))


if __name__ == "__main__":
    main()
