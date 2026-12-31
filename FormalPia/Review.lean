import FormalPia.Core

/-!
Three narrow evidence checks for use alongside a privacy contract.
A caller supplies scope and evidence at observation time. No conclusion about
the legal applicability, authenticity or adequacy of that evidence follows.
-/
namespace FormalPia.Review

inductive Decision where
  | clear | review | block
  deriving DecidableEq, Repr

def Decision.merge : Decision → Decision → Decision
  | .block, _ | _, .block => .block
  | .review, _ | _, .review => .review
  | .clear, .clear => .clear

theorem merge_clear_iff (a b : Decision) :
    a.merge b = .clear ↔ a = .clear ∧ b = .clear := by
  cases a <;> cases b <;> decide

/-- Exclusions require a reference to a scope decision. -/
inductive Scope (α : Type) where
  | unknown
  | excluded (reason : String)
  | applies (facts : α)
  deriving Repr

def evidence (ref : String) : Decision :=
  if ref = "" then .review else .clear

def Scope.evaluate {α : Type} (check : α → Decision) : Scope α → Decision
  | .unknown => .review
  | .excluded ref => evidence ref
  | .applies facts => check facts

/-- The letters identify GDPR Article 9(2) conditions. They are separate from
the approval's declared basis. A reviewer evaluates the actual conditions. -/
inductive Condition where
  | a | b | c | d | e | f | g | h | i | j
  deriving DecidableEq, Repr

structure SpecialData where
  approvalId : String
  condition : Option Condition
  reviewRef : String
  deriving Repr

/-- For a sale or sharing event, the caller supplies the effective choice at
the event time, including any applicable opt-out preference signal. -/
structure SaleSharing where
  optedOut : Option Bool
  preferenceRef : String
  deriving Repr

/-- This check applies only after determining an agreement is required. -/
structure Agreement where
  inForce : Option Bool
  agreementRef : String
  deriving Repr

structure Facts where
  specialData : Scope SpecialData
  saleSharing : Scope SaleSharing
  agreement : Scope Agreement
  deriving Repr

def saleCheck (s : SaleSharing) : Decision :=
  match s.optedOut with
  | some true => .block
  | none => .review
  | some false => evidence s.preferenceRef

def agreementCheck (a : Agreement) : Decision :=
  match a.inForce with
  | some false => .block
  | none => .review
  | some true => evidence a.agreementRef

structure Result where
  specialData : Decision
  saleSharing : Decision
  agreement : Decision
  deriving DecidableEq, Repr

def Result.overall (r : Result) : Decision :=
  (r.specialData.merge r.saleSharing).merge r.agreement

theorem overall_clear_iff (r : Result) :
    r.overall = .clear ↔
    r.specialData = .clear ∧ r.saleSharing = .clear ∧ r.agreement = .clear := by
  simp [Result.overall, merge_clear_iff, and_assoc]

theorem effective_opt_out_blocks (r : Result) (ref : String) :
    ({ r with saleSharing := saleCheck ⟨some true, ref⟩ } : Result).overall = .block := by
  cases r with
  | mk g c h => cases g <;> rfl

variable {D P R : Type} [DecidableEq D] [DecidableEq P] [DecidableEq R]

/-- The referenced approval must itself cover this observation. Its basis and
the Article 9 condition remain declarations, with a reference to their review. -/
def specialCheck (pia : Pia D P R) (f : Flow D P R) (s : SpecialData) : Decision :=
  if ∃ a ∈ pia.approvals, a.id = s.approvalId ∧ a.Permits f then
    if ¬ ∃ a ∈ pia.approvals, a.id = s.approvalId ∧ a.Permits f ∧
        a.legalBasis ≠ .unassessed then .review
    else match s.condition with
    | none => .review
    | some _ => evidence s.reviewRef
  else .block

def evaluate (pia : Pia D P R) (f : Flow D P R) (facts : Facts) : Result :=
  ⟨facts.specialData.evaluate (specialCheck pia f),
   facts.saleSharing.evaluate saleCheck,
   facts.agreement.evaluate agreementCheck⟩

/-- Keep the observation and its review together. -/
def results (pia : Pia D P R) (observations : List (Flow D P R × Facts)) : List Result :=
  observations.map (fun (f, facts) => evaluate pia f facts)

def combine (rs : List Result) : Decision :=
  rs.foldr (fun r acc => r.overall.merge acc) .clear

theorem combine_clear_iff (rs : List Result) :
    combine rs = .clear ↔ ∀ r ∈ rs, r.overall = .clear := by
  induction rs with
  | nil => simp [combine]
  | cons r rs ih =>
    change r.overall.merge (combine rs) = .clear ↔ _
    rw [merge_clear_iff, ih]
    simp

/-- The public wire format uses short, fixed strings only. -/
def Decision.label : Decision → String
  | .clear => "clear"
  | .review => "review"
  | .block => "block"

def render (rs : List Result) : String :=
  let labels := rs.map fun r =>
    String.intercalate "," [r.specialData.label, r.saleSharing.label, r.agreement.label]
  String.intercalate "|" ((combine rs).label :: labels)

end FormalPia.Review
