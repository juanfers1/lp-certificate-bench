# Reproducing the November 24 rational LP construction

The experiments below distinguish end-to-end small LP certificates, two ways of observing the price search, and execution of upstream rational RAM code.

| Experiment | Executable evidence | Scope |
| --- | --- | --- |
| Exact small LP | Optimal primal and dual, a Farkas multiplier, or a feasible base point and a normalized improving ray | All-hypothesis and single-side finite markets, exact reciprocal scaling, support recovery and the formalization’s two-call reduction |
| Recursive price tree | Exact proposal, leaf return and oracle label for each completed query | Published four-slot pool, splits, tie payments, medians and horizons. Current explicit market supports one or two price coordinates |
| Upstream Lean price controller | Four oracle calls in 24 control transitions per LP, with independent checks | One coordinate after exact elimination, published clocks, bounded observation |
| Lean RAM | Complete equation solver and a proved 60-instruction optimizer entry prefix | Full optimizer export is a separate build target |

All source mappings refer to [OpenAI Math at commit 3344da5](https://github.com/openai/math/tree/3344da59991ed94f9ba711217b29c1d760badfa6). The Python reproductions use Python 3.10+ and the standard library. The upstream build targets also require Git and Elan. Run the following commands from this directory.

## All-hypothesis LP experiment

Run `python3 -S paper_market.py small_cap.json` for the manuscript’s preliminary market. This returns the optimum, the dual multipliers and the exact price-query count. The bounded interval example took 1,017 queries across eleven searches and 399,273 upstream elimination instructions. The same entry point runs the recursive market inside LP recovery with `--market recursive --queries 3` on `infeasible_one_row.json`. At the budget it exits with status 2 and reports the number of answered queries.

For each of the $2N$ signed slots, include every integer demand in $[-R,R]$ and the option to omit the slot. Excluding the empty hypothesis gives $(2R+2)^{2N}-1$ experts. Histories that agree up to a permutation and sign reversal of coordinates give identical wealth after that relabeling. Convexity allows averaging an optimal proposal over these symmetries. For a shared price and feedback, the maximum bid on each signed group determines the utility and the worst tie payoff. For a group of size $k$, the number of assignments with maximum digit $j$ is $(j+1)^k-j^k$, with absence at digit zero. The code preserves those multiplicities, splits groups when new observations distinguish them, and replays the history after each split. It minimizes the full weighted objective on half-integral prices using cumulative wealth sums. Clipping prices to $[-R,R]$ cannot increase any utility. The manuscript’s signed tie equations guarantee an optimum on this grid. The test suite independently enumerates all 255 hypotheses and all 25 grid points at every one of 29 rounds of a two-coordinate run.

This path uses an explicit calibration for rational data. Adjacent maximal minors bound the component ratios of every circuit on either side, by complementary minors for the orthogonal side. With $K=9/4$, a circuit entry of magnitude $u_i$ has the implicit demand $1+\lfloor\log_K(u_i/u_{\min})\rfloor$. At a maximum-surplus slot, scaling by $K^{-h p_i}$ makes its magnitude at least $1/K$ times the maximum. Half-integral prices give exact rational scales. The routine enumerates minors to bound $R$ and uses the manuscript’s box test and support recovery. The range here depends on the coefficients. The general online compression and the strong-polynomial operation bound do not carry over.

Run all checks with `python3 -S -m unittest discover -v`.

### Independent scalar accuracy check

Run `python3 -S reproduction/check_scalar_accuracy.py` from the repository root. A separate reference calculation intersects the scalar inequalities, detects empty or unbounded intervals, and reads the optimal value from the appropriate endpoint. All calculations use rational arithmetic. Each market run has a 2,000-query budget and a 50,000-entry limit on its explicit market tables.

| Input family | Runs | Exact agreement on original formulation | Recovered by an exact change of units |
| --- | ---: | ---: | ---: |
| One row, all triples of coefficients from −1, 0, 1 | 27 | 27 | 0 |
| Lower bound, upper bound and objective from −1, 0, 1 | 27 | 27 | 0 |
| Five representations of the upper bound x ≤ 1 | 5 | 3 | 2 |
| Upper bound one millionth below, at, or above the lower bound 1/3 | 3 | 2 | 1 |

The original runs returned 36 certified optima, 13 infeasibility certificates and 10 improving rays. The other three exceeded the entry limit. The three equivalent reruns completed under the same budgets. The script maps their primal solutions and dual multipliers back to the original units and verifies feasibility and equality of objectives there. The 62 runs are designed test cases, including repeated representations of the same LP.

With objective max x, the constraints x ≤ 1, 2x ≤ 2 and 10x ≤ 10 required 556, 580 and 798 price queries respectively. At scale 1,000, the preliminary market requested 2,085,136 menu cells. At scale 1,000,000, it requested 26,873,856. Dividing the rows by their positive common factor restored the 556-query run in both cases. For the thin feasible interval the known fixture units give x = 1/3 + t/1,000,000. The recovered objective is exactly 1,000,003/3,000,000. These measurements describe the preliminary solver with explicit calibration. The upstream Lean controller has a separate bounded trace below.

## Single-side LP experiment

```sh
python3 -S small_lp.py small_cap.json
python3 -S -m unittest -v test_reproduction
```

The example maximizes $x$ subject to $0\le x\le 1$. It takes two feasibility calls and eleven price searches (293 queries). The returned primal point is 1, the multipliers on the upper and lower bounds are $(1,0)$, and both objectives equal 1. The two witness-recovery calls execute 399,273 instructions of the upstream elimination program in total. The tests also cover infeasibility, unboundedness, fractional input, dependent columns and zero rows. Every completed optimization checks its answer against the original data with exact fractions.

### How the specialization works

1. Build the homogenized slack space $C$ with rows $(-A_{:j},0)$ and $(b,1)$. The final coordinate distinguishes primal feasibility from a Farkas certificate. Apply the two-call reduction from the Lean files `PrimalDual/Matrix.lean` and `PrimalDual/Basic.lean` to turn this into optimization.
2. Seek a single reciprocal diagonal under which each elementary vector has a magnitude ratio of at most three on its nonzero entries. For every independent set of $r-1$ columns of a rank-$r$ row basis, compute the absolute maximal minors $v_i$ obtained by completing it with each column $i$. Require $v_i D_i \le 3v_j D_j$ for every pair of completions. Multiplicative difference constraints give exact rational factors or detect an inconsistent cycle. Ratios of entries on a row-space circuit come from these exchanges by expansion of a determinant. Complementary minors give the reciprocal condition on the orthogonal side. This test uses the input coefficients and explicitly enumerates minors.
3. Each nonnegative circuit of the paired space lies wholly on one side. Give every nonempty subset of each side a unit-demand expert before observing any labels. There are $2(2^N-1)$ experts. At a query, multiply the positive diagonal by $4^{-p_i}$ and use its reciprocal on the negative side. Every maximum-surplus entry has magnitude at least one third of the largest scaled entry of its circuit. The preceding bound proves this without knowing the circuit.
4. Use the manuscript’s positive-slot box test with $H=2^{100N^2}$, $\epsilon=H^{-10}$ and visibility threshold $1/4$. Exact vertex enumeration covers the row space intersected with the box. In a basis normalized on pivot coordinates, the row coefficients equal those coordinates, so the coefficient limit is redundant. Choosing a largest-volume pivot minor also bounds all basis entries by one. The negative block can be zero in a positive-slot test.
5. Minimize the weighted market exactly. Clipping prices to $[-1,1]$ cannot increase any unit-demand expert’s utility. On each region with a fixed ordering of the coordinates all expert utilities are affine. An optimum therefore occurs at a signed corner of the cube. Subset sums evaluate all corners. Update with learning rate $1/2$, take the worst payoff at ties, and return the coordinatewise median after the least odd $T$ with $(3/2)^T>M^2$ for pool size $M$. This is the paper’s preliminary one-expert argument applied to a smaller pool containing every required circuit hypothesis.
6. On the indicated side, impose each possible zero coordinate in turn and repeat pricing. Recover the generator of the surviving line, normalize at the homogenizing coordinate, and use the upstream equation ROM for a primal solution. A certificate from the joint system gives a normalized improving ray exactly as in the Lean reduction.

Explicit support, vertex and minor enumeration are exponential. The implementation accepts at most eight homogenized coordinates **per feasibility call**, including the joint system. Static calibration may reject an instance with `Unsupported`. An unsupported instance and a RAM step timeout are distinct from a proof of infeasibility. The manuscript’s general online minor compression, restart protocol and strongly polynomial cost guarantee remain outside this specialization.

### Loan-portfolio experiment

From the repository root run `python3 -S credit_mix.py credit-mac.json` after the existing credit benchmark. It verifies the two HiGHS endpoint portfolios, then optimizes their blend using the small price solver. The feasible holdings are $h(w)=(1-w)h_5+w h_{10}$, $0\le w\le 1$. Coupon is affine in $w$. The starting relaxation contains all blends. A violated state cap supplies a valid bound for the next price solve. When its certified optimum passes all original constraints, it is optimal on this segment. Loan bounds, grade caps, state caps, total principal and coupon are checked in dollars or exact fractions.

On the pinned 10,000-loan OpenIntro input the 7.5% cap admitted $w=1/2$ and two states reached it. Annual gross coupon was exactly $3,124,593,091/800$ dollars ($3,905,741.36375). Across two relaxations, the default all-hypothesis market issued 2,034 queries (586 with `--market single-side`) and the upstream recovery ROM executed 798,546 instructions. HiGHS generated the endpoints. The price solver chose the blend, a single degree of freedom. Optimizing all 10,000 holdings independently at 7.5% is a different feasible set. The data fields describe issued loans and the limits are illustrative. [OpenIntro data](https://www.openintro.org/data/index.php?data=loans_full_schema)

## Published recursive price search

```sh
python3 -S recursive_prices.py --inequality 0 0 --queries 3
```

The command queries the slack space for $0x\le0$. Both signed coordinates participate in each query. Only the positive block is tested, as in the paper. The first three proposals and leaf returns were $(0,0)$, with labels $(-,+)$. For $N=2,R=1$, the original pool has 1,762,560 ordered experts, depth seven, 588,801 root probes and 524,289 probes at every other internal node. There are 12,229,058,279,939,939,736,995,253,331,221,424,962,561 scheduled leaf returns. The trace answers its last query and suspends at the following one. Use the reported query count to compare runs. A bounded trace does not establish a root price or LP answer.

The implementation combines identical menus with their exact multiplicities and enumerates intersections of option tie lines to obtain the lexicographically first minimum. The child’s wealth is measured in units of its investment, then converted back in the parent update. All comparisons, shares and payoffs are exact. This explicit implementation targets small $R$, and replaces the paper’s implicit expert-cell counts and ellipsoid market optimization. A label query is a box test. Calling every node an ellipsoid solve would conflate two operations. [Manuscript price search](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/preprints/Strongly-polynomial-linear-programming-November-24-2026/build/prices.tex)

## Upstream Lean price controller

From the repository root, run the following commands. On a Mac, install Elan with `brew install elan` if `lake` is missing. The first build fetches the pinned toolchain and dependencies.

```sh
sh reproduction/build.sh campaign 24 +
sh reproduction/build.sh campaign 24 -
```

Each run starts the published campaign with one price coordinate, demand bound one and anchor zero. The harness calls the upstream `Control.Driver.step` and supplies a fixed Boolean reply whenever the controller requests one. The reply emulates an external oracle for this experiment. The step budget counts calls to the controller and leaves every internal round and probe count at its published value.

| External reply on every query | Price at step 6 | Step 11 | Step 16 | Step 21 |
| --- | ---: | ---: | ---: | ---: |
| Positive | −3/2 | +3/2 | +3/2 | +3/2 |
| Negative | −3/2 | −3/2 | −3/2 | −3/2 |

Both observed runs ended at the budget with four replies and `campaign_complete=false`. The first price is identical because the controller has yet to receive a reply. The second price shows the upstream code taking a different path after that reply. Neither run produced a root decision or an LP certificate.

At dimension one, every tuple entry indexes the same unique vertex. The harness represents that tuple as a constant function to avoid repeated evaluation. Lean 4.34.1 checked `initialCursor_eq`, which proves the entire starting cursor equals the upstream initialization. The harness imports the transition function itself. [Shared cursor and driver loop](CampaignTraceCore.lean) · [Fixed-reply CLI](TraceCampaign.lean) · [Pinned upstream controller](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming/PriceGame/ControlCampaignDriver.lean)

### Constraint-derived controller replies

From the repository root, run the following command with Elan, Git and Python 3.10+ available.

```sh
sh reproduction/build.sh campaign-oracle
```

This experiment uses scalar feasibility LPs with a zero objective. Both require $2x=3$. The second equation is $4x=6$ in the feasible case and $4x=5$ in the infeasible case. Each equation is supplied as two opposite inequalities. In the first case $x=3/2$ satisfies all four rows. In the second case, adding twice the inequality $-2x\le-3$ to $4x\le5$ yields $0\le-1$.

**Reduction.** For $ax=b$, $cx=d$ and $a\ne0$, homogenize with an anchor $t$. Eliminating $x$ from $ax=bt$ and $cx=dt$ leaves $(ad-bc)t=0$. Its projection onto $t$ is the full line or the zero subspace. A price $p$ multiplies the anchor by $2^{-p}$. The designated coordinate must lie in the geometric label box $[1/4,1]$. A positive scale preserves both subspaces, so each input's label is invariant under price changes. The reduction is specific to this family of equality pairs.

**Lean execution.** On each request from the upstream `Control.Driver.step`, the callback computes the determinant predicate from the input coefficients and returns that bit to select the controller's successor. The Lean theorem `constraintLabel_spec` equates the executable predicate with existence of a witness in the priced box for every real price. The only possible orthogonal projectors are zero and identity. The theorem `scalar_label` checks that the upstream `Geometry.projectorLabel` gives the corresponding bit: its Frank–Wolfe iterate stays at the initial corner at every iteration. This lets the callback evaluate the exact label directly. The campaign retains its original probe and round counts.

**Independent verification.** The Python checker intersects the four original scalar inequalities using exact fractions. For each observed price it chooses a positive rational anchor and squares the priced coordinate to check the box bounds exactly, including at half-integral prices. It checks a witness against every homogenized row in the positive case. In the negative case the lower bound exceeds the upper bound, excluding a witness for every positive anchor. It checks query indices, transition numbers, and the terminal budget marker.

| Original equations | Step 6 | Step 11 | Step 16 | Step 21 |
| --- | --- | --- | --- | --- |
| $2x=3$, $4x=6$ | −3/2, true | +3/2, true | +3/2, true | +3/2, true |
| $2x=3$, $4x=5$ | −3/2, false | −3/2, false | −3/2, false | −3/2, false |

Each trace stops after 24 controller transitions. The status of the original LP follows independently from its rows. The experiment exercises the controller–oracle interface, with a one-coordinate reduction and a closed-form geometric label. The general LP preprocessing, multi-coordinate geometric labels and a completed campaign decision remain untested here. [Lean oracle and proofs](TraceConstraintOracle.lean) · [Independent checker](check_constraint_trace.py) · [Pinned geometric oracle](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming/Geometry/Oracle.lean)

## Verified optimizer entry

```sh
sh build.sh prefix
```

`DumpOptimizerPrefix.lean` proves by definitional equality that every `RAM.Call.withFirstCall` instantiation starts with the same 60 opcodes. It exports exactly the first six header assignments. The supplied prefix was generated with Lean 4.34.1 and matches the checked artifact byte for byte. With one row and one variable it executes 168 RAM steps, including the internal loops. The test appends a synthetic halt solely to observe the boundary and excludes that halt from the count. The next header assignment depends on the feasibility program and its clock. [Optimizer composition](https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Optimization/LinearProgramming/PrimalDual/FrameOptimizationCompose.lean)

## Run the verified equation solver

The repository includes `openai_elimination.jsonl`, exported from the upstream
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

The Lean formalization’s anchored campaign schedules `(N + bit_length(R) + 1)^300`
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
