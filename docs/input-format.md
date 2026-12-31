# Supply your own observations

Three UTF-8 files are enough. This example permits a 14-day event log containing an account ID. The registry also knows about email addresses. Adding an address to the event would require a separate review.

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

* Data, purpose and recipient names start with an ASCII letter and contain at most 64 ASCII letters, digits or underscores. PIA and approval IDs may also contain dots or hyphens and may be up to 96 characters. Approval IDs must be unique.
* The CLI requires `status = "approved"`. This is a declaration. The tool does not authenticate the reviewer. Pin approved files separately in CI so a change cannot silently relax its own policy.
* Each row permits every combination of its data, purposes and recipients within its two ceilings. Split rows to express different permissions for different pairs.
* Use the reserved purpose `unattributed` when purpose is unknown. An approval cannot grant it. Unknown registry references are errors.
* Each observation supplies all six fields. The declared AI use and retention must match its registry entry. For two distinct recipient configurations, use two recipient IDs.
* Evidence is a nonempty array of up to 64 relative `path:line` labels. Paths use ASCII letters, digits, dots, underscores, hyphens and slashes, with no parent traversal. The verifier does not open these paths. Demo replay also checks line ranges against the bundled sources.
* Each registry vocabulary, approval list and approval dimension holds 1–256 entries. The CLI accepts 1–1,000 observations and up to 2 MiB per input file. These are parsing limits. Large cases may still exceed Lean's resource limits and return an error.

The demo includes descriptive metadata such as titles, prose links, sections, aliases, descriptions, company name, sinks and code-purpose mappings. These fields have no effect on the proof. Produce observations before running the checker. The contract, registry and observation formats are experimental.
