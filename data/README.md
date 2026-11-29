# Data provenance

The JSON rows preserve the input decimal text. Each row stores its source name,
sense, right-hand side, and nonzero column entries. $x\ge0$ is implicit in
both source models and added to the experiment by the loader. The
`infeasible_cap` fields are experiment settings.

- **Stigler diet.** Nutrient coefficients and minimums extracted from the
  Google OR-Tools v9.15 Python sample. Its commodity variables are spending in
  historical dollars per day. The coefficients are nutrient quantities per
  dollar. The sample copyright is Google LLC under Apache-2.0. The included
  license covers the adapted sample data. [Model description](https://developers.google.com/optimization/lp/stigler_diet) · [Pinned sample](https://github.com/google/or-tools/blob/v9.15/ortools/linear_solver/samples/stigler_diet.py)
- **STOCFOR1.** Gassmann's forest planning instance from Netlib, transcribed
  from the COIN-OR uncompressed-format mirror's gzipped MPS. The source omits
  a BOUNDS section, so the MPS nonnegative default applies. The dataset
  preserves all 117 constraint rows and 111 activity columns. [Netlib collection](https://netlib.org/lp/data/) · [Pinned MPS](https://github.com/coin-or-tools/Data-Netlib/blob/f1cc423067407d55d579c9c35fb01edf860dbc24/stocfor1.mps.gz) · [Forest planning documentation](https://www4.uwsp.edu/math/afelt/slptestset/doc.pdf)

Source SHA-256 hashes

| Input | SHA-256 |
| --- | --- |
| `stigler_diet.py` | `5642bb88e068a82168f170f98dfb39f7897f34faa49c26ce5afb61b5440d2cd1` |
| `stocfor1.mps.gz` | `9a2c578541c2bc4030455f6954b75a8ae9b0a2debb4720290afd30f65ea986e2` |

## LendingClub issued loans

The sparse credit benchmark uses four fields from OpenIntro's 10,000-row
LendingClub sample. The CSV preserves source row order, issued principal in
whole US dollars, the state, and the platform grade. It converts the annual
coupon from percent to integer basis points. The local extract contains four model fields. The concentration policies and budget are benchmark assumptions.
[Source and dictionary](https://www.openintro.org/data/index.php?data=loans_full_schema)

To generate the extract locally from the benchmark directory, run

```sh
curl -fL https://www.openintro.org/data/csv/loans_full_schema.csv -o /tmp/loans_full_schema.csv
python data/prepare_credit.py /tmp/loans_full_schema.csv
```

The extraction script checks the source SHA-256 before converting it. The
verifier checks the extract SHA-256 before checking any report.
