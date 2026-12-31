import FormalPia

/-!
Two approvals, one overlooked log line. This example uses the library directly.
Run `lake build` and `lake env lean examples/Logging.lean` from the repository root.
-/
open FormalPia

namespace Logging

inductive Field where
  | email | accountId | ip
  deriving DecidableEq

inductive Purpose where
  | support | debugging
  deriving DecidableEq

inductive Destination where
  | tickets | logs
  deriving DecidableEq

abbrev Policy := Pia Field Purpose Destination
abbrev Observation := Flow Field Purpose Destination

def approved : Policy where
  id := "PIA-142"
  approvals := [
    { id := "A2", data := [.accountId, .ip], purposes := [.debugging],
      recipients := [.logs], legalBasis := .legitimateInterests, maxRetentionDays := 15,
      aiUse := .none },
    { id := "A4", data := [.email, .accountId], purposes := [.support],
      recipients := [.tickets], legalBasis := .contract, maxRetentionDays := 365,
      aiUse := .none } ]

def store : Observation :=
  ⟨.email, .support, .tickets, 365, .none, "storage.py:6"⟩

def logId : Observation :=
  ⟨.accountId, .debugging, .logs, 15, .none, "support_agent.py:16"⟩

def logEmail : Observation := { logId with data := .email }

-- Each field and each destination has been approved somewhere.
-- A single approval has to cover the entire flow.
example : Compliant approved [store, logId] := by decide +kernel
example : ¬ approved.Covers logEmail := by decide +kernel

theorem exactly_one_finding :
    violations approved [store, logId, logEmail] = [logEmail] := by rfl

-- A change to the retention ceiling or the other permissions cannot make this
-- observation pass if the revised policy allows only a subset of the old scope.
example (revised : Policy) (h : revised.NarrowerThan approved) :
    ¬ Compliant revised [store, logId, logEmail] := by
  have email : logEmail ∈ violations approved [store, logId, logEmail] := by
    rw [exactly_one_finding]
    exact List.mem_cons_self
  exact violation_refutes_compliance (violation_persists_of_narrower h email)

end Logging
