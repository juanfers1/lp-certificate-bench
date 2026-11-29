"""Run and independently check OpenAI's exact rational LP bytecode."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from time import perf_counter


ARITY = {
    "const": 3, "copy": 2, "add": 3, "sub": 3, "mul": 3, "div": 3,
    "load": 2, "store": 2, "addrConst": 2, "addrCopy": 2, "incr": 2,
    "decr": 2, "addrLoad": 2, "addrStore": 2, "branchLT": 4,
    "branchAddrLT": 4, "jump": 1, "halt": 1,
}
ZERO = Fraction(0)


def read_program(path):
    program = []
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            op, *args = json.loads(line)
            if op not in ARITY or len(args) != ARITY[op]:
                raise ValueError(f"Invalid instruction at line {number}")
            addresses = args[:1] if op == "const" else args
            if any(type(a) is not int or a < 0 for a in addresses):
                raise ValueError(f"Invalid register or address at line {number}")
            if op == "const":
                args = [args[0], Fraction(int(args[1]), int(args[2]))]
            program.append((op, *args))
    if not program:
        raise ValueError("The ROM contains no instructions.")
    return program


def execute(program, dimensions, input_tape, limit):
    """Implement RAM.Basic's independent scalar and address banks."""
    data = dict(enumerate(input_tape))
    index = dict(enumerate(dimensions))

    def val(key):
        return data.get(key, ZERO)

    def addr(key):
        return index.get(key, 0)

    pc = 0
    for steps in range(1, limit + 1):
        if not 0 <= pc < len(program):
            raise RuntimeError(f"Invalid instruction address {pc} at step {steps}")
        instruction = program[pc]
        pc += 1
        match instruction:
            case ("const", d, q):
                data[d] = q
            case ("copy", d, a):
                data[d] = val(a)
            case ("add", d, a, b):
                data[d] = val(a) + val(b)
            case ("sub", d, a, b):
                data[d] = val(a) - val(b)
            case ("mul", d, a, b):
                data[d] = val(a) * val(b)
            case ("div", d, a, b):
                if not val(b):
                    raise ArithmeticError(f"Division by zero at instruction {pc - 1}")
                data[d] = val(a) / val(b)
            case ("load", d, a):
                data[d] = val(addr(a))
            case ("store", a, d):
                data[addr(a)] = val(d)
            case ("addrConst", d, n):
                index[d] = n
            case ("addrCopy", d, a):
                index[d] = addr(a)
            case ("incr", d, a):
                index[d] = addr(a) + 1
            case ("decr", d, a):
                index[d] = max(0, addr(a) - 1)
            case ("addrLoad", d, a):
                index[d] = addr(addr(a))
            case ("addrStore", a, d):
                index[addr(a)] = addr(d)
            case ("branchLT", a, b, yes, no):
                pc = yes if val(a) < val(b) else no
            case ("branchAddrLT", a, b, yes, no):
                pc = yes if addr(a) < addr(b) else no
            case ("jump", target):
                pc = target
            case ("halt", tag):
                return tag, data, index, steps
            case _:
                raise ValueError(f"Invalid opcode at instruction {pc - 1}")
    raise TimeoutError(f"Step limit reached ({limit:,} instructions, pc={pc}).")


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), ZERO)


def verified_result(A, b, c, tag, data):
    """Check each outcome using the algebraic conditions in Specification.lean."""
    m, n = len(b), len(c)
    columns = tuple(zip(*A, strict=True))

    def extract(start, size):
        return tuple(data.get(i, ZERO) for i in range(start, start + size))

    if tag == 0:
        y = extract(0, m)
        if all(v >= 0 for v in y) and all(dot(col, y) == 0 for col in columns) and dot(b, y) < 0:
            return {"status": "infeasible", "multipliers": y}
    elif tag in (1, 2):
        x = extract(0, n)
        if any(dot(row, x) > bound for row, bound in zip(A, b, strict=True)):
            raise ValueError("RAM returned an infeasible primal point.")
        if tag == 1:
            y = extract(n, m)
            objective = data.get(n + m, ZERO)
            if (all(v >= 0 for v in y)
                and tuple(dot(col, y) for col in columns) == c
                and dot(c, x) == objective == dot(b, y)):
                return {"status": "optimal", "point": x, "multipliers": y,
                        "objective": objective}
        else:
            ray = extract(n, n)
            if all(dot(row, ray) <= 0 for row in A) and dot(c, ray) == 1:
                return {"status": "unbounded", "point": x, "ray": ray}
    raise ValueError(f"Invalid optimization output with tag {tag}.")


def rational(value):
    if type(value) not in (str, int):
        raise ValueError("Use only integers and rational strings for LP entries.")
    return Fraction(value)


def optimize(program, problem, limit):
    A = tuple(tuple(map(rational, row)) for row in problem["A"])
    b, c = tuple(map(rational, problem["b"])), tuple(map(rational, problem["c"]))
    if not b or not c or len(A) != len(b) or any(len(row) != len(c) for row in A):
        raise ValueError("Require at least one variable and constraint with matching dimensions.")
    tape = [v for row in A for v in row] + list(b) + list(c)
    start = perf_counter()
    tag, data, _, steps = execute(program, [len(b), len(c)], tape, limit)
    elapsed = perf_counter() - start
    result = verified_result(A, b, c, tag, data)
    return {**result, "instructions": steps, "seconds": elapsed}


def eliminate(program, problem, limit):
    """Run the published witness-recovery equations subroutine."""
    A = tuple(tuple(map(rational, row)) for row in problem["A"])
    b = tuple(map(rational, problem["b"]))
    if not A or not A[0] or len(A) != len(b) or any(len(row) != len(A[0]) for row in A):
        raise ValueError("Require a nonempty matrix and a matching right-hand side.")
    n = len(A[0])
    columns = tuple(zip(*A, strict=True))
    # The upstream module expects the right-hand side followed by the columns.
    tape = [q for column in (b, *columns) for q in column]
    tag, data, index, steps = execute(program, [n + 1, len(A)], tape, limit)
    if tag != 0:
        raise ValueError(f"Invalid elimination output tag {tag}.")
    if data.get(index[62], ZERO):
        return {"status": "inconsistent", "instructions": steps}
    point = tuple(data.get(index[63] + j, ZERO) for j in range(1, n + 1))
    if tuple(dot(row, point) for row in A) != b:
        raise ValueError("Elimination output does not solve the original equations.")
    return {"status": "solution", "point": point, "instructions": steps}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("instance", type=Path, help="JSON with keys A, b and c")
    parser.add_argument("--elimination", action="store_true",
                        help="run the equations ROM with JSON keys A and b")
    parser.add_argument("--max-steps", type=int, default=1_000_000)
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    program = read_program(args.rom)
    problem = json.loads(args.instance.read_text(encoding="utf-8"))
    run = eliminate if args.elimination else optimize
    print(json.dumps(run(program, problem, args.max_steps), default=str))


if __name__ == "__main__":
    main()
