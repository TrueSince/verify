import FormalPia.Core
import FormalPia.Rules

/-!
# FormalPia.Report

Machine-readable report emitted by generated PIA files. The verdicts in the
report are computed with `decide` from exactly the propositions that the
certificates prove, and the violation list is `violations`, which
`violations_eq_nil_iff` ties to `Compliant`.
-/

namespace FormalPia

/-- How to print the vocabulary. -/
structure Names (D P R : Type) where
  data      : D → String
  purpose   : P → String
  recipient : R → String

def AiUse.name : AiUse → String
  | .none => "none"
  | .inference => "inference"
  | .training => "training"

private def jstr (s : String) : String := s.quote
private def jbool (b : Bool) : String := if b then "true" else "false"
private def jarr (xs : List String) : String := "[" ++ ", ".intercalate xs ++ "]"

variable {D P R : Type} [DecidableEq D] [DecidableEq P] [DecidableEq R]

def flowJson (n : Names D P R) (f : Flow D P R) : String :=
  "{\"data\": " ++ jstr (n.data f.data) ++
  ", \"purpose\": " ++ jstr (n.purpose f.purpose) ++
  ", \"recipient\": " ++ jstr (n.recipient f.recipient) ++
  ", \"retention_days\": " ++ toString f.retentionDays ++
  ", \"ai_use\": " ++ jstr f.aiUse.name ++
  ", \"evidence\": " ++ jstr f.evidence ++ "}"

/-- A null rule verdict means that only coverage was requested. -/
private def renderReport (n : Names D P R) (pia : Pia D P R) (flows : List (Flow D P R))
    (wellFormed : Option Bool) (rules : List String) : String :=
  "PIAC-JSON {\"pia\": " ++ jstr pia.id ++
  ", \"well_formed\": " ++ ((wellFormed.map jbool).getD "null") ++
  ", \"compliant\": " ++ jbool (decide (Compliant pia flows)) ++
  ", \"flow_count\": " ++ toString flows.length ++
  ", \"rules\": " ++ jarr rules ++
  ", \"violations\": " ++ jarr ((violations pia flows).map (flowJson n)) ++ "}"

def coverageReport (n : Names D P R) (pia : Pia D P R)
    (flows : List (Flow D P R)) : String :=
  renderReport n pia flows none []

/-- One line of JSON, prefixed so the CLI can find it in Lean's output. -/
def report (n : Names D P R) (ctx : Context D R) (pia : Pia D P R)
    (flows : List (Flow D P R)) : String :=
  let rules := pia.approvals.flatMap fun a =>
    (a.ruleResults ctx).map fun (rule, ok) =>
      "{\"approval\": " ++ jstr a.id ++ ", \"rule\": " ++ jstr rule ++
      ", \"ok\": " ++ jbool ok ++ "}"
  renderReport n pia flows (some (decide (pia.WellFormed ctx))) rules

end FormalPia
