#!/bin/sh
set -eu
kit=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mode=${1:-optimizer}
work=${LP_BUILD_DIR:-"$kit/.build"}
case "$mode" in
    smoke) target=OAI.Optimization.LinearProgramming.RAM.Basic ;;
    campaign|campaign-oracle) target=OAI.Optimization.LinearProgramming.PriceGame.ControlCampaignDriver ;;
    prefix) target=OAI.Optimization.LinearProgramming.RAM.FrameFirstCall ;;
    elimination) target=OAI.Optimization.LinearProgramming.Elimination.UniformSolve ;;
    optimizer) target=OAI.Optimization.LinearProgramming.Optimization ;;
    *) echo 'Usage: sh build.sh [smoke|prefix|elimination|optimizer|campaign-oracle|campaign [steps +|-]]' >&2; exit 2 ;;
esac

python3 "$kit/prepare.py" "$work" --mode "$mode"
work=$(CDPATH= cd -- "$work" && pwd)
cd "$work/lean"
MATHLIB_NO_CACHE_ON_UPDATE=1 lake update
patch="$work/lean/patches/HexBareiss-lean4341.patch"
if [ -d .lake/packages/HexBareiss ] && [ -f "$patch" ] &&
   ! git -C .lake/packages/HexBareiss apply --reverse --check "$patch"; then
    git -C .lake/packages/HexBareiss apply "$patch"
fi
xargs lake exe cache get < "$work/mathlib-modules.txt"
if [ "$mode" = campaign ] || [ "$mode" = campaign-oracle ]; then
    lake build "+$target" +OAI.Optimization.LinearProgramming.PriceGame.CampaignRounds
    export LEAN_PATH="$work"
    lake env lean --root="$kit" -o "$work/CampaignTraceCore.olean" "$kit/CampaignTraceCore.lean"
    if [ "$mode" = campaign-oracle ]; then
        lake build +OAI.Optimization.LinearProgramming.Geometry.Oracle
        exec python3 "$kit/check_constraint_trace.py" lake env lean --root="$kit" --run "$kit/TraceConstraintOracle.lean"
    fi
    shift
    exec lake env lean --root="$kit" --run "$kit/TraceCampaign.lean" "$@"
fi
lake build "+$target"

export LEAN_PATH="$work"
lake env lean --root="$kit" -o "$work/ExtractWitness.olean" "$kit/ExtractWitness.lean"
lake env lean --root="$kit" -o "$work/ExportROM.olean" "$kit/ExportROM.lean"
case "$mode" in
    smoke)
        export OPENAI_LP_ROM="$work/smoke.jsonl"
        lake env lean --root="$kit" -o "$work/SmokeProgram.olean" "$kit/SmokeProgram.lean"
        lake env lean --root="$kit" "$kit/Smoke.lean"
        PYTHONPATH="$kit" python3 - "$OPENAI_LP_ROM" <<'PY'
from pathlib import Path
import sys
from solve import execute, read_program
tag, data, index, steps = execute(read_program(Path(sys.argv[1])), [], [], 50)
assert (tag, data[6], index[6], steps) == (42, -3, 3, 18)
print("Python matched upstream Lean on all 18 instruction kinds.")
PY
        ;;
    prefix)
        export OPENAI_LP_ROM="$work/optimizer_prefix.jsonl"
        lake env lean --root="$kit" "$kit/DumpOptimizerPrefix.lean"
        cmp "$kit/optimizer_prefix.jsonl" "$OPENAI_LP_ROM"
        ;;
    elimination)
        export OPENAI_LP_ROM="$work/elimination.jsonl"
        lake env lean --root="$kit" "$kit/DumpElimination.lean"
        ;;
    optimizer)
        export OPENAI_LP_ROM="$work/openai-lp.jsonl"
        lake env lean --root="$kit" "$kit/DumpOptimizer.lean"
        ;;
esac
echo "ROM: $OPENAI_LP_ROM"
