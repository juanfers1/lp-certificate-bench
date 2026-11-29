"""Loan-book benchmark specification and solver-independent integer certificate check."""
import csv
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path


DATA = Path(__file__).parent / "data" / "credit.csv"
DATA_SHA = "5d9fd7a0ec440bae70fc75fcdf7ab31a27b5946038cb90d6b0bc089b69b4847f"
BUDGET = 25_000_000
GRADE_PERCENT = {"A": 100, "B": 50, "C": 30, "D": 15, "E": 5, "F": 1, "G": 1}
STATE_PERCENTS = (10, 5)
SOLVERS = ("highs-ds", "highs-ipm")
FORMAT = "lendingclub-concentration-v1"


@dataclass(frozen=True)
class Loan:
    state: str
    grade: str
    principal: int
    coupon: int


def read_loans():
    if sha256(DATA.read_bytes()).hexdigest() != DATA_SHA:
        raise ValueError("Loan data fingerprint differs.")
    with DATA.open(newline="", encoding="utf8") as src:
        return [Loan(r["state"], r["grade"], int(r["principal_usd"]), int(r["coupon_bp"]))
                for r in csv.DictReader(src)]


def limits(loans, percent):
    state_cap = BUDGET * Fraction(percent) // 100
    caps = {s: state_cap for s in sorted({loan.state for loan in loans})}
    caps.update({g: BUDGET * p // 100 for g, p in GRADE_PERCENT.items()})
    return caps


def check_credit_run(loans, run):
    pct = run["state_cap_percent"]
    if pct not in (*STATE_PERCENTS, 7.5) or run["solver"] not in SOLVERS:
        raise ValueError("Unrecognized credit benchmark configuration.")
    caps = limits(loans, pct)
    price = run["cap_prices_bp"]
    budget_price = run["budget_price_bp"]
    x = run["holdings_usd"]
    if (set(price) != set(caps) or type(budget_price) is not int
            or any(type(p) is not int or p < 0 for p in price.values())):
        raise ValueError("Invalid dual prices.")
    if len(x) != len(loans) or any(type(v) is not int for v in x) or sum(x) != BUDGET:
        raise ValueError("Invalid portfolio or budget.")
    exposure = dict.fromkeys(caps, 0)
    earned = 0
    upper = BUDGET * budget_price + sum(caps[k] * price[k] for k in caps)
    for loan, dollars in zip(loans, x, strict=True):
        if not 0 <= dollars <= loan.principal:
            raise ValueError("Position exceeds its bounds.")
        exposure[loan.state] += dollars
        exposure[loan.grade] += dollars
        earned += loan.coupon * dollars
        excess = loan.coupon - budget_price - price[loan.state] - price[loan.grade]
        upper += loan.principal * max(0, excess)
    if any(exposure[k] > caps[k] for k in caps):
        raise ValueError("Concentration limit exceeded.")
    if earned != upper or earned != run["coupon_bp_dollars"]:
        raise ValueError("Primal coupon and certified upper bound differ.")
    return earned


def verify_credit(report):
    if report["case_format"] != FORMAT or report["data_sha256"] != DATA_SHA:
        raise ValueError("Credit model identity differs.")
    loans = read_loans()
    expected = {(p, s) for p in STATE_PERCENTS for s in SOLVERS}
    for run in report["runs"]:
        key = (run["state_cap_percent"], run["solver"])
        if key not in expected:
            raise ValueError("Duplicate or unexpected credit trial.")
        expected.remove(key)
        check_credit_run(loans, run)
    if expected:
        raise ValueError("Missing credit trials.")
