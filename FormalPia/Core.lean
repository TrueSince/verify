/-!
# FormalPia.Core

The formal vocabulary of a Privacy Impact Assessment (PIA).

A PIA lists approvals. A flow fits an approval when the data element,
purpose, recipient, retention and AI use fall within that same row. Legal
basis is a declaration on the approval used by selected policy rules.

`Compliant pia flows` quantifies over the supplied observations. Coverage
does not establish that observation was complete or that a policy is lawful.

Everything is generic over the company's own vocabularies `D` (data elements),
`P` (purposes) and `R` (recipients). Generated per-PIA files instantiate them
with finite enumerations, which makes every proposition here decidable, so
concrete certificates are checked by the Lean kernel with `decide`.
-/

namespace FormalPia

/-- Sensitivity class of a data element. -/
inductive Sensitivity where
  | standard     -- ordinary personal data (name, email, ...)
  | financial    -- payment / financial data
  | special      -- marked as special in the data registry
  | credential   -- data classified as credentials by the registry
  deriving DecidableEq, Repr

/-- What kind of party receives the data. -/
inductive RecipientKind where
  | internal      -- first-party system (database, internal service)
  | processor     -- recipient labeled as a processor
  | aiProvider    -- model provider / agent runtime processing data
  | thirdParty    -- independent controller (ad networks, partners, ...)
  deriving DecidableEq, Repr

/-- Where the recipient processes data. -/
inductive Region where
  | eea | uk | us | other
  deriving DecidableEq, Repr

/-- Declared transfer mechanism. -/
inductive TransferMechanism where
  | none | adequacy | dpf | scc | bcr
  deriving DecidableEq, Repr

/-- Basis labels supported by this example model. -/
inductive LegalBasis where
  | consent | explicitConsent | contract | legalObligation
  | vitalInterests | publicTask | legitimateInterests
  | unassessed  -- the coverage profile can omit a basis
  deriving DecidableEq, Repr

/-- How far an AI system may use the data. The order is none < inference < training. -/
inductive AiUse where
  | none       -- no AI/model processing
  | inference  -- data may be used for inference only
  | training   -- data may be used to train or fine-tune models
  deriving DecidableEq, Repr

def AiUse.rank : AiUse → Nat
  | .none => 0
  | .inference => 1
  | .training => 2

/-- One approval (one row of the PIA's data-use table). -/
structure Approval (D P R : Type) where
  id               : String
  data             : List D
  purposes         : List P
  recipients       : List R
  legalBasis       : LegalBasis
  maxRetentionDays : Nat
  aiUse            : AiUse

/-- A PIA with an identifier and a list of approvals. -/
structure Pia (D P R : Type) where
  id        : String
  approvals : List (Approval D P R)

/-- One observed data flow, with a pointer to where it was found. -/
structure Flow (D P R : Type) where
  data          : D
  purpose       : P
  recipient     : R
  retentionDays : Nat
  aiUse         : AiUse
  evidence      : String

/-- Facts about the vocabulary that the rules depend on (from the data registry). -/
structure Context (D R : Type) where
  sensitivity : D → Sensitivity
  kind        : R → RecipientKind
  region      : R → Region
  transfer    : R → TransferMechanism
  maxRetentionDays : Nat   -- company-wide retention ceiling

variable {D P R : Type} [DecidableEq D] [DecidableEq P] [DecidableEq R]

/-- An approval permits a flow when every dimension of the flow is within bounds. -/
def Approval.Permits (a : Approval D P R) (f : Flow D P R) : Prop :=
  f.data ∈ a.data ∧ f.purpose ∈ a.purposes ∧ f.recipient ∈ a.recipients ∧
  f.retentionDays ≤ a.maxRetentionDays ∧ f.aiUse.rank ≤ a.aiUse.rank

instance (a : Approval D P R) (f : Flow D P R) : Decidable (a.Permits f) := by
  unfold Approval.Permits; infer_instance

/-- Some approval of the PIA covers this flow. -/
def Pia.Covers (pia : Pia D P R) (f : Flow D P R) : Prop :=
  ∃ a ∈ pia.approvals, a.Permits f

instance (pia : Pia D P R) (f : Flow D P R) : Decidable (pia.Covers f) := by
  unfold Pia.Covers; infer_instance

/-- Every supplied observation is covered by the PIA. -/
def Compliant (pia : Pia D P R) (flows : List (Flow D P R)) : Prop :=
  ∀ f ∈ flows, pia.Covers f

instance (pia : Pia D P R) (flows : List (Flow D P R)) : Decidable (Compliant pia flows) := by
  unfold Compliant; infer_instance

/-- The flows not covered by any approval. -/
def violations (pia : Pia D P R) (flows : List (Flow D P R)) : List (Flow D P R) :=
  flows.filter (fun f => !decide (pia.Covers f))

end FormalPia
