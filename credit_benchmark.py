"""Solve the sparse historical loan portfolio under two concentration policies."""
import argparse
import json
import multiprocessing
import platform
import resource
import sys
from pathlib import Path
from time import perf_counter

from credit_model import (BUDGET, DATA_SHA, FORMAT, SOLVERS, STATE_PERCENTS,
                          check_credit_run, limits, read_loans)


def solve(config):
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    from scipy.sparse import csr_matrix

    percent, solver = config
    loans = read_loans()
    caps = limits(loans, percent)
    index = {k: i for i, k in enumerate(caps)}
    n = len(loans)
    columns = np.arange(n)
    group_rows = [index[l.state] for l in loans] + [index[l.grade] for l in loans]
    A = csr_matrix((np.ones(2*n), (group_rows, np.tile(columns, 2))), shape=(len(caps), n))
    budget = csr_matrix((np.ones(n), (np.zeros(n, dtype=int), columns)), shape=(1, n))
    principal = [loan.principal for loan in loans]
    coupon = np.array([loan.coupon for loan in loans])
    bounds = np.column_stack((np.zeros(n), principal))
    start = perf_counter()
    result = linprog(-coupon, A_ub=A, b_ub=list(caps.values()), A_eq=budget, b_eq=[BUDGET],
                     bounds=bounds, method=solver)
    elapsed = perf_counter() - start
    if not result.success:
        raise RuntimeError(result.message)
    # The exact checker decides whether the rounded candidate proves optimality.
    x = [round(float(v)) for v in result.x]
    prices = {k: round(-float(v)) for k, v in zip(caps, result.ineqlin.marginals, strict=True)}
    run = {"solver": solver, "state_cap_percent": percent, "holdings_usd": x,
           "cap_prices_bp": prices, "budget_price_bp": round(-float(result.eqlin.marginals[0])),
           "coupon_bp_dollars": sum(l.coupon * v for l, v in zip(loans, x, strict=True)),
           "matrix_rows": A.shape[0]+1, "variables": n, "nonzeros": A.nnz+budget.nnz,
           "solve_seconds": elapsed, "iterations": result.nit, "crossover_iterations": result.crossover_nit,
           "scipy": scipy.__version__}
    check_credit_run(loans, run)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    run["process_peak_mib"] = peak / (1024**2 if sys.platform == "darwin" else 1024)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    configs = [(pct, solver) for pct in STATE_PERCENTS for solver in SOLVERS]
    # A fresh sequential worker makes peak RSS comparable across runs.
    with multiprocessing.get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
        runs = pool.map(solve, configs, chunksize=1)
    for r in runs:
        print(f"{r['state_cap_percent']:2}% {r['solver']:9}  "
              f"coupon {r['coupon_bp_dollars']/10000:,.2f} USD/year  "
              f"{r['solve_seconds']:.3f} s  {r['process_peak_mib']:.1f} MiB")
    report = {"case_format": FORMAT, "data_sha256": DATA_SHA, "system": platform.platform(),
              "python": platform.python_version(), "runs": runs}
    args.output.write_text(json.dumps(report, separators=(",", ":")) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
