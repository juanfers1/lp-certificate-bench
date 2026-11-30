import CampaignTraceCore

def traceCampaign (answer : Bool) (budget : Nat) : IO Unit := do
  runCampaign (fun step q => do
    IO.println s!"step={step} index={q.index} prices={repr q.prices} reply={answer}"
    return answer) budget

def main (args : List String) : IO Unit := do
  let (budget, label) ← match args with
    | [steps, bit] =>
      let some n := steps.toNat? | throw (IO.userError "expected a natural step budget")
      if bit != "+" && bit != "-" then throw (IO.userError "expected + or -")
      pure (n, bit == "+")
    | [] => pure (24, true)
    | _ => throw (IO.userError "usage: TraceCampaign.lean [steps +|-]")
  traceCampaign label budget
