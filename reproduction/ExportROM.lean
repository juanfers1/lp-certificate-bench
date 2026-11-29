import ExtractWitness
import OAI.Optimization.LinearProgramming.RAM.Basic

open Lean Meta LPExtract
open OAI.Optimization.LinearProgramming

def encodeInstruction (term : Expr) : MetaM Json := do
  let body ← expose term
  let .const name _ := body.getAppFn
    | throwError "Expected instruction constructor, got {body.getAppFn}"
  let args := body.getAppArgs
  if name == ``RAM.Instr.const then
    let dst ← readNat args[0]!
    let q := args[1]!
    let num ← readInt (mkApp (mkConst ``Rat.num) q)
    let den ← readNat (mkApp (mkConst ``Rat.den) q)
    return .arr #[toJson "const", toJson dst, toJson (toString num), toJson (toString den)]
  unless name.getPrefix == ``RAM.Instr do
    throwError "Expected RAM.Instr constructor, got {name}"
  let encoded ← args.mapM fun arg => do return toJson (← readNat arg)
  return .arr (#[toJson name.getString!] ++ encoded)

def dumpProgram (file : IO.FS.Handle) (program : Expr) : MetaM Nat := do
  let mut term := program
  let mut count : Nat := 0
  repeat
    let body ← expose term
    if body.isAppOfArity ``List.nil 1 then break
    unless body.isAppOfArity ``List.cons 3 do
      throwError "Program stopped reducing at instruction {count}. Head: {body.getAppFn}"
    let args := body.getAppArgs
    let instruction ← encodeInstruction args[1]!
    file.putStrLn instruction.compress
    count := count + 1
    term := args[2]!
  return count

def exportProgram (program : Expr) : MetaM Unit := do
  let some destination ← IO.getEnv "OPENAI_LP_ROM"
    | throwError "Set OPENAI_LP_ROM to an output file path."
  let partialFile := destination ++ ".partial"
  let handle ← IO.FS.Handle.mk partialFile .write
  let count ← dumpProgram handle program
  handle.flush
  unless count > 0 do throwError "Program is empty."
  IO.FS.rename partialFile destination
  logInfo m!"Exported {count} rational RAM instructions."
