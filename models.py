"""Shared rational model definitions and reproducible trial transformations."""
from dataclasses import dataclass
from fractions import Fraction as Q
import json
from pathlib import Path
from random import Random


DATA = Path(__file__).resolve().parent / "data"
CASES = ("stigler", "stocfor1")
METHODS = ("native", "balanced-native", "unit-price", "row-balanced")


@dataclass
class Model:
    rows: tuple
    objective: tuple
    n_rows: int
    reference: str
    cap: Q


def unit(n, j, value=1):
    return tuple(Q(value if k == j else 0) for k in range(n))


def load_model(name):
    if name not in CASES:
        raise ValueError(f"Unknown case {name!r}")
    raw = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    n = len(raw["variables"])
    rows = []
    for _, sense, rhs, terms in raw["rows"]:
        row = [Q(0)] * n
        for j, value in terms:
            row[j] = Q(value)
        if sense in ("E", "L"):
            rows.append((tuple(row), Q(rhs)))
        if sense in ("E", "G"):
            rows.append((tuple(-q for q in row), -Q(rhs)))
        if sense not in ("E", "L", "G"):
            raise ValueError(f"Unknown row sense {sense!r}")
    rows.extend((unit(n, j, -1), Q(0)) for j in range(n))
    return Model(tuple(rows), tuple(map(Q, raw["objective"])), len(raw["rows"]),
                 raw["objective_reference"], Q(raw["infeasible_cap"]))


def dot(row, point):
    return sum((value * x for value, x in zip(row, point, strict=True) if value and x), Q(0))


def holds(point, inequalities, equalities=()):
    return (all(dot(row, point) <= rhs for row, rhs in inequalities)
            and all(dot(row, point) == rhs for row, rhs in equalities))


def row_scales(rows):
    scales = []
    for row, rhs in rows:
        magnitude = max(abs(rhs), max(map(abs, row)))
        if not magnitude:
            scales.append(Q(1))
            continue
        shift = magnitude.denominator.bit_length() - magnitude.numerator.bit_length()
        scale = Q(2) ** shift
        scales.append(scale if scale * magnitude <= 1 else scale / 2)
    return tuple(scales)


def distort(rows, spread, seed):
    if not spread:
        return rows
    exponents = [round(-spread + 2 * spread * i / (len(rows) - 1))
                 for i in range(len(rows))]
    Random(seed).shuffle(exponents)
    adjusted = []
    for (row, rhs), exponent in zip(rows, exponents, strict=True):
        factor = Q(10) ** exponent
        adjusted.append((tuple(q * factor for q in row), rhs * factor))
    return tuple(adjusted)
