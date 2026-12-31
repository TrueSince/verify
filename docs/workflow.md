# From PIA to contract

**“Can we log customer email to debug returns?”** The [returns PIA](../examples/returns/assessment.md) allows email in the CRM for follow-up. It only allows order and case IDs in debug logs. A privacy engineer can turn those two decisions into a check that runs on every change.

This walkthrough uses fictional data. [Install the verifier](index.md) and run the commands from the repository root. No Lean authoring is required.

## Start with one decision

Keep your assessment in the system your reviewers already use. If the PIA is a document, PDF or ticket, extract the approved uses into a [decision CSV](../examples/returns/decisions.csv). If you use Markdown, put the same table between the markers in the [sample assessment](../examples/returns/assessment.md). The CLI reads those rows literally. A human interprets the surrounding text.

| PIA section | What to encode | What to confirm |
| --- | --- | --- |
| §3.1 Debug logs | Order and case IDs for troubleshooting, EU logs, 14 days, no AI | Which fields does the logging library actually send? |
| §3.2 Follow-up | Customer email for contact, returns CRM, 60 days, no AI | Is the destination the reviewed CRM account? |
| §3.3 Operations | Keep the deletion follow-up in the review tracker | The service owner should supply evidence that deletion runs. |

If a review says “support data as needed,” ask which fields, purpose, recipient, retention limit and AI use were approved. Leave unresolved permissions out and hold the launch for clarification. Avoid combining separate uses in one row. Every data item in a row is permitted for **every** listed purpose and recipient within its limits.

## Use your own taxonomy

The privacy or data platform team maintains [registry.toml](../examples/returns/registry.toml). Use the same catalog keys in observations. A named label lets a reviewer work at the category level while engineering still checks individual fields.

```toml
[labels.data]
"Support / references" = ["Orders.ID", "Returns.CaseID"]
```

Here is the first decision as CSV. Prefix a label with `@` to expand it. A plain value refers to a single catalog entry.

```csv
approval,section,data,purpose,recipient,max_retention_days,ai_use
LOG,3.1,@Support / references,Troubleshoot returns,Support logs / EU,14,none
```

This example selects the `coverage` profile in both TOML files. It checks the team's permissions and skips the six illustrative policy rules. The [input reference](input-format.md) explains both profiles.

## Draft and inspect

```sh
./truesince draft examples/returns/assessment.md --id RET-42
./truesince readback examples/returns/pia.draft.toml --source examples/returns/assessment.md
```

The first command creates a new file beside the source. Use `--out` with a fresh path for another draft. To try the CSV route separately, run the following command.

```sh
./truesince draft examples/returns/decisions.csv --id RET-42 --out returns-csv.draft.toml
```

The TOML records the source filename and digest, review section, original label and the members reviewed at that time. Here is the first permission.

```toml
[[approvals]]
id = "LOG"
section = "3.1"
data_label = "Support / references"
data = ["Orders.ID", "Returns.CaseID"]
purposes = ["Troubleshoot returns"]
recipients = ["Support logs / EU"]
max_retention_days = 14
ai_use = "none"
```

Read the expanded rows back to the reviewer. Does each allowed combination match the review? Were any exceptions, exclusions or launch conditions lost? A later change to the membership of a referenced label stops verification until the contract and registry agree again. Adding email to the label cannot silently extend this approval.

## Approve and store

A new contract has `status = "draft"`. The checker rejects drafts. Have the designated reviewer compare the readback to the PIA and record the decision in your usual approval system. After approval, set `status = "approved"` and save that version as `pia.toml`. The example already includes a [reviewed copy](../examples/returns/pia.toml).

Keep the contract and registry in a protected, versioned location, such as a private policy repository. Link the approved revision to the review ticket. Require independent review for changes to either file. The status is a declaration and cannot authenticate a reviewer.

With `--source`, the CLI compares the source bytes against the saved digest and rebuilds the decision rows to catch edits to the TOML. For a CSV export, that check covers the CSV only. Keep a reference to the original PIA revision in the review record.

## Review a proposed change

```sh
./truesince diff examples/returns/pia.toml examples/returns/proposed.toml
```

The draft would allow email in the log and shorten retention in the CRM. The result is `MIXED` and exits with 1. A reviewer can see the newly permitted flow before deployment. The [CLI guide](cli.md) explains how to compare revisions and interpret the result.

## Check a pull request

Engineering supplies [observations](../examples/returns/change.json) from instrumentation, a scanner or a manual review. Each JSON object describes a field, purpose, recipient, retention, AI use and a source location. Supply labels only. Never include raw customer values. The public verifier consumes this export and does not discover flows in application code.

```sh
./truesince check examples/returns/change.json --source examples/returns/assessment.md
```

```text
FAIL  RET-42  ·  3 flows  ·  1 uncovered  ·  coverage only · policy rules skipped
  returns.ts:42  Customer.Email → Support logs / EU (Troubleshoot returns)
    LOG allows Orders.ID, Returns.CaseID · up to 14 days · no AI use · §3.1
Contract only. Use --review for additional evidence checks.
```

This command exits with 1. The reviewer can point the developer to §3.1. Remove email from the log and collect [fresh observations](../examples/returns/fixed.json). The CRM use stays in place.

```sh
./truesince check examples/returns/fixed.json --source examples/returns/assessment.md
```

The fix exits with 0. In [CI](cli.md), pin the approved policy, registry and source independently of the application change. If a new use is intentional, request a new decision before updating the contract. Keep collecting evidence for obligations such as actual deletion outside this check. See [what Lean proves](verification.md) before relying on the result.
