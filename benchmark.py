"""Compare native HiGHS and fixed-price reciprocal probes on real rational LPs."""
from argparse import ArgumentParser
from fractions import Fraction as Q
import json
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import scipy
import sympy
from hashlib import sha256
from scipy.optimize import linprog

from exact import recover
from models import CASES, DATA, METHODS, distort, dot, holds, load_model, row_scales, unit


def float_system(rows):
    if not rows:
        return None, None
    return (np.array([row for row, _ in rows], dtype=float),
            np.array([rhs for _, rhs in rows], dtype=float))


def solve_float(n, rows, equalities, method, objective=None):
    A, b = float_system(rows)
    E, f = float_system(equalities)
    c = np.zeros(n) if objective is None else np.array(objective, dtype=float)
    return linprog(c, A_ub=A, b_ub=b, A_eq=E, b_eq=f,
                   bounds=(None, None), method=method)


def primal_candidate(n, rows, method, objective=None):
    result = solve_float(n, rows, (), method, objective)
    point = recover(result.x, rows) if result.success else None
    return point, result


def dual_rows(rows):
    A, b = zip(*rows, strict=True)
    return tuple(zip(*A, strict=True)), b


def find_farkas(rows, scales, method, box_upper):
    """Search in y_i = scale_i*u_i with -b^T y = 1."""
    cols, b = dual_rows(rows)
    m = len(rows)
    equations = [(tuple(a * scale for a, scale in zip(col, scales, strict=True)), Q(0))
                 for col in cols]
    equations.append((tuple(-a * scale for a, scale in zip(b, scales, strict=True)), Q(1)))
    bounds = [(unit(m, j, -1), Q(0)) for j in range(m)]
    if box_upper is not None:
        bounds.extend((unit(m, j), box_upper) for j in range(m))
    result = solve_float(m, bounds, equations, method)
    u = recover(result.x, bounds, equations) if result.success else None
    if u is None:
        return None, result.status
    y = tuple(scale * q for scale, q in zip(scales, u, strict=True))
    if (any(q < 0 for q in y) or any(dot(col, y) for col in cols) or dot(b, y) != -1):
        raise ArithmeticError("Invalid exact Farkas certificate.")
    return y, result.status


def check_feasibility(n, rows, variant, method, anchor=Q(1)):
    start = perf_counter()
    box = variant in ("unit-price", "row-balanced")
    scales = (row_scales(rows) if variant in ("balanced-native", "row-balanced")
              else (Q(1),) * len(rows))
    restrictions = [(tuple(q * s for q in row), rhs * s)
                    for (row, rhs), s in zip(rows, scales, strict=True)]
    if box:
        restrictions += [(tuple(-q for q in row), 2 * anchor - rhs)
                         for row, rhs in restrictions]
    point, detail = primal_candidate(n, restrictions, method)
    statuses = [detail.status]
    if point is not None:
        if not holds(point, rows):
            raise ArithmeticError("Recovered point violates the LP.")
        label, certificate = "feasible", point
    else:
        y, status = find_farkas(rows, scales, method, 2 / anchor if box else None)
        statuses.append(status)
        label, certificate = ("infeasible", y) if y is not None else ("unknown", ())
    return {"certificate": label, "witness": [str(q) for q in certificate],
            "seconds": perf_counter() - start, "lp_calls": len(statuses),
            "solver_status": statuses}


def reference_solve(model, method):
    n = len(model.objective)
    point, detail = primal_candidate(n, model.rows, method, model.objective)
    if not detail.success or not np.isclose(detail.fun, float(model.reference), rtol=1e-8):
        raise RuntimeError(f"Did not reproduce the reference optimum: {detail.message}")
    cols, b = dual_rows(model.rows)
    m = len(b)
    equality = list(zip(cols, (-q for q in model.objective), strict=True))
    dual = recover(-detail.ineqlin.marginals, [(unit(m, j, -1), Q(0)) for j in range(m)],
                   equality)
    exact_optimum = point is not None and dual is not None and (
        dot(model.objective, point) == -dot(b, dual))
    if not exact_optimum:
        raise RuntimeError("Could not certify the reference optimum in exact arithmetic.")
    return {"primal": list(map(str, point)), "dual": list(map(str, dual)),
            "objective": float(detail.fun), "exact_optimum": exact_optimum,
            "exact_value": str(dot(model.objective, point)) if exact_optimum else None,
            "variables": n, "source_rows": model.n_rows,
            "inequalities_with_bounds": len(model.rows)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", choices=CASES,
                        default=list(CASES))
    parser.add_argument("--spread", type=int, nargs="+", default=[0, 4, 8, 12])
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--anchor-power", type=int, default=0,
                        help="log2 of the homogenizing-coordinate scale for both probes")
    parser.add_argument("--solver", choices=("highs-ds", "highs-ipm"), default="highs-ds")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats < 1 or any(not 0 <= k <= 20 for k in args.spread):
        parser.error("Use at least one repeat and spreads between 0 and 20.")
    if not -40 <= args.anchor_power <= 40:
        parser.error("Use an anchor power between -40 and 40.")
    if len(set(args.cases)) != len(args.cases) or len(set(args.spread)) != len(args.spread):
        parser.error("Select each case and spread only once.")
    anchor = Q(2) ** args.anchor_power
    report = {"format_version": 2,
              "plan": {"cases": args.cases, "spreads": args.spread, "repeats": args.repeats},
              "environment": {"system": platform.platform(), "scipy": scipy.__version__,
                              "python": platform.python_version(), "numpy": np.__version__,
                              "sympy": sympy.__version__, "solver": args.solver},
              "seed": args.seed, "anchor_power": args.anchor_power,
              "references": {}, "trials": []}
    for case in args.cases:
        lp = load_model(case)
        n = len(lp.objective)
        report["references"][case] = reference_solve(lp, args.solver)
        reference = report["references"][case]
        reference["model_sha256"] = sha256((DATA / f"{case}.json").read_bytes()).hexdigest()
        print(f"{case} verified minimum {reference['exact_value']}", flush=True)
        # Establish the cap variant's ground truth from an exact certificate.
        capped = lp.rows + ((lp.objective, lp.cap),)
        cap_check = check_feasibility(n, capped, "native", args.solver)
        if cap_check["certificate"] != "infeasible":
            raise RuntimeError(f"Could not certify the infeasible cap for {case}.")
        for group, original in (("original", lp.rows), ("cost-cap", capped)):
            for spread in args.spread:
                for repeat in range(args.repeats):
                    seed = args.seed + repeat
                    rows = distort(original, spread, seed)
                    expected = "feasible" if group == "original" else "infeasible"
                    for variant in METHODS:
                        result = check_feasibility(n, rows, variant, args.solver, anchor)
                        if result["certificate"] not in (expected, "unknown"):
                            raise ArithmeticError(f"Unexpected sign on {case}, {group}, {variant}.")
                        report["trials"].append({"case": case, "group": group, "spread": spread,
                                                 "repeat": repeat, "method": variant, **result})
                        print(f"{case:9} {group:8} {spread:2} {variant:12} "
                              f"{result['certificate']:10} {result['seconds']:8.3f}s", flush=True)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
