# Exact certificates for linear programs on public application data

## Abstract

We study two questions. How much contractual coupon does a hypothetical credit portfolio forgo when its state exposure limit tightens? How often can a floating-point solver recover an exactly verifiable witness when an equivalent LP is written with very different row magnitudes? On 10,000 issued loans, reducing the state cap from 10% to 5% lowers the maximum annualized gross coupon by 10.277273 basis points. Two HiGHS methods attain each optimum. On diet and forestry instances at the largest row spread, explicit row normalization recovers certificates in 12 of 12 trials, compared with 3 of 12 using the solver's native scaling alone. Exact arithmetic establishes the objective values and verifies each reported witness. Runtime measurements describe individual runs.

## 1. Data and experimental units

| Model | Input | Experimental unit | Primary outcome |
| --- | --- | --- | --- |
| Credit portfolio | OpenIntro sample of 10,000 issued LendingClub loans | One solver and one portfolio policy | Maximum gross coupon |
| Stigler diet | Historical nutrient quantities per dollar for 77 foods, nine nutrient requirements | One system, row scaling, and method | Recovery of an exact certificate |
| STOCFOR1 | Netlib forestry model with 111 activities and 117 source rows | Same as diet | Recovery of an exact certificate |

The credit extract preserves loan order and contains four fields: issued principal, contractual rate, state and platform grade. Total available principal is $163,619,225. The population consists of originated loans. Using this sample to estimate approval rates would require additional application data. Model sources, input hashes and extraction instructions appear in [data provenance](../data/README.md).

## 2. Portfolio problem

Let $x_i$ denote dollars held in loan $i$, $u_i$ its issued principal, and $c_i$ its contractual rate in integer basis points. The portfolio buys fractional participations at par. Set budget $B$ to USD 25 million. The incidence matrix $A$ has one row per observed state and per grade, and one entry in each of those two groups per loan. The vector $h$ contains each group's dollar ceiling.

$$
\max_x c^\top x \quad
\text{subject to } \mathbf{1}^\top x=B,\quad Ax\le h,\quad 0\le x\le u.
$$

Grade caps A through G equal 100%, 50%, 30%, 15%, 5%, 1%, and 1% of budget. Every state cap equals either 10% or 5% in a given scenario. These policy choices are illustrative. Including the budget gives a 58-by-10,000 matrix with 30,000 nonzeros. The solver handles individual position limits as variable bounds. Dividing the objective by 10,000 converts basis-point dollars to dollars of annualized coupon on a constant outstanding balance.

### Exact optimality check

For any nonnegative vector of cap prices $y$ and unrestricted budget price $p$, every feasible portfolio satisfies

$$
c^\top x \le Bp+h^\top y+\sum_i u_i\max(0,c_i-p-(A^\top y)_i).
$$

To see this, decompose each coupon into the budget price, the applicable group prices and the residual. Full investment gives the first term. Nonnegative prices and exposure ceilings bound the second. A positive residual contributes at most its value times issued principal. A nonpositive residual contributes at most zero. The verifier checks every holding, the budget, every cap, and equality with this upper bound. Integer-dollar holdings and integer-basis-point prices recovered from both solvers suffice here to certify the continuous LP optimum.

## 3. Portfolio results

| State limit | Weighted coupon | Gross coupon, USD/year | Binding state limits in the saved Linux dual-simplex solution |
| --- | ---: | ---: | --- |
| 10% | 15.67435182% | 3,918,587.9550 | CA, NY |
| 5% | 15.57157909% | 3,892,894.7725 | CA, FL, IL, NY, OH, TX |

The difference is USD 25,693.1825 per year. The LP isolates the contractual coupon cost of this geographic limit while holding grade policy and budget fixed. Expected credit loss, funding costs, amortization, prepayment and correlated defaults would require additional inputs to quantify a net return or the risk reduction.

| State limit | HiGHS method | Linux time (ms) | Linux peak (MiB) | M5 Max time (ms) | M5 Max peak (MiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| 10% | Dual simplex | 57 | 71.6 | 24 | 90.2 |
| 10% | Interior point | 62 | 72.6 | 17 | 84.0 |
| 5% | Dual simplex | 32 | 71.3 | 16 | 83.1 |
| 5% | Interior point | 38 | 72.6 | 19 | 84.2 |

Each configuration used a fresh worker. Time covers the SciPy solver call including its interface overhead. Peak resident memory covers the worker through the exact check. The Linux certificate file records Python 3.12.14 and SciPy 1.17.0. The MacBook Pro M5 Max with 64 GB used Python 3.12.16, SciPy 1.18.1, and NumPy 2.5.5. The Mac figures are transcribed from terminal output, including a successful four-trial verification. The credit runner generates machine-readable holdings and optimality witnesses locally for each run. Different software versions and one timing per configuration preclude a controlled hardware or solver ranking. [Credit benchmark runner](../credit_benchmark.py)

## 4. Feasibility under row scaling

We convert source equalities into paired inequalities and append nonnegativity bounds, yielding 86 rows for Stigler and 291 for STOCFOR1. Each model also has an infeasible variant with one objective ceiling below its certified minimum. The ceilings are 35/365 historical dollars per day and −42,000 forestry objective units. For spread $k$, the runner distributes powers of ten from $10^{-k}$ to $10^k$ over rows and permutes the assignment with a recorded seed. Positive row scaling preserves the feasible set.

A feasible witness obeys $Ax\le b$. An infeasibility witness obeys $y\ge0$, $A^\top y=0$ and $b^\top y=-1$. Indeed, multiplying any feasible system by such a vector would give $0\le-1$. HiGHS supplies floating-point candidates. The recovery routine first tries bounded-denominator rational approximations. If necessary it infers tight rows at three relative tolerances and solves those equations over the rationals. Every accepted witness passes all original equations or inequalities exactly. Failure to recover one is recorded as unknown.

We compare native HiGHS, HiGHS with explicit dyadic row normalization, and two fixed-price probes inspired by the reciprocal geometry of the strongly polynomial LP preprint. A positive probe additionally requires $s_i(b_i-a_i^\top x)\le 2s_t$. A negative probe additionally requires $y_i\le 2s_i/s_t$. Unit-price sets every $s_i=1$. The row-balanced probe rescales each nonzero augmented row so its largest absolute entry lies in $(1/2,1]$. The default homogenizing scale is $s_t=1$. This experiment measures fixed-price visibility with a floating candidate generator. The full adaptive price search, calibration and its strongly polynomial guarantee lie outside the implementation. [Pinned preprint](https://github.com/openai/math/tree/3344da59991ed94f9ba711217b29c1d760badfa6/preprints/Strongly-polynomial-linear-programming-November-24-2026)

| Spread | Native | Normalized | Unit-price | Row-balanced probe |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 12 | 12 | 6 | 3 |
| 4 | 12 | 12 | 3 | 3 |
| 8 | 11 | 12 | 3 | 3 |
| 12 | 3 | 12 | 0 | 3 |

Entries count exact certificates out of 12 trials per cell. The design crosses two models, two variants and three seeds starting at 20261128. At spread zero, repeats reuse identical matrices. Across all 192 trials, 110 yielded certificates. Two exploratory runs changed the anchor to powers +8 and −12 at spreads 0 and 12 using the first seed. Each recovered 19 certificates in 32 trials. At spread 12, the positive power exposed a feasible forestry witness and the negative power exposed a certificate for its infeasible variant. We selected these anchors after inspecting the default results. Two source models and three deterministic permutations support a case study, with limited evidence for generalization. [Default report](../results/default.json) · [Positive anchor](../results/anchor-plus-8.json) · [Negative anchor](../results/anchor-minus-12.json)

## Portfolio blending under an intermediate limit

A separate reproduction experiment fixes the two verified dual-simplex endpoint portfolios and solves for their blend under a 7.5% state cap. The full portfolio has 10,000 holdings and the blend has one free decision. The preliminary all-hypothesis market returns weight $1/2$ on each endpoint, for exact annual coupon $3,124,593,091/800$ dollars. Two states bind. Two successive exact LP relaxations used 2,034 price queries and 798,546 upstream witness-recovery instructions. The final portfolio passes every position, budget and exposure check. The unrestricted 7.5% control earned $3,915,952.8375 per year, an additional $10,211.47375. HiGHS supplied the 10,000 independent holdings and dual multipliers for this control. The exact verifier checked primal feasibility and equality with the dual upper bound. Reproduce both results with `python3 credit_mix.py credit-mac.json --compare-full` in the benchmark environment. The original Mac timing table measures HiGHS. [Algorithm, calibration and reproduction commands](../reproduction/README.md)

## 5. Reproduction and references

The [repository README](../README.md) gives the commands to reproduce each experiment and check the archived certificates offline. Exact objective agreement permits different optimal holdings, bases and run times.

- OpenIntro. *Loan data from Lending Club*. [Dataset and variable dictionary](https://www.openintro.org/data/index.php?data=loans_full_schema)
- Google OR-Tools. *The Stigler Diet Problem*. [Model and source](https://developers.google.com/optimization/lp/stigler_diet)
- Netlib. *Linear Programming Test Problems*. [Model collection](https://netlib.org/lp/data/)
- HiGHS. *Linear optimization software*. [Solver project](https://highs.dev/)
- OpenAI. *Strongly polynomial linear programming*. November 24, 2026. [Manuscript and source revision](https://github.com/openai/math/tree/3344da59991ed94f9ba711217b29c1d760badfa6/preprints/Strongly-polynomial-linear-programming-November-24-2026)
