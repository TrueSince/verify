import FormalPia.Core

/-!
# FormalPia.Rules

These six illustrative policy checks apply to the approvals themselves.
They operate on declarations and make no legal determination. For example,
a transfer label alone cannot establish the validity of a transfer.
-/

namespace FormalPia

variable {D P R : Type} [DecidableEq D] [DecidableEq P] [DecidableEq R]

/-- Example allowlist for special data. The legacy name is retained for evidence replay. -/
def Approval.Art9Ok (ctx : Context D R) (a : Approval D P R) : Prop :=
  (∃ d ∈ a.data, ctx.sensitivity d = .special) →
    a.legalBasis = .explicitConsent ∨ a.legalBasis = .legalObligation ∨
    a.legalBasis = .vitalInterests

/-- Require a declared mechanism for every recipient labeled outside the EEA. -/
def Approval.TransfersOk (ctx : Context D R) (a : Approval D P R) : Prop :=
  ∀ r ∈ a.recipients, ctx.region r = .eea ∨ ctx.transfer r ≠ .none

/-- Allow training only on data marked standard. -/
def Approval.NoTrainingOnSensitive (ctx : Context D R) (a : Approval D P R) : Prop :=
  a.aiUse = .training → ∀ d ∈ a.data, ctx.sensitivity d = .standard

/-- Allow credentials only at internal recipients. -/
def Approval.CredentialsStayInternal (ctx : Context D R) (a : Approval D P R) : Prop :=
  ∀ d ∈ a.data, ctx.sensitivity d = .credential → ∀ r ∈ a.recipients, ctx.kind r = .internal

/-- Require a consent label for training with any external recipient. -/
def Approval.TrainingNeedsConsent (ctx : Context D R) (a : Approval D P R) : Prop :=
  a.aiUse = .training →
    (∀ r ∈ a.recipients, ctx.kind r = .internal) ∨
    a.legalBasis = .consent ∨ a.legalBasis = .explicitConsent

/-- Retention is positive and under the company-wide ceiling. -/
def Approval.RetentionBounded (ctx : Context D R) (a : Approval D P R) : Prop :=
  0 < a.maxRetentionDays ∧ a.maxRetentionDays ≤ ctx.maxRetentionDays

/-- All rules for a single approval. -/
def Approval.WellFormed (ctx : Context D R) (a : Approval D P R) : Prop :=
  a.Art9Ok ctx ∧ a.TransfersOk ctx ∧ a.NoTrainingOnSensitive ctx ∧
  a.CredentialsStayInternal ctx ∧ a.TrainingNeedsConsent ctx ∧ a.RetentionBounded ctx

/-- Every approval satisfies all six example rules. -/
def Pia.WellFormed (ctx : Context D R) (pia : Pia D P R) : Prop :=
  ∀ a ∈ pia.approvals, a.WellFormed ctx

section Decidability
variable (ctx : Context D R) (a : Approval D P R) (pia : Pia D P R)
instance : Decidable (a.Art9Ok ctx) := by unfold Approval.Art9Ok; infer_instance
instance : Decidable (a.TransfersOk ctx) := by unfold Approval.TransfersOk; infer_instance
instance : Decidable (a.NoTrainingOnSensitive ctx) := by
  unfold Approval.NoTrainingOnSensitive; infer_instance
instance : Decidable (a.CredentialsStayInternal ctx) := by
  unfold Approval.CredentialsStayInternal; infer_instance
instance : Decidable (a.TrainingNeedsConsent ctx) := by
  unfold Approval.TrainingNeedsConsent; infer_instance
instance : Decidable (a.RetentionBounded ctx) := by
  unfold Approval.RetentionBounded; infer_instance
instance : Decidable (a.WellFormed ctx) := by unfold Approval.WellFormed; infer_instance
instance : Decidable (pia.WellFormed ctx) := by unfold Pia.WellFormed; infer_instance
end Decidability

/-- Named rule results for one approval, for human-readable reports.
The `Bool`s are `decide` of exactly the propositions above. -/
def Approval.ruleResults (ctx : Context D R) (a : Approval D P R) : List (String × Bool) :=
  [ ("art9_special_category_basis", decide (a.Art9Ok ctx)),
    ("international_transfer_mechanism", decide (a.TransfersOk ctx)),
    ("no_training_on_sensitive_data", decide (a.NoTrainingOnSensitive ctx)),
    ("credentials_stay_internal", decide (a.CredentialsStayInternal ctx)),
    ("training_requires_consent", decide (a.TrainingNeedsConsent ctx)),
    ("retention_bounded", decide (a.RetentionBounded ctx)) ]

end FormalPia
