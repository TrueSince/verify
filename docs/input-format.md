# Supply your own observations

Three UTF-8 files are enough. This example permits a 14-day event log containing an account ID. The registry also knows about email addresses. Adding an address to the event would require a separate review.

You can generate `flows.json` from an [OpenLineage or Databricks column export](lineage.md) or supply the array below from your own tools.

## Choose a profile

The **example** profile is the default for existing files. It checks coverage and the [six example rules](verification.md). The complete three-file example below uses this profile.

For **coverage** alone, set `profile = "coverage"` in both `[company]` in the registry and `[pia]` in the contract. Declare data and purposes as named tables. Each recipient still needs `retention_days` and `ai_use`. Omit company retention, sensitivity, kind, region and transfer. The parser rejects these fields in this profile. Approval-level `legal_basis` is optional. See the [minimal registry](../examples/returns/registry.toml) and [contract](../examples/returns/pia.toml).

Both profiles require a single approval to cover data, purpose, recipient, retention and AI use. You can change catalog names and groupings. Additional conditions need a separate check. The CLI rejects unrecognized constraints.

## registry.toml

```toml
[company]
max_retention_days = 90

[data.account_id]
sensitivity = "standard"

[data.email]
sensitivity = "standard"

[purposes.debugging]

[recipients.event_log]
kind = "internal"
region = "eea"
transfer = "none"
retention_days = 14
ai_use = "none"
```

## pia.toml

```toml
[pia]
id = "Example-1"
status = "approved"

[[approvals]]
id = "A1"
data = ["account_id"]
purposes = ["debugging"]
recipients = ["event_log"]
legal_basis = "legitimate_interests"
max_retention_days = 14
ai_use = "none"
```

## flows.json

```json
[
  {
    "data": "account_id",
    "purpose": "debugging",
    "recipient": "event_log",
    "retention_days": 14,
    "ai_use": "none",
    "evidence": ["checkout.go:42"]
  }
]
```

Run `./truesince check flows.json` with the three files together. This example passes. Replace only `"account_id"` in the observation with `"email"` to get a coverage failure. Changing just the observed retention to 30 produces an input error because the registry still says 14. To model a configuration change, update the registry and observation together while keeping the approval fixed.

## Named labels

Both profiles support groups of catalog entries. Add this table to the registry above.

```toml
[labels.data]
"Operational IDs" = ["account_id"]
```

To reference the group in the example approval, add `data_label = "Operational IDs"` and keep `data = ["account_id"]`. The list records the exact set that was reviewed. If the group later gains or loses a member, verification returns an input error. Regenerate and review the proposed change. Unreferenced groups have no effect on existing approvals.

| Registry table | Contract reference | Explicit members |
| --- | --- | --- |
| `[labels.data]` | `data_label` | `data` |
| `[labels.purposes]` | `purpose_label` | `purposes` |
| `[labels.recipients]` | `recipient_label` | `recipients` |

Group members must be unique, concrete catalog entries in the same dimension. There are no nested groups or wildcards. Observations always use the individual catalog names.

## Decision table

To generate a draft, use the [CSV template](../examples/returns/decisions.csv) or [marked Markdown table](../examples/returns/assessment.md). The column order is `approval`, `section`, `data`, `purpose`, `recipient`, `max_retention_days`, `ai_use`. Append `legal_basis` for the default example profile. When included, supply a value in every row.

Use one catalog name or one `@Label` per data, purpose and recipient cell. Each row needs a unique approval ID and a source section. The [PIA workflow](workflow.md) explains review, approval and source matching. Hand-authored TOML can list multiple explicit members without labels.

## Field reference

| Field | Accepted values |
| --- | --- |
| Data sensitivity | `standard`, `financial`, `special`, `credential` |
| Recipient kind | `internal`, `processor`, `ai_provider`, `third_party` |
| Recipient region | `eea`, `uk`, `us`, `other` |
| Transfer label | `none`, `adequacy`, `dpf`, `scc`, `bcr` |
| AI use, in ascending order | `none`, `inference`, `training` |
| Legal basis label | `consent`, `explicit_consent`, `contract`, `legal_obligation`, `vital_interests`, `public_task`, `legitimate_interests` |
| Retention | Integer days from 0 to 1,000,000. Company ceiling must be positive. A zero approval ceiling fails the policy rule. |

* Catalog names, group names and section references are case-sensitive, up to 96 characters in Unicode NFC. Start with a letter or number. Letters, numbers, combining marks, internal spaces and `._:/-()` are allowed. Quote TOML keys such as `[data."Orders.ID"]` to preserve punctuation.
* PIA and approval IDs start with an ASCII letter and contain up to 96 ASCII letters, digits, underscores, dots or hyphens. Approval IDs must be unique.
* The `check` command requires `status = "approved"`. This is a declaration. The tool does not authenticate the reviewer. Pin approved files separately in CI so a change cannot silently relax its own policy.
* Each row permits every combination of its data, purposes and recipients within its two ceilings. Split rows to express different permissions for different pairs.
* Use the reserved purpose `unattributed` when purpose is unknown. An approval cannot grant it. Unknown registry references are errors.
* Each observation supplies all six fields. The declared AI use and retention must match its registry entry. For two distinct recipient configurations, use two recipient IDs.
* Evidence is a nonempty array of up to 64 relative `path:line` labels. Paths use ASCII letters, digits, dots, underscores, hyphens and slashes, with no parent traversal. The verifier does not open these paths. Demo replay also checks line ranges against the bundled sources.
* Each registry vocabulary, approval list and approval dimension holds 1–256 entries. The CLI accepts 1–1,000 observations and up to 2 MiB per input file. These are parsing limits. Large cases may still exceed Lean's resource limits and return an error.

The demo includes descriptive metadata such as titles, prose links, sections, aliases, descriptions, company name, sinks and code-purpose mappings. These fields have no effect on the proof. Produce observations before running the checker. The contract, registry and observation formats are experimental.
