import OAI.Optimization.LinearProgramming.PriceGame.ControlCampaignDriver
import OAI.Optimization.LinearProgramming.PriceGame.CampaignRounds

open OAI.Optimization.LinearProgramming.PriceGame
open Control

/-- At dimension one there is only the root level and only one vertex.
Use its first entry for every tuple lookup instead of repeatedly evaluating
nested Fin.cons closures. This changes the representation of the input only. -/
def compactSkeleton (s : Skeleton 1) : Skeleton 1 :=
  ⟨s.1, s.positive, fun _ => s.tuple 0, s.pivot⟩

theorem compactSkeleton_eq (s : Skeleton 1) : compactSkeleton s = s := by
  rcases s with ⟨⟨k, hk⟩, sign, tuple, pivot⟩
  have h : k = 0 := by
    change k < 1 at hk
    omega
  subst k
  have eq : (fun _ : Fin 64 => tuple 0) = tuple := by
    funext i
    exact Subsingleton.elim (α := Fin 1) _ _
  simp only [compactSkeleton, Skeleton.positive, Skeleton.tuple, Skeleton.pivot]
  rw [eq]

def initialOne : PackedPopulation :=
  let batch := (Skeleton.enumerate 1).flatMap fun s =>
    Learning.Pool.forSkeleton 1 (compactSkeleton s) []
  let experts := batch.map packExpert
  ⟨experts, List.replicate experts.length (experts.length : ℚ)⁻¹⟩

theorem initialOne_eq : initialOne = initialPopulation 1 1 := by
  simp only [initialOne, compactSkeleton_eq, initialPopulation, packedBatch,
    Learning.Pool.batch, List.map_nil]

def initialCursor : CampaignCursor :=
  let trials := Campaign.rounds 1 1
  ⟨1, 1, 0, trials, trials, ⟨initialOne, [], 0⟩⟩

theorem initialCursor_eq : initialCursor = startCampaign 1 1 0 (Campaign.rounds 1 1) := by
  simp only [initialCursor, initialOne_eq, startCampaign]

/-- Drive the published one-coordinate campaign. Only its external Boolean
reply is supplied by the harness. A step budget limits observation. -/
def traceCampaign (answer : Bool) (budget : Nat) : IO Unit := do
  let c := initialCursor
  let mut pc := Driver.PC.campaign c
  let mut answers := 0
  for i in [:budget] do
    match Driver.step pc with
    | .proceed s => pc := s
    | .ask q f t =>
      IO.println s!"step={i+1} index={q.index} prices={repr q.prices} reply={answer}"
      pc := if answer then t else f
      answers := answers + 1
    | .halt b =>
      IO.println s!"halt={b} steps={i+1} answers={answers}"
      return
  IO.println s!"budget={budget} answers={answers} campaign_complete=false"

def main (args : List String) : IO Unit := do
  let (budget, label) ← match args with
    | [steps, bit] =>
      let some n := steps.toNat? | throw (IO.userError "expected a natural step budget")
      if bit != "+" && bit != "-" then throw (IO.userError "expected + or -")
      pure (n, bit == "+")
    | [] => pure (24, true)
    | _ => throw (IO.userError "usage: TraceCampaign.lean [steps +|-]")
  traceCampaign label budget
