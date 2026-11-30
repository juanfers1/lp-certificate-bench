import CampaignTraceCore
import OAI.Optimization.LinearProgramming.Geometry.Oracle

open OAI.Optimization.LinearProgramming.Geometry
open OAI.Optimization.LinearProgramming.PriceGame.Control
open Matrix

/-- For two equations a*x=b and c*x=d, homogenize with anchor t and
project onto t. Any nonzero pricing scale preserves this projected line. -/
theorem anchor_exists (a b c d t : ℝ) (ha : a ≠ 0) :
    (∃ x : ℝ, a*x = b*t ∧ c*x = d*t) ↔ (a*d-b*c)*t = 0 := by
  constructor
  · rintro ⟨x, h, k⟩
    linear_combination c*h - a*k
  · intro h
    refine ⟨b*t/a, ?_, ?_⟩ <;> (field_simp; try nlinarith)

/-- This is the scalar geometric label box at any positive price scale,
including 2^(-p) for a half-integral (or any real) query price. -/
theorem priced_anchor (a b c d scale : ℝ) (ha : a ≠ 0) (hs : 0 < scale) :
    (∃ x t : ℝ, a*x = b*t ∧ c*x = d*t ∧ 1/4 ≤ scale*t ∧ scale*t ≤ 1) ↔
    a*d-b*c = 0 := by
  constructor
  · rintro ⟨x,t,h,k,lower,_⟩
    have ht : t ≠ 0 := by intro hz; simp [hz] at lower; linarith
    exact (mul_eq_zero.mp ((anchor_exists a b c d t ha).mp ⟨x,h,k⟩)).resolve_right ht
  · intro h
    obtain ⟨x,hx,hc⟩ := (anchor_exists a b c d scale⁻¹ ha).mpr (by rw [h, zero_mul])
    refine ⟨x,scale⁻¹,hx,hc,?_,?_⟩ <;> (rw [mul_inv_cancel₀ hs.ne']; try norm_num)

abbrev ScalarMatrix := Matrix (Fin 1) (Fin 1) ℚ

/-- For either possible projector the starting corner is stationary.
This holds at every iteration, including the published iteration count. -/
theorem scalar_fixed (Q : ScalarMatrix) (hQ : Q = 0 ∨ Q = 1) (k : Nat) :
    fwIterate Q 0 k = fwLower 0 := by
  induction k with
  | zero => rfl
  | succ k ih =>
    rw [fwIterate, ih]
    rcases hQ with h | h <;> subst Q <;> funext j <;> fin_cases j <;>
      norm_num [fwStep, fwCorner, fwLower, Matrix.vecMul, Matrix.mulVec, dotProduct,
        Fin.sum_univ_one, Pi.smul_apply]

/-- Compute the exact upstream projectorLabel without performing eight
million identical iterations. The only possible projectors are 0 and I. -/
theorem scalar_label (full : Bool) :
    projectorLabel (if full then (1 : ScalarMatrix) else 0) 0 = full := by
  cases full <;> simp only [Bool.false_eq_true, ite_false, ite_true, projectorLabel,
    sub_zero, sub_self] <;> rw [scalar_fixed _ (by simp) _] <;>
    norm_num [fwEnergy, fwLower, labelTolerance, Matrix.mulVec, dotProduct, Fin.sum_univ_one]

def constraintLabel (a b c d : Int) : Bool := decide (a*d-b*c = 0)

theorem constraintLabel_spec (a b c d : Int) (ha : a ≠ 0) (p : ℝ) :
    constraintLabel a b c d = true ↔
    ∃ x t : ℝ, a*x = b*t ∧ c*x = d*t ∧ 1/4 ≤ (2:ℝ)^(-p)*t ∧ (2:ℝ)^(-p)*t ≤ 1 := by
  rw [priced_anchor (a:ℝ) b c d _ (by exact_mod_cast ha) (Real.rpow_pos_of_pos (by norm_num) _)]
  simp only [constraintLabel, decide_eq_true_eq]
  norm_cast

def constraintReply (a b c d : Int) (step : Nat) (q : PackedQuery) : IO Bool := do
  let [p] := q.prices | throw (IO.userError "expected exactly one price")
  if q.index != 0 then throw (IO.userError "unexpected coordinate")
  let answer := constraintLabel a b c d
  IO.println s!"query {step} {q.index} {p.num} {p.den} {answer}"
  return answer

def main (args : List String) : IO Unit := do
  let [a,b,c,d] := args.map String.toInt? | throw (IO.userError "expected four integer coefficients")
  let (some a, some b, some c, some d) := (a,b,c,d) | throw (IO.userError "invalid coefficient")
  if a == 0 then throw (IO.userError "the first equation needs a nonzero coefficient")
  runCampaign (constraintReply a b c d) 24
