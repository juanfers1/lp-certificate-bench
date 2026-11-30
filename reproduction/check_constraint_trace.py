"""Run Lean on two scalar LPs and verify every reply from the original rows."""
from fractions import Fraction as Q
import subprocess
import sys


def verify_query(rows, price, reply):
    # Find a rational anchor t with 1/4 <= 2^(-p)*t <= 1. Squaring
    # permits an exact test even when the price scale is irrational.
    twice = 2 * price
    if twice.denominator != 1:
        raise ValueError(f"Expected a half-integral price, received {price}")
    t = Q(2) ** (price.numerator // price.denominator)
    priced_square = Q(2) ** (-int(twice)) * t*t
    if not Q(1, 16) <= priced_square <= 1:
        raise ArithmeticError("Anchor falls outside the priced label box")

    # Use all four inequalities, without the Lean determinant or a projector.
    lower, upper = [], []
    for a, b in rows:
        (upper if a > 0 else lower).append(Q(b, a))
    lo, hi = max(lower), min(upper)
    if reply != (lo <= hi):
        raise ArithmeticError(f"Wrong reply at price {price}: interval [{lo}, {hi}]")
    if reply:
        x = lo*t
        if any(a*x > b*t for a, b in rows):
            raise ArithmeticError("Primal witness violates an original homogenized row")
    # In the negative case lo > hi excludes every positive anchor,
    # since dividing any alleged witness by that anchor recovers the interval.


def run(driver, name, rows):
    # The Lean reduction accepts equality pairs. Check that the encoding
    # passed to the controller represents the complete inequality input.
    (a, b), opposite, (c, d), other = rows
    if opposite != (-a, -b) or other != (-c, -d) or a == 0 or c == 0:
        raise ValueError("Expected two scalar equations encoded as four paired inequalities")
    p = subprocess.run([*driver, *map(str, (a, b, c, d))],
                       stdout=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Lean exited with status {p.returncode}: {p.stdout}")
    lines = p.stdout.splitlines()
    if not lines or lines[-1] != "budget=24 answers=4 campaign_complete=false":
        raise ValueError(f"Unexpected end of controller trace: {p.stdout}")
    steps = []
    for line in lines[:-1]:
        tag, step, index, num, den, bit = line.split()
        if tag != "query" or int(index) != 0 or int(den) <= 0 or bit not in ("true", "false"):
            raise ValueError(f"Malformed controller message: {line}")
        price = Q(int(num), int(den))
        verify_query(rows, price, bit == "true")
        steps.append(int(step))
        print(f"{name}: step={step} price={price} reply={bit} verified")
    if steps != [6, 11, 16, 21]:
        raise ValueError(f"Unexpected controller query steps: {steps}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Run sh reproduction/build.sh campaign-oracle from the repository root")
    run(sys.argv[1:], "feasible", [(2, 3), (-2, -3), (4, 6), (-4, -6)])
    run(sys.argv[1:], "infeasible", [(2, 3), (-2, -3), (4, 5), (-4, -5)])
