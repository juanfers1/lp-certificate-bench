import ExportROM
import SmokeProgram

open Lean Elab Command LPExtract
open OAI.Optimization.LinearProgramming.RAM

run_cmd liftTermElabM do
  exportProgram (← existentialWitness (mkConst ``smokeWrapped))
  let result := executeLean smokeProgram (start [] []) 50
  unless result.output == some 42 && result.data 6 == -3 && result.index 6 == 3 do
    throwError "Unexpected result from the upstream Lean RAM interpreter."
  logInfo "Upstream Lean RAM halted with tag 42."
