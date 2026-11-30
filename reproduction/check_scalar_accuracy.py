"""Compare the preliminary market with an exact scalar interval oracle."""
from collections import Counter
from fractions import Fraction
from itertools import product

from paper_market import PaperMarket, QueryBudget
from small_lp import Unsupported, optimize_small


def interval_answer(rows, objective):
    lower = upper = None
    for a, b in rows:
        if a == 0:
            if b < 0:
                return "infeasible", None
            continue
        bound = Fraction(b) / a
        if a > 0:
            upper = bound if upper is None else min(upper, bound)
        else:
            lower = bound if lower is None else max(lower, bound)
    if lower is not None and upper is not None and lower > upper:
        return "infeasible", None
    if objective == 0:
        return "optimal", 0
    endpoint = upper if objective > 0 else lower
    if endpoint is None:
        return "unbounded", None
    return "optimal", objective * endpoint


def cases():
    digits = (-1, 0, 1)
    for a, b, c in product(digits, repeat=3):
        yield "single row", [(a, b)], c
    for lower, upper, c in product(digits, repeat=3):
        yield "two bounds", [(-1, -lower), (1, upper)], c
    for scale in (1, 2, 10, 1000, 1_000_000):
        yield "row scaling", [(scale, scale)], 1
    for offset in (-1, 0, 1):
        # Move the upper bound across x = 1/3 by one millionth.
        upper = Fraction(1, 3) + Fraction(offset, 1_000_000)
        yield "thin interval", [(-1, -Fraction(1, 3)), (1, upper)], 1


def retry_in_scalar_units(family, rows, c):
    # For the thin-interval fixture, express x as the distance from 1/3
    # in millionths. For the row-scaling fixture, retain the original x.
    offset, unit = (Fraction(1, 3), Fraction(1, 1_000_000)) if family == "thin interval" else (0, 1)
    factors = [abs(a * unit) or 1 for a, _ in rows]
    scaled = {
        "A": [[str(Fraction(a * unit) / k)] for (a, _), k in zip(rows, factors, strict=True)],
        "b": [str(Fraction(b - a * offset) / k) for (a, b), k in zip(rows, factors, strict=True)],
        "c": [c],
    }
    result = optimize_small(scaled, price_solver=PaperMarket(max_queries=2000, max_entries=50_000))
    if result["status"] != "optimal":
        raise AssertionError(f"Rescaled fixture returned {result['status']}")
    x = offset + unit * result["point"][0]
    y = [unit * v / k for v, k in zip(result["multipliers"], factors, strict=True)]
    # Independent primal-dual check on the original, unscaled inequalities.
    if (any(a*x > b for a, b in rows) or any(v < 0 for v in y)
            or sum(a*v for (a, _), v in zip(rows, y, strict=True)) != c
            or sum(b*v for (_, b), v in zip(rows, y, strict=True)) != c*x):
        raise AssertionError("Mapped certificate failed on the original data")
    return c*x, result["price_queries"]


def main():
    counts = Counter()
    for family, rows, c in cases():
        expected = interval_answer(rows, c)
        instance = {"A": [[str(a)] for a, _ in rows], "b": [str(b) for _, b in rows], "c": [c]}
        try:
            result = optimize_small(instance, price_solver=PaperMarket(max_queries=2000, max_entries=50_000))
        except (Unsupported, QueryBudget) as error:
            counts[family, "resource limit"] += 1
            print(f"{family} {rows}, c={c}, expected {expected}: {error}")
            if family in ("row scaling", "thin interval") and expected[0] == "optimal":
                objective, queries = retry_in_scalar_units(family, rows, c)
                if objective != expected[1]:
                    raise AssertionError(f"Expected {expected[1]}, obtained {objective}")
                print(f"  equivalent units: certified objective={objective}, queries={queries}")
                counts[family, "recovered"] += 1
            continue
        actual = result["status"], result.get("objective")
        if actual != expected:
            raise AssertionError(f"{instance}: expected {expected}, obtained {actual}")
        counts[family, actual[0]] += 1
        if family == "row scaling":
            print(f"scale={rows[0][0]}, objective={actual[1]}, queries={result['price_queries']}")
    for (family, outcome), count in sorted(counts.items()):
        print(f"{family:14} {outcome:14} {count}")


if __name__ == "__main__":
    main()
