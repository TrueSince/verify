import FormalPia.Theorems

/-!
Flow coverage is downward closed in retention and AI use. For each approved
triple we need only test the flow at both ceilings. Unlike row subsumption
this test stays exact when equivalent permissions are split or merged.
-/
namespace FormalPia

variable {D P R : Type}

def Pia.WithinScope (p q : Pia D P R) : Prop :=
  ∀ f, p.Covers f → q.Covers f

def Pia.LimitsCovered (p q : Pia D P R) : Prop :=
  ∀ a ∈ p.approvals, ∀ d ∈ a.data, ∀ u ∈ a.purposes, ∀ r ∈ a.recipients,
    q.Covers ⟨d, u, r, a.maxRetentionDays, a.aiUse, ""⟩

instance [DecidableEq D] [DecidableEq P] [DecidableEq R] (p q : Pia D P R) :
    Decidable (p.LimitsCovered q) := by
  unfold Pia.LimitsCovered
  infer_instance

theorem Pia.withinScope_iff_limitsCovered (p q : Pia D P R) :
    p.WithinScope q ↔ p.LimitsCovered q := by
  constructor
  · intro h a ha d hd u hu r hr
    exact h _ ⟨a, ha, hd, hu, hr, Nat.le_refl _, Nat.le_refl _⟩
  · rintro h f ⟨a, ha, hd, hu, hr, ht, hi⟩
    obtain ⟨b, hb, bd, bu, br, bt, bi⟩ := h a ha f.data hd f.purpose hu f.recipient hr
    exact ⟨b, hb, bd, bu, br, Nat.le_trans ht bt, Nat.le_trans hi bi⟩

theorem Pia.withinScope_of_narrower [DecidableEq D] [DecidableEq P] [DecidableEq R]
    {p q : Pia D P R} (h : p.NarrowerThan q) :
    p.WithinScope q := by
  rintro f ⟨a, ha, hp⟩
  obtain ⟨b, hb, hs⟩ := h a ha
  exact ⟨b, hb, Approval.permits_of_subsumedBy hs hp⟩

end FormalPia
