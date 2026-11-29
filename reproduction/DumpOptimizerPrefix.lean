import ExportROM
import OAI.Optimization.LinearProgramming.RAM.FrameFirstCall

open Lean Elab Command
open OAI.Optimization.LinearProgramming RAM RAM.Call

set_option maxHeartbeats 0
set_option maxRecDepth 100000

/-- The six header assignments preceding the first reference to the feasibility
program or its polynomial clock. The compiler emits ordinary address loops. -/
def optimizerPrefix : Program :=
  (HeaderPlan.code 40 ((firstHeaders [] 0 0).take 6)).compile 0

/-- Every instantiation of the optimizer's first-call wrapper has this prefix. -/
theorem optimizerPrefix_eq (p : Program) (C E : Nat) (next : Nat → Nat → Nat)
    (ending : Nat → Program) :
    (withFirstCall p C E next ending).take optimizerPrefix.length = optimizerPrefix := by
  rfl

run_cmd liftTermElabM do
  exportProgram (mkConst ``optimizerPrefix)
