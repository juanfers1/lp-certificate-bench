# Reproducing strongly polynomial linear programming

The [paper reproduction](reproduction/README.md) tracks executable parts of OpenAI’s November 24, 2026 rational LP construction. It includes an exact small-instance LP solver, a bounded trace of the recursive price search, and a Lean exporter for the rational RAM construction.

The [application benchmarks](docs/study.md) use HiGHS on public data. The four reported Mac credit-portfolio trials ran dual simplex and interior point. The full OpenAI optimizer has no reported credit-portfolio timing.

Read the [research report](docs/study.md) for the formulation, certificate proof, experimental design, Mac and Linux measurements, limitations, and references.

## Run the paper reproduction

From the repository root, with Python 3.10 or later:

```sh
python3 -S reproduction/paper_market.py reproduction/small_cap.json
python3 -S reproduction/recursive_prices.py --inequality 0 0 --queries 3
(cd reproduction && python3 -S -m unittest discover -v)
```

The first command completes optimization with the manuscript’s preliminary one-expert-per-hypothesis market. The second runs the manuscript’s recursive market with its published probe counts and stops after three real label queries. The [reproduction notes](reproduction/README.md) identify every algorithm substitution and give the exact scope of the Lean build.

To run OpenAI’s own Lean price controller, use `sh reproduction/build.sh campaign 24 +` from the repository root with Git, Python and Lean’s Elan toolchain manager on your path. Repeat with `24 -` to see where the oracle reply changes the next price. The [verified one-coordinate traces](reproduction/README.md#upstream-lean-price-controller) give the expected results.

To test constraint-derived replies, run `sh reproduction/build.sh campaign-oracle`. The Lean controller queries a geometric oracle for two scalar LPs. A separate Python check verifies every reply against the four original inequalities. [Inputs, reduction and expected traces](reproduction/README.md#constraint-derived-controller-replies)

The credit application below can also be tested with the small-instance solver. Run `python3 -S credit_mix.py credit-mac.json` from this directory with your verified benchmark report and prepared data. This optimizes one mixing weight between the 5% and 10% portfolios under a 7.5% state limit. It checks the resulting holdings across the entire loan book.

## Reproduce from a fresh checkout

Run these commands from the directory containing this README. On Apple Silicon use a native Python 3.12 interpreter. If needed, install it with `brew install python@3.12`.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -fL https://www.openintro.org/data/csv/loans_full_schema.csv -o /tmp/loans_full_schema.csv
python data/prepare_credit.py /tmp/loans_full_schema.csv
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python credit_benchmark.py --output credit-local.json
python -S verify_results.py credit-local.json
python -S -m unittest discover -v
```

To verify the bundled results without installing dependencies, run `python3.12 -S verify_results.py results/*.json`.

| Files | Purpose |
| --- | --- |
| `credit_benchmark.py`, `credit_model.py` | Sparse portfolio construction, solver runs and exact upper-bound certificate |
| `benchmark.py`, `models.py`, `exact.py` | Feasibility experiments, row transformations and rational recovery |
| `verify_results.py`, `test_*.py` | Standalone report verification and regression tests |
| `data/`, `results/` | Inputs, extraction details, and Linux reports with witnesses |

## Sparse credit portfolio

OpenIntro supplies 10,000 issued LendingClub loans totaling $163,619,225 of
original principal. This experiment asks how much running coupon a hypothetical
$25 million portfolio can earn under two geographic concentration limits.
Each decision variable is the dollar amount held in one loan, from zero up to
its issued principal. The model permits fractional participation at par.

The budget is fully invested. Each state can account for at most 10% of the
budget in one run and 5% in the other. Maximum shares for grades A through G
are 100%, 50%, 30%, 15%, 5%, 1%, and 1%, respectively. These are illustrative
portfolio policies. The principal, rate, grade, and state come from the source.
Annualized gross coupon equals the sum of each holding times its contractual
rate, assuming a constant balance. It excludes amortization, defaults,
prepayments, fees, and funding costs.

The solver receives a sparse matrix with 58 rows, 10,000 columns and 30,000
nonzeros. Each holding appears once in the budget, once in a state row, and
once in a grade row. Individual position limits are native variable bounds.
Dual simplex and interior point solve both policies. At 10% the verified
weighted-average coupon was 15.67435182%, falling to 15.57157909% at 5%.

After installing the requirements below, run the credit case with

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python credit_benchmark.py --output credit-mac.json
python -S verify_results.py credit-mac.json
```

The report stores holdings, constraint prices, wall time inside the solver
call, iterations and peak process memory. Each solve runs in a fresh worker.
Memory includes the Python interpreter, imports, model, solver, and proof check.
Each credit run writes loan-level holdings and dual prices locally. Verify the generated
report with `python -S verify_results.py credit-local.json`. The verifier checks every
holding and exposure, then uses the cap and budget prices to bound the best
attainable coupon. For each loan it adds any positive coupon left after those
prices, multiplied by its full principal, to the upper bound. Equality with
the portfolio coupon proves optimality using integer arithmetic in basis-point
dollars. Multiple portfolios can attain the same coupon. This case measures
HiGHS. The two smaller cases below also exercise the experimental probes.

## Feasibility probe cases

| Case | Decision variables | Source rows | Verified minimum |
| --- | ---: | ---: | ---: |
| Stigler diet | 77 | 9 | 0.10866227820675683 historical dollars per day |
| STOCFOR1 forest planning | 111 | 117 | −41,131.9762194364 in the published objective units |

The Stigler model uses historical food prices and nutritional data. STOCFOR1
uses a published forestry planning matrix with harvest, regeneration, yield,
and flow rows. See [data provenance](data/README.md). Each model has an
original instance and a deliberately infeasible variant with one tighter
objective ceiling. The comparison uses positive, exact rational row scalings,
which preserve the feasible set. Source equalities become pairs of inequalities
and nonnegativity bounds become explicit rows.

## Run locally

Use an arm64 Python 3.10+ on Apple Silicon. The included matrices are small
enough to run on a laptop.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmark.py --repeats 3 --output mac.json
python verify_results.py mac.json
```

`--spread k` distributes row multipliers from $10^{-k}$ to $10^k$.
Each repeat permutes the exponents using a deterministic seed. At spread zero
every repeat uses the identical matrix, so three repeats count as one distinct
input per case and variant.
`--solver highs-ipm` selects the interior-point backend. The report records
the platform, Python and package versions, status codes, elapsed time, LP call count, and
rational witnesses. The timed interval includes candidate recovery and
verification. The original objective checks run outside the timed trials.

## Methods

| Method | Feasibility test |
| --- | --- |
| `native` | HiGHS on the given rows, using its normal internal scaling. Try a Farkas system if the primal search yields no exact witness. |
| `balanced-native` | Same approach after explicit power-of-two row normalization. |
| `unit-price` | Fixed-price reciprocal-box test with unit row scales. |
| `row-balanced` | Same fixed-price test using the power-of-two row scales. |

For an LP $Ax\le b$, the positive-side probe searches for a point with
$0\le s_i(b_i-a_i^Tx)\le2s_t$. The negative-side probe seeks Farkas
multipliers satisfying $A^Ty=0, -b^Ty=1, 0\le y_i\le2s_i/s_t$.
The extra bounds encode whether a witness can make the homogenizing coordinate
visible at the selected reciprocal scale. HiGHS proposes candidates, and
rational arithmetic checks the recovered witness against all original rows
and the probe bounds. `unknown` means the experiment recovered no certificate
at that setting.

The probes implement the idealized exact-geometry visibility test with a
floating candidate generator. The published algorithm's adaptive price search
and calibration are outside this benchmark. The row-balancing rule is a
baseline heuristic. [Paper and Lean formalization](https://github.com/openai/math/tree/main/preprints/Strongly-polynomial-linear-programming-November-24-2026)

## Included Linux results

The original objectives matched the reference values and primal and dual
witnesses agreed in exact arithmetic. Each version 2 JSON report includes both
optimality witnesses, the SHA-256 of each model file, and its trial plan. The
standalone verifier checks each minimum through primal feasibility, dual
feasibility and equality of their objectives. It also checks the objective cap
and rejects missing, duplicate, or unexpected trials. Python 3.10+ can verify
the bundled reports without installing solver dependencies. Older reports
support trial-witness verification only. These counts are exact feasibility or
infeasibility certificates across 12 trials per method at each spread
(two LPs, two variants, three seeds).

| Spread | Native | Explicit row normalization | Unit-price probe | Row-balanced probe |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 12 | 12 | 6 | 3 |
| 4 | 12 | 12 | 3 | 3 |
| 8 | 11 | 12 | 3 | 3 |
| 12 | 3 | 12 | 0 | 3 |

On STOCFOR1 at spread 12, the row-balanced probe abstained at the default
anchor. On the first seed, anchor power $+8$ exposed a feasible witness on
the original model, and anchor power $-12$ exposed a Farkas certificate on
the capped variant. Those are separate single-seed runs and the powers were
chosen after inspecting the default results. Explicit row normalization
already recovered both signs in this experiment.

```sh
python -S verify_results.py results/*.json
python -S -m unittest -v test_verifier
python benchmark.py --spread 0 12 --anchor-power 8 --output anchor-plus-8.json
python benchmark.py --spread 0 12 --anchor-power -12 --output anchor-minus-12.json
```
