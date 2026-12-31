import FormalPia.Core
import FormalPia.Rules

/-!
# FormalPia.Theorems

These results hold for arbitrary vocabularies. The violation list contains
exactly the uncovered observations. The narrowing relation is a sufficient
condition for preserving flow coverage in one direction. It ignores changes
to legal basis, approval IDs and the context used for policy checks.
-/

namespace FormalPia

set_option linter.unusedSectionVars false

variable {D P R : Type} [DecidableEq D] [DecidableEq P] [DecidableEq R]

/-- The six displayed rule decisions agree with the approval predicate. -/
theorem ruleResults_all_iff (ctx : Context D R) (a : Approval D P R) :
    (a.ruleResults ctx).all Prod.snd = true ↔ a.WellFormed ctx := by
  simp [Approval.ruleResults, Approval.WellFormed]

/-- An empty violation list is equivalent to full coverage of the given observations. -/
theorem violations_eq_nil_iff (pia : Pia D P R) (flows : List (Flow D P R)) :
    violations pia flows = [] ↔ Compliant pia flows := by
  unfold violations Compliant
  rw [List.filter_eq_nil_iff]
  simp

/-- A flow is reported as a violation exactly when it is observed and uncovered. -/
theorem mem_violations (pia : Pia D P R) (flows : List (Flow D P R)) (f : Flow D P R) :
    f ∈ violations pia flows ↔ f ∈ flows ∧ ¬ pia.Covers f := by
  unfold violations
  simp

/-- Removing flows never breaks compliance. -/
theorem compliant_mono {pia : Pia D P R} {flows flows' : List (Flow D P R)}
    (hsub : ∀ f, f ∈ flows' → f ∈ flows) (h : Compliant pia flows) :
    Compliant pia flows' :=
  fun f hf => h f (hsub f hf)

/-- Compliant subsystems compose. -/
theorem compliant_append {pia : Pia D P R} {s₁ s₂ : List (Flow D P R)}
    (h₁ : Compliant pia s₁) (h₂ : Compliant pia s₂) : Compliant pia (s₁ ++ s₂) := by
  intro f hf
  rcases List.mem_append.mp hf with h | h
  · exact h₁ f h
  · exact h₂ f h

/-- Approval `a` is no broader than approval `b` on the five flow dimensions. -/
def Approval.SubsumedBy (a b : Approval D P R) : Prop :=
  (∀ d ∈ a.data, d ∈ b.data) ∧ (∀ p ∈ a.purposes, p ∈ b.purposes) ∧
  (∀ r ∈ a.recipients, r ∈ b.recipients) ∧
  a.maxRetentionDays ≤ b.maxRetentionDays ∧ a.aiUse.rank ≤ b.aiUse.rank

instance (a b : Approval D P R) : Decidable (a.SubsumedBy b) := by
  unfold Approval.SubsumedBy; infer_instance

/-- Every approval of `new` is subsumed by some approval of `old`. -/
def Pia.NarrowerThan (new old : Pia D P R) : Prop :=
  ∀ a ∈ new.approvals, ∃ b ∈ old.approvals, a.SubsumedBy b

instance (new old : Pia D P R) : Decidable (new.NarrowerThan old) := by
  unfold Pia.NarrowerThan; infer_instance

theorem Approval.permits_of_subsumedBy {a b : Approval D P R} {f : Flow D P R}
    (hs : a.SubsumedBy b) (hp : a.Permits f) : b.Permits f := by
  obtain ⟨hd, hpu, hr, hret, hai⟩ := hs
  obtain ⟨fd, fp, fr, fret, fai⟩ := hp
  exact ⟨hd _ fd, hpu _ fp, hr _ fr, Nat.le_trans fret hret, Nat.le_trans fai hai⟩

/-- If a revised PIA only narrows the old one, compliance under the new PIA
implies compliance under the old one. -/
theorem compliant_of_narrower {new old : Pia D P R} {flows : List (Flow D P R)}
    (hn : new.NarrowerThan old) (h : Compliant new flows) : Compliant old flows := by
  intro f hf
  obtain ⟨a, ha, hpa⟩ := h f hf
  obtain ⟨b, hb, hab⟩ := hn a ha
  exact ⟨b, hb, Approval.permits_of_subsumedBy hab hpa⟩

/-- Tightening permissions cannot hide a previously uncovered flow. -/
theorem violation_persists_of_narrower {new old : Pia D P R}
    {flows : List (Flow D P R)} {f : Flow D P R}
    (hn : new.NarrowerThan old) (h : f ∈ violations old flows) :
    f ∈ violations new flows := by
  obtain ⟨observed, outside⟩ := (mem_violations old flows f).mp h
  refine (mem_violations new flows f).mpr ⟨observed, ?_⟩
  rintro ⟨a, ha, covers⟩
  obtain ⟨b, hb, hs⟩ := hn a ha
  exact outside ⟨b, hb, Approval.permits_of_subsumedBy hs covers⟩

/-- A single observed flow outside the policy refutes compliance. -/
theorem violation_refutes_compliance {pia : Pia D P R}
    {flows : List (Flow D P R)} {f : Flow D P R}
    (h : f ∈ violations pia flows) : ¬ Compliant pia flows := by
  obtain ⟨observed, outside⟩ := (mem_violations pia flows f).mp h
  exact fun permitted => outside (permitted f observed)

end FormalPia
