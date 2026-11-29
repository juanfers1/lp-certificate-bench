"""Recheck saved feasibility certificates and reciprocal-box bounds exactly."""
from argparse import ArgumentParser
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from math import isclose
import json
from pathlib import Path

from models import CASES, DATA, METHODS, distort, dot, holds, load_model, row_scales


GROUPS = ("original", "cost-cap")


def verify_plan(report):
    plan = report["plan"]
    cases, spreads, repeats = plan["cases"], plan["spreads"], plan["repeats"]
    if (not cases or len(set(cases)) != len(cases) or not set(cases) <= set(CASES)
            or set(cases) != set(report["references"])):
        raise ValueError("Invalid case list or missing reference.")
    if (not spreads or len(set(spreads)) != len(spreads)
            or any(type(k) is not int or not 0 <= k <= 20 for k in spreads)
            or type(repeats) is not int or repeats < 1):
        raise ValueError("Invalid spread or repeat plan.")
    trials = report["trials"]
    if len(trials) != len(cases) * len(GROUPS) * len(spreads) * repeats * len(METHODS):
        raise ValueError("Trial count differs from the declared plan.")
    expected = set(product(cases, GROUPS, spreads, range(repeats), METHODS))
    for trial in trials:
        key = tuple(trial[field] for field in ("case", "group", "spread", "repeat", "method"))
        if key not in expected:
            raise ValueError(f"Unexpected or duplicate trial {key!r}.")
        expected.remove(key)


def verify_reference(name, lp, reference):
    digest = sha256((DATA / f"{name}.json").read_bytes()).hexdigest()
    if digest != reference["model_sha256"]:
        raise ValueError(f"Model fingerprint differs for {name}.")
    x = tuple(map(Q, reference["primal"]))
    y = tuple(map(Q, reference["dual"]))
    A, b = zip(*lp.rows, strict=True)
    c = lp.objective
    if (len(x) != len(c) or len(y) != len(b) or not holds(x, lp.rows) or min(y) < 0
            or any(dot(col, y) != -cost for col, cost in zip(zip(*A, strict=True), c, strict=True))):
        raise ValueError(f"Invalid optimality witness for {name}.")
    value = dot(c, x)
    if (reference["exact_optimum"] is not True or value != Q(reference["exact_value"])
            or value != -dot(b, y) or value <= lp.cap
            or not isclose(reference["objective"], float(value), rel_tol=1e-8, abs_tol=1e-8)):
        raise ValueError(f"Invalid reported optimum or cost cap for {name}.")


def verify(report):
    version = report.get("format_version", 1)
    if version == 1 and "plan" in report:
        raise ValueError("A report with a trial plan requires format version 2.")
    if version not in (1, 2):
        raise ValueError(f"Unsupported report version {version!r}.")
    if version == 2:
        verify_plan(report)
    models = {name: load_model(name) for name in report["references"]}
    if version == 2:
        for name, lp in models.items():
            verify_reference(name, lp, report["references"][name])
    anchor = Q(2) ** report["anchor_power"]
    count = 0
    for trial in report["trials"]:
        if trial["group"] not in GROUPS or trial["method"] not in METHODS or trial["case"] not in models:
            raise ValueError("Unrecognized trial group, method, or case.")
        status = trial["certificate"]
        if status == "unknown":
            if trial["witness"]:
                raise ValueError("Unexpected witness on an unknown result.")
            continue
        lp = models[trial["case"]]
        rows = lp.rows
        if trial["group"] == "cost-cap":
            rows += ((lp.objective, lp.cap),)
        rows = distort(rows, trial["spread"], report["seed"] + trial["repeat"])
        witness = tuple(map(Q, trial["witness"]))
        expected = "infeasible" if trial["group"] == "cost-cap" else "feasible"
        if status != expected:
            raise ValueError(f"Unexpected outcome for {trial['case']}.")
        probe = trial["method"] in ("unit-price", "row-balanced")
        scales = row_scales(rows) if trial["method"] == "row-balanced" else (Q(1),) * len(rows)
        A, b = zip(*rows, strict=True)
        if status == "feasible":
            valid = len(witness) == len(lp.objective) and holds(witness, rows)
            if valid and probe:
                valid = all(s * (rhs - dot(row, witness)) <= 2 * anchor
                            for row, rhs, s in zip(A, b, scales, strict=True))
        else:
            valid = (len(witness) == len(rows) and min(witness) >= 0
                     and all(dot(col, witness) == 0 for col in zip(*A, strict=True))
                     and dot(b, witness) == -1)
            if valid and probe:
                valid = all(y <= 2 * s / anchor for y, s in zip(witness, scales, strict=True))
        if not valid:
            raise ValueError(f"Invalid {status} witness for {trial['case']} / {trial['method']}.")
        count += 1
    return count


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    for name in parser.parse_args().reports:
        report = json.loads(name.read_text(encoding="utf-8"))
        if "case_format" in report:
            from credit_model import verify_credit
            verify_credit(report)
            print(f"{name}: exact credit portfolio optima checked for all {len(report['runs'])} trials.")
            continue
        count = verify(report)
        scope = (f"{len(report['references'])} exact optima and complete trial plan checked"
                 if report.get("format_version", 1) == 2 else "legacy report, trial witnesses only")
        print(f"{name}: {count} exact witnesses across {len(report['trials'])} trials, {scope}.")


if __name__ == "__main__":
    main()
