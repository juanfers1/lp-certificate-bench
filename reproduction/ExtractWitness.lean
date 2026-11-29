import Lean

open Lean Meta

namespace LPExtract

/-- Expose data carried by proof terms. This unfolds theorem bodies and reduces
constructor eliminators. A stuck axiom remains stuck. -/
partial def expose (term : Expr) : MetaM Expr := do
  let e := (← withTransparency .all (whnf term)).consumeMData
  if let .proj name index source := e then
    let source' ← expose source
    return ← if source' == source then pure e else expose (.proj name index source')
  let .const name levels := e.getAppFn | return e
  let args := e.getAppArgs
  let info ← getConstInfo name
  if let .recInfo rec := info then
    let major := rec.getMajorIdx
    if let some arg := args[major]? then
      let arg' ← expose arg
      if arg' != arg then
        return ← expose (mkAppN e.getAppFn (args.set! major arg'))
    return e
  if let some matcher ← getMatcherInfo? name then
    let first := matcher.numParams + 1
    for i in [first:first + matcher.numDiscrs] do
      if let some arg := args[i]? then
        let arg' ← expose arg
        if arg' != arg then
          return ← expose (mkAppN e.getAppFn (args.set! i arg'))
  if info.levelParams.length == levels.length then
    match info with
    | .thmInfo val => return ← expose (mkAppN (val.value.instantiateLevelParams val.levelParams levels) args)
    | .opaqueInfo val => return ← expose (mkAppN (val.value.instantiateLevelParams val.levelParams levels) args)
    | _ => pure ()
  return e

def existentialWitness (proof : Expr) : MetaM Expr := do
  let body ← expose proof
  unless body.isAppOfArity ``Exists.intro 4 do
    throwError "Expected Exists.intro, got {body.getAppFn}"
  return body.getAppArgs[2]!

partial def readNat (term : Expr) : MetaM Nat := do
  let body ← expose term
  if let .lit (.natVal n) := body then return n
  if body.isConstOf ``Nat.zero then return 0
  if body.isAppOfArity ``Nat.succ 1 then
    return (← readNat body.getAppArgs[0]!) + 1
  throwError "Expected Nat, got {body.getAppFn}"

def readInt (term : Expr) : MetaM Int := do
  let body ← expose term
  if body.isAppOfArity ``Int.ofNat 1 then
    return .ofNat (← readNat body.getAppArgs[0]!)
  if body.isAppOfArity ``Int.negSucc 1 then
    return .negSucc (← readNat body.getAppArgs[0]!)
  throwError "Expected Int, got {body.getAppFn}"

end LPExtract
