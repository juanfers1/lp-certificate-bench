import ExportROM
import OAI.Optimization.LinearProgramming.Optimization

open Lean Elab Command LPExtract
open OAI.Optimization.LinearProgramming

set_option maxHeartbeats 0
set_option maxRecDepth 100000

run_cmd liftTermElabM do
  let program ← existentialWitness (mkConst ``strongly_polynomial_optimization)
  exportProgram program
