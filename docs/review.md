# Review evidence for a flow

A purpose and recipient can match a written approval even when someone has opted out or a required agreement has expired. The optional `--review` mode checks three specific facts for each observation. Reviewers decide which checks apply.

## Try three scenarios

```sh
./truesince check examples/reviews/change.json --review
```

```text
FAIL  Evidence-1  ·  3 flows  ·  0 uncovered  ·  0 rules failed  ·  2 blocked  ·  1 pending
  leave.py:9  absence_reason → benefits_system  gdpr_special  REVIEW
  ads.py:22  advertising_id → ad_platform  ccpa_sale_sharing  BLOCK
  claims.py:45  claim_id → claims_processor  hipaa_agreement  BLOCK
Lean checked the contract and three evidence checks per flow.
```

Every flow fits the written approvals. The [observations](../examples/reviews/change.json) carry additional evidence. The employee benefits review is missing a condition, the advertising event conflicts with an active opt-out and the claims processor's agreement is inactive.

```sh
./truesince check examples/reviews/fixed.json --review
```

The [second snapshot](../examples/reviews/fixed.json) illustrates a reviewed condition, suppression of the advertising disclosure and an active agreement. In production, confirm the disclosure actually stopped and collect fresh observations. Removing a row manually proves nothing about the running system.

## Attach a review

Add a `review` object to each observation in the [input format](input-format.md). This example describes a sale or sharing event with an effective opt-out.

```json
{
  "gdpr_special": {"excluded_by": "Scope-2"},
  "ccpa_sale_sharing": {"opted_out": true, "ref": "GPC-74"},
  "hipaa_agreement": {"excluded_by": "Scope-2"}
}
```

An `excluded_by` reference records a reviewer's determination that a specific check is outside scope. An omitted key or a null value means the decision is unknown. A reference is a short identifier using the same syntax as a policy ID. It should point to a controlled evidence record outside the verifier. Never include personal data, patient identifiers or authentication material.

| Check | Applied record | Decision |
| --- | --- | --- |
| `gdpr_special` | `approval`, `article_9`, `ref` | The named approval must cover the flow. A missing Article 9(2) letter or evidence reference requires review. Valid letters are a through j. |
| `ccpa_sale_sharing` | `opted_out`, `ref` | True blocks the observed event. False needs a reference. Null needs review. |
| `hipaa_agreement` | `in_force`, `ref` | False blocks the event when an agreement is required. True needs a reference. Null needs review. |

A block takes precedence over pending evidence. A failed base contract remains a failure in either case. Missing facts produce **REVIEW** when nothing else has failed. Omitting `--review` on rows containing this extra data is an input error.

## What the laws still require teams to evaluate

These examples check declarations. They cannot establish regulatory compliance. The default `example` profile also applies six [base policy rules](verification.md), including a simplified special-data allowlist which may reject legitimate processing. Teams should review those rules before adoption. With the `coverage` profile, `--review` still checks the three evidence decisions. An applicable special-data review stays pending if the matching approval omits its legal basis.

### GDPR

Record the Article 6 basis and separately assess an applicable Article 9 condition for special-category data. The generic `legal_obligation` label alone cannot identify that condition. The verifier checks whether a condition and review reference were supplied. It cannot assess the legal justification or whether supporting safeguards exist.

Teams must still address applicable transparency and rights obligations, processors, transfers, retention in practice and security. Where a data protection impact assessment is required, evaluating necessity, proportionality, risk and safeguards remains a substantive review. See [GDPR Articles 5, 6, 9, 12–22, 28, 32, 35 and 44–49](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

### California CCPA and CPRA

Classify the business, consumer, recipient and transaction before marking an event as a sale or sharing. Resolve applicable preference signals, including Global Privacy Control, against the relevant identity at the time of disclosure. This check consumes the resulting opt-out decision. It cannot read a browser signal or enforce a preference across vendors.

Other work includes notices, access, correction, deletion, sensitive-information limits and, where applicable, assessments of significant-risk processing. See the [California Attorney General's CCPA guidance](https://oag.ca.gov/privacy/ccpa) and [CalPrivacy regulations, sections 7025 and 7150](https://cppa.ca.gov/regulations/pdf/ccpa_regs_coic.pdf).

### HIPAA

Determine covered-entity and business-associate roles, identify protected health information and decide whether an agreement is required. Check its terms and effective dates before providing the status. The verifier does not inspect the agreement or decide whether a particular disclosure is permitted.

Minimum-necessary rules have exceptions. Access controls, audit controls, risk analysis and other safeguards for electronic protected health information require separate evidence. See the HHS [Privacy Rule](https://www.hhs.gov/hipaa/for-professionals/privacy/laws-regulations/index.html), [minimum necessary guidance](https://www.hhs.gov/hipaa/for-professionals/privacy/guidance/minimum-necessary-requirement/index.html) and [Security Rule](https://www.hhs.gov/hipaa/for-professionals/security/laws-regulations/index.html).

## Inspect the implementation

[Review.lean](../FormalPia/Review.lean) contains the decisions and proofs about how they combine. [Review examples](../examples/Review.lean) exercise the checks directly. The proof covers the values supplied at check time. A trusted adapter must establish identity, scope, provenance and freshness.
