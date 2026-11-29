"""Exercise the original optimizer ROM on four small, exactly checkable LPs."""
from argparse import ArgumentParser
import json
from pathlib import Path

from solve import optimize, read_program


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--max-steps", type=int, default=1_000_000)
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    program = read_program(args.rom)
    klee = Path(__file__).with_name("kleeminty3.json")
    cases = (
        ("finite_rational", {"A": [[1], [-1]], "b": ["2/3", 1], "c": [1]}, "optimal", "2/3"),
        ("infeasible", {"A": [[1], [-1]], "b": [0, -1], "c": [1]}, "infeasible", None),
        ("unbounded", {"A": [[-1]], "b": [0], "c": [1]}, "unbounded", None),
        ("klee_minty_3", json.loads(klee.read_text(encoding="utf-8")), "optimal", "125"),
    )
    failed = False
    for name, instance, status, objective in cases:
        try:
            outcome = optimize(program, instance, args.max_steps)
            if outcome["status"] != status or (objective is not None and
                                                 str(outcome["objective"]) != objective):
                raise ValueError(f"Expected {status} with objective {objective}, got {outcome}")
            print(json.dumps({"case": name, **outcome}, default=str), flush=True)
        except (TimeoutError, ValueError, RuntimeError, ArithmeticError) as exc:
            failed = True
            print(json.dumps({"case": name, "error": str(exc)}), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
