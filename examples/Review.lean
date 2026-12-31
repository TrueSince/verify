import FormalPia
open FormalPia FormalPia.Review

/-!
Fictional, independent scenarios. Reviewers have already classified the scope.
The ordinary contract permits this flow. Additional evidence can still stop it.
-/
namespace Scenarios

def approval : Approval Unit Unit Unit :=
  ⟨"A1", [()], [()], [()], .legalObligation, 30, .none⟩

def pia : Pia Unit Unit Unit := ⟨"Example", [approval]⟩
def flow : Flow Unit Unit Unit := ⟨(), (), (), 10, .none, "demo.py:10"⟩
def ctx : Context Unit Unit :=
  ⟨fun _ => .special, fun _ => .processor, fun _ => .eea, fun _ => .none, 90⟩

example : pia.WellFormed ctx ∧ Compliant pia [flow] := by decide +kernel

-- A general legal obligation does not identify an Article 9(2) condition.
example : specialCheck pia flow ⟨"A1", none, "DPIA-4"⟩ = .review := by decide +kernel
example : specialCheck pia flow ⟨"A1", some .b, "DPIA-4"⟩ = .clear := by decide +kernel
example : specialCheck pia flow ⟨"A2", some .b, "DPIA-4"⟩ = .block := by decide +kernel

-- The caller has classified this event as an in-scope sale or sharing.
example : saleCheck ⟨some true, "GPC-1"⟩ = .block := by rfl
example : saleCheck ⟨none, "preferences"⟩ = .review := by rfl

-- A required business associate agreement has expired.
example : agreementCheck ⟨some false, "BAA-7"⟩ = .block := by rfl
example : agreementCheck ⟨some true, ""⟩ = .review := by decide +kernel

-- An unknown exclusion is never sufficient.
example : evaluate pia flow ⟨.unknown, .excluded "", .excluded "scope-3"⟩ =
    ⟨.review, .review, .clear⟩ := by decide +kernel

end Scenarios
