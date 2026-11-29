import ExportROM
import OAI.Optimization.LinearProgramming.Elimination.UniformSolve

open Lean Elab Command
open OAI.Optimization.LinearProgramming

set_option maxHeartbeats 0
set_option maxRecDepth 100000

run_cmd liftTermElabM do
  exportProgram (mkConst ``Elimination.uniformSolveProgram)
