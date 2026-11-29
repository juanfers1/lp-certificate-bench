"""Exact signed-coordinate symmetry reduction for the all-hypothesis market."""
from collections import Counter
from itertools import product
from math import prod

from recursive_prices import median, option_value, signed
from small_lp import Unsupported


def partition(history, n):
    blocks, members = {}, []
    for i in range(n):
        signature = tuple(v[i] for p, z in history for v in (p, z))
        negative = tuple(-v for v in signature)
        sign = 1 if signature >= negative else -1
        key = max(signature, negative)
        members.append((blocks.setdefault(key, len(blocks)), sign))
    return tuple(members)


def compress(vector, members):
    result = [None] * (1 + max(k for k, _ in members))
    for x, (k, sign) in zip(vector, members, strict=True):
        if result[k] is not None and result[k] != sign*x:
            return None
        result[k] = sign*x
    return tuple(result)


class GroupedMarket:
    def __init__(self, members, radius, max_entries):
        sizes = Counter(k for k, _ in members)
        g = len(sizes)
        self.g, self.base = g, 2*radius + 2
        cells = self.base**(2*g)
        lookup_entries = (4*radius + 1)**g * (4*radius)
        if max(cells, lookup_entries) > max_entries:
            raise Unsupported(f"The exact market needs {cells} menu cells and "
                              f"{lookup_entries} price lookups across {g} groups at R={radius}.")
        bids = (None, *(2*b for b in range(-radius, radius+1)))
        self.menus = list(product(bids, repeat=2*g))
        # Maximum at digit j = all choices <=j minus all choices <j.
        counts = [[(j+1)**sizes[k] - j**sizes[k] for j in range(self.base)]
                  for k in range(g) for _ in range(2)]
        self.weights = [prod(t[j] for t, j in zip(counts, digits))
                        for digits in product(range(self.base), repeat=2*g)]
        self.weights[0] = 0  # omit the completely empty hypothesis
        self.point_keys = []
        for p in product(range(-2*radius, 2*radius+1), repeat=g):
            keys = []
            for threshold in range(4*radius):
                index = 0
                for s in range(2*g):
                    largest = (threshold + signed(p, s)) // 2
                    digit = min(self.base-1, max(0, 1+radius+largest))
                    index = self.base*index + digit
                keys.append(index)
            self.point_keys.append((p, keys))
        self.point_keys.sort(key=lambda item: (sum(map(abs, item[0])), item[0]))

    def proposal(self):
        # Sum wealth over every rectangular lower set of menu digits.
        sums = self.weights.copy()
        stride = 1
        for _ in range(2*self.g):
            block = stride*self.base
            for start in range(0, len(sums), block):
                for i in range(start+stride, start+block):
                    sums[i] += sums[i-stride]
            stride = block
        # For integer twice-utilities U, maximizing sum_t wealth(U<=t)
        # minimizes the weighted sum of U exactly.
        return max(self.point_keys, key=lambda item: sum(sums[i] for i in item[1]))[0]

    def update(self, p, z, repeats=1):
        wrong = sum(1 << s for s in range(2*self.g) if signed(z, s) < 0)
        outside = 1 << (2*self.g)
        factors = (1, 2**repeats, 3**repeats)
        for i, menu in enumerate(self.menus):
            _, active = option_value(menu, p)
            gain = -1 if active & wrong else 0 if active & outside else 1
            self.weights[i] *= factors[gain+1]


def run_market(n, radius, query, max_entries):
    count = (2*radius+2)**(2*n) - 1
    rounds = 1
    while 3**rounds <= (2**rounds)*count**2:
        rounds += 2
    members, market = (), None
    history = []
    for _ in range(rounds):
        new_members = partition(history, n)
        if members != new_members:
            members = new_members
            market = GroupedMarket(members, radius, max_entries)
            prior = Counter((compress(p, members), compress(z, members)) for p, z in history)
            for (p, z), repeats in prior.items():
                market.update(p, z, repeats)
        proposal = market.proposal()
        p = tuple(s*proposal[k] for k, s in members)
        z = query(p)
        history.append((p, z))
        reduced = compress(z, members)
        if reduced is not None:
            market.update(proposal, reduced)
    return tuple(median(Counter(p[j] for p, _ in history)) for j in range(n))
