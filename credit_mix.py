"""Reprice a blend of two verified loan portfolios at a 7.5% geographic limit."""
import argparse
from collections import defaultdict
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from credit_model import BUDGET, GRADE_PERCENT, read_loans, verify_credit

sys.path.insert(0, str(Path(__file__).resolve().parent / "reproduction"))
from paper_market import PaperMarket
from small_lp import optimize_small, side_prices


def solve_mix(report, market="all-hypotheses"):
    policy = PaperMarket() if market == "all-hypotheses" else side_prices
    verify_credit(report)
    loans = read_loans()
    ds = {r["state_cap_percent"]: r for r in report["runs"] if r["solver"] == "highs-ds"}
    a, b = ds[5]["holdings_usd"], ds[10]["holdings_usd"]
    exposures_a, exposures_b = defaultdict(int), defaultdict(int)
    for loan, xa, xb in zip(loans, a, b, strict=True):
        exposures_a[loan.state] += xa
        exposures_b[loan.state] += xb
    cap = Q(3, 40) * BUDGET
    slope = ds[10]["coupon_bp_dollars"] - ds[5]["coupon_bp_dollars"]
    orientation = (slope > 0) - (slope < 0)
    high = Q(1)
    trials = []
    while True:
        trial = optimize_small({"A": [[1], [-1]], "b": [str(high), 0], "c": [orientation]},
                               price_solver=policy)
        if trial["status"] != "optimal":
            raise ArithmeticError("Unexpected interval optimization status.")
        w, = trial["point"]
        trials.append({key: trial[key] for key in ("price_queries", "elimination_instructions")})
        violations = [s for s in sorted(exposures_a)
                      if exposures_a[s] + w * (exposures_b[s] - exposures_a[s]) > cap]
        if not violations:
            break
        # At w=0 every state meets 5%. Each separating row gives a valid upper
        # bound on w. Add the tightest violated state to the next relaxation.
        high = min((cap - exposures_a[s]) / (exposures_b[s] - exposures_a[s]) for s in violations)

    earned = total = 0
    states, grades = defaultdict(int), defaultdict(int)
    for loan, xa, xb in zip(loans, a, b, strict=True):
        holding = xa + w * (xb - xa)
        if not 0 <= holding <= loan.principal:
            raise ArithmeticError("Position limit exceeded.")
        states[loan.state] += holding
        grades[loan.grade] += holding
        total += holding
        earned += loan.coupon * holding
    if (total != BUDGET or max(states.values()) > cap or
            any(v > Q(BUDGET * GRADE_PERCENT[g], 100) for g, v in grades.items()) or
            earned != ds[5]["coupon_bp_dollars"] + w * slope):
        raise ArithmeticError("Portfolio verification failed.")
    return {"price_market": market, "universe_loans": len(loans), "free_decisions": 1, "state_cap_percent": "7.5",
            "weight_10_percent_portfolio": str(w), "annual_coupon_usd_exact": str(earned / 10000),
            "binding_states": sum(v == cap for v in states.values()), "relaxations": trials}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("credit_report", type=Path)
    p.add_argument("--market", choices=("all-hypotheses", "single-side"), default="all-hypotheses")
    p.add_argument("--compare-full", action="store_true",
                   help="also solve and certify the unrestricted 10,000-holding LP using HiGHS")
    args = p.parse_args()
    result = solve_mix(json.loads(args.credit_report.read_text()), args.market)
    if args.compare_full:
        from credit_benchmark import solve
        unrestricted = solve((7.5, "highs-ds"))
        full_value = Q(unrestricted["coupon_bp_dollars"], 10_000)
        gap = full_value - Q(result["annual_coupon_usd_exact"])
        if gap < 0:
            raise ArithmeticError("Unrestricted upper bound lies below the feasible blend.")
        result["full_comparison"] = {"solver": "highs-ds", "free_decisions": unrestricted["variables"],
                                     "annual_coupon_usd_exact": str(full_value),
                                     "additional_coupon_usd_exact": str(gap)}
    print(json.dumps(result, indent=2))
