"""Run a manuscript price market inside exact LP witness recovery."""
from argparse import ArgumentParser
from functools import lru_cache
import json
from pathlib import Path

from finite_experts import run_market
from recursive_prices import Search, schedule
from small_lp import Box, Unsupported, optimize_small


class QueryBudget(RuntimeError):
    pass


class PaperMarket:
    def __init__(self, method="all-hypotheses", max_queries=2000, max_entries=2_000_000):
        self.method = method
        self.max_queries = max_queries
        self.max_entries = max_entries

    def __call__(self, basis, n, stats):
        box = Box(basis, n, direct=True)
        stats.price_searches += 1

        @lru_cache(None)
        def labels(p):
            stats.distinct_box_probes += 1
            bits = box.labels_at(p)
            return tuple(1 if bits & (1 << j) else -1 for j in range(n))

        def query(p):
            if stats.price_queries >= self.max_queries:
                raise QueryBudget(f"{stats.price_queries} real label queries answered; "
                                  "budget exhausted before an LP certificate.")
            stats.price_queries += 1
            return labels(tuple(p))

        if self.method == "all-hypotheses":
            prices = run_market(n, box.radius, query, self.max_entries)
        elif self.method == "recursive":
            if n not in (1, 2):
                raise Unsupported("The recursive vertex enumerator supports N=1,2.")
            if schedule(n, box.radius)[3] > self.max_entries:
                raise Unsupported("The ordered recursive expert pool exceeds the entry budget.")
            gen = Search(n, box.radius).run()
            event = next(gen)
            try:
                while True:
                    event = gen.send(query(event[3]))
            except StopIteration as done:
                prices = done.value[0]
            finally:
                gen.close()
        else:
            raise ValueError(f"Unknown market {self.method}")
        if any(v == 0 for v in prices):
            raise ArithmeticError("A completed search left a circuit sign unresolved.")
        return tuple(1 if v > 0 else -1 for v in prices)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("instance", type=Path)
    parser.add_argument("--market", choices=("all-hypotheses", "recursive"), default="all-hypotheses")
    parser.add_argument("--queries", type=int, default=2000)
    parser.add_argument("--max-entries", type=int, default=2_000_000)
    args = parser.parse_args()
    if min(args.queries, args.max_entries) <= 0:
        parser.error("Budgets must be positive.")
    try:
        result = optimize_small(json.loads(args.instance.read_text()),
                                price_solver=PaperMarket(args.market, args.queries, args.max_entries))
    except (QueryBudget, Unsupported) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(result, default=str))
