import OAI.Optimization.LinearProgramming.RAM.Basic

open OAI.Optimization.LinearProgramming.RAM

def smokeProgram : Program :=
  [.const 0 (-3/2), .addrConst 2 4, .store 2 0, .load 1 2, .add 1 1 1,
   .copy 2 0, .sub 3 1 2, .mul 5 1 2, .div 6 5 2, .addrCopy 3 2,
   .incr 3 3, .addrStore 3 2, .addrLoad 6 3, .decr 6 6,
   .branchLT 6 2 15 19, .branchAddrLT 6 2 16 19, .jump 18, .halt 99,
   .halt 42, .halt 98]

theorem smokeNonempty : Nonempty (Program × Nat) := ⟨(smokeProgram, 42)⟩
theorem smokeWrapped : ∃ _ : Program, True := by
  obtain ⟨pair⟩ := smokeNonempty
  exact ⟨pair.1, trivial⟩

def executeLean (p : Program) (state : State Rat) : Nat → State Rat
  | 0 => state
  | n + 1 => match step p state with
    | none => state
    | some next => executeLean p next n
