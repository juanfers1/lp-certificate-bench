"""Recover and verify rational witnesses from floating-point solver candidates."""
from fractions import Fraction as Q
from itertools import chain

import numpy as np
from sympy import QQ
from sympy.polys.matrices import DomainMatrix

from models import holds


def solve_affine(equations, guess):
    """Solve active equations exactly, keeping the guessed free coordinates."""
    if not equations:
        return guess
    n = len(guess)
    data = {}
    for i, (row, rhs) in enumerate(equations):
        terms = {j: QQ(q.numerator, q.denominator)
                 for j, q in enumerate(chain(row, (rhs,))) if q}
        if terms:
            data[i] = terms
    matrix = DomainMatrix(data, (len(equations), n + 1), QQ)
    reduced, pivots = matrix.rref()
    if n in pivots:
        return None
    values = list(guess)
    coefficients = reduced.rep
    for i, j in enumerate(pivots):
        terms = coefficients[i]
        constant = terms.get(n, QQ.zero)
        result = Q(int(constant.numerator), int(constant.denominator))
        for k, value in terms.items():
            if k != j and k != n and values[k]:
                result -= Q(int(value.numerator), int(value.denominator)) * values[k]
        values[j] = result
    return tuple(values)


def recover(candidate, inequalities, equalities=()):
    """Return a witness only after exact verification of the whole system."""
    if candidate is None or not np.isfinite(candidate).all():
        return None
    # The candidate only proposes a support/active set. Neither tolerances nor
    # rounding enter the final certificate check.
    guess = tuple(Q(float(x)).limit_denominator(10**8) for x in candidate)
    if holds(guess, inequalities, equalities):
        return guess
    lhs_error = []
    for row, rhs in inequalities:
        terms = [float(q) * x for q, x in zip(row, candidate, strict=True) if q]
        lhs_error.append(abs(sum(terms) - float(rhs)) /
                         max(1e-300, abs(float(rhs)), sum(map(abs, terms))))
    for threshold in (1e-11, 1e-8, 1e-6):
        active = list(equalities) + [pair for pair, error in zip(inequalities, lhs_error, strict=True)
                                    if error <= threshold]
        point = solve_affine(active, guess)
        if point is not None and holds(point, inequalities, equalities):
            return point
    return None
