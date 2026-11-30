"""Synthetic sector cap experiment. Amounts in COP millions, annual rates in bp."""
import argparse
import csv
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path

from scipy.optimize import linprog

BUDGET = 100_000
FUNDING_BP = 800
BP = 10_000


@dataclass(frozen=True)
class Tranche:
    sector: str
    name: str
    limit: int
    coupon: F
    base_loss: F
    stress_loss: F

    @property
    def target(self):
        return self.sector == "Construcción"

    @property
    def margin(self):
        return self.coupon - F(FUNDING_BP, BP) - self.base_loss


def load():
    with Path(__file__).with_name("tramos.csv").open(encoding="utf-8", newline="") as source:
        result = []
        for row in csv.DictReader(source):
            pd, lgd = (F(int(row[k]), BP) for k in ("pd_bp", "lgd_bp"))
            stressed = min(1, 2*pd)*min(1, lgd + F(1, 10)) if row["sector"] == "Construcción" else pd*lgd
            result.append(Tranche(row["sector"], row["tramo"], int(row["cupo_mm"]),
                                  F(int(row["coupon_bp"]), BP), pd*lgd, stressed))
        return result


def exact_dual_bound(tranches, cap):
    # For any budget price p and nonnegative cap price q the expression below
    # bounds the objective from above. Equality with a feasible portfolio suffices.
    margins = {t.margin for t in tranches}
    bounds = []
    for p in margins:
        premiums = {F(0)} | {t.margin - p for t in tranches if t.target and t.margin > p}
        for q in premiums:
            upper = p*BUDGET + q*cap + sum(t.limit*max(0, t.margin-p-q*int(t.target)) for t in tranches)
            bounds.append(upper)
    return min(bounds)


def optimize(tranches, pct):
    cap = F(pct)*BUDGET/100
    res = linprog([-float(t.margin) for t in tranches],
                  A_ub=[[int(t.target) for t in tranches]], b_ub=[float(cap)],
                  A_eq=[[1]*len(tranches)], b_eq=[BUDGET],
                  bounds=[(0, t.limit) for t in tranches], method="highs-ds")
    if not res.success:
        raise RuntimeError(res.message)
    # All tested capacities and budgets are integer millions. Audit the
    # recovered allocation independently of floating-point solver tolerances.
    x = [round(float(v)) for v in res.x]
    sector = sum(v for v, t in zip(x, tranches) if t.target)
    if sum(x) != BUDGET or sector > cap or any(not 0 <= v <= t.limit for v, t in zip(x, tranches)):
        raise ArithmeticError("Recovered allocation failed an original constraint")
    def total(key):
        return sum(v*getattr(t, key) for v, t in zip(x, tranches))
    margin = total("margin")
    if margin != exact_dual_bound(tranches, cap):
        raise ArithmeticError("Primal margin differs from the exact dual upper bound")
    return sector, margin, total("base_loss"), total("stress_loss"), x


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocations", action="store_true", help="Also show holdings by tranche")
    parser.add_argument("--each-percent", action="store_true", help="Sweep every integer cap from 0 to 100")
    args = parser.parse_args()
    tranches = load()
    print("tope_pct,exposicion_mm,margen_mm,perdida_base_mm,perdida_estres_mm")
    caps = range(101) if args.each_percent else (0, 5, 10, 15, 20, 25, 30, 35, 36, 37, 38, 40, 50, 100)
    for pct in caps:
        sector, margin, base, stress, x = optimize(tranches, pct)
        print(f"{pct},{sector},{float(margin):.3f},{float(base):.3f},{float(stress):.3f}")
        if args.allocations:
            print("  " + ", ".join(f"{t.sector} {t.name}={v}" for t, v in zip(tranches, x)))


if __name__ == "__main__":
    main()
