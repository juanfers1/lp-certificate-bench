# OpenAI exact rational LP runner

This project attempts to export the fixed rational RAM program carried by the
optimization theorem in OpenAI's November 24, 2026 formalization. The runner
interprets the resulting instructions with exact fractions and independently
checks every reported LP certificate.

- [Upstream proof source at the pinned revision](https://github.com/openai/math/tree/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming)
- [Upstream formalization scope](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/docs/380.md)

## Run the verified equation solver

The archive includes `openai_elimination.jsonl`, exported from the upstream
`Elimination.uniformSolveProgram` at the pinned revision. This is the
1,078-instruction equation-solving subroutine used during witness recovery.
Run it with Python 3.10 or later.

```sh
python3 solve.py openai_elimination.jsonl equations.json --elimination
```

The included example returned `(1, 1/2)` in 52,096 rational RAM steps.
The same ROM passed separate underdetermined and inconsistent examples and
48 generated rational equation cases with known consistency. The bytecode derives from OpenAI's Apache-2.0 source.
See `UPSTREAM-LICENSE`.

## Setup

Use Python 3.10 or later, Git, and Lean 4.34.1 with Lake. From a shell with
Elan and its shims available, install the pinned toolchain with
`elan toolchain install leanprover/lean4:v4.34.1`. On Apple Silicon, use a
native arm64 toolchain. Lake needs network access for the pinned source and
dependencies. The first full build can take substantial time and disk space.

```sh
sh build.sh smoke
sh build.sh elimination
python3 solve.py .build/elimination.jsonl equations.json --elimination
```

The smoke mode uses a small custom program to exercise every opcode against
the upstream Lean interpreter. The elimination mode exports the upstream
equation solver used in LP witness recovery. The example solves
(2x+y=5/2, x-y=1/2), giving ((x,y)=(1,1/2)).

## Full optimizer export

```sh
sh build.sh optimizer
python3 check_optimizer.py .build/openai-lp.jsonl --max-steps 1000000
```

The optimizer export is experimental. It must finish and produce the final
`openai-lp.jsonl` before an end-to-end test can run. A `.partial` file records
an interrupted or unsuccessful export. The program witness is taken from
the upstream theorem. The exporter fails if a required proof term cannot be
reduced to a concrete value. The interpreter stops at the instruction budget
and reports the program counter on timeout.

### Runtime of the published search

The published price-search campaign schedules `(N + bit_length(R) + 1)^300`
rounds, where `N` is its dimension and `R` is its positive range parameter.
The controller returns its majority decision when the remaining count reaches
zero. Even `N=R=1` gives approximately `1.37e143` rounds. The step cap makes a
bounded execution trace possible on ordinary hardware. A completed campaign
at the published horizon is beyond practical benchmarking.

- [Campaign horizon](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming/PriceGame/CampaignRounds.lean)
- [Campaign controller](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming/PriceGame/ControlCampaign.lean)

### Solver inputs and timing

The optimizer accepts JSON `A`, `b`, and `c` for maximizing `cᵀx` subject
to `Ax ≤ b`, with unrestricted real decision variables and rational input
data. Supply integers or rational strings such as `"2/3"`. The bundled
Klee–Minty instance has exact optimum `125` at `(0, 0, 125)`.

The exact evaluator uses ordinary Python `Fraction` values and sparse
register dictionaries. Timing includes interpreter overhead and excludes ROM
loading and certificate verification. The executed instruction count is
useful for comparisons within this interpreter.
