<img src="docs/truesince.png" alt="TrueSince" width="60">

# TrueSince Verify

[Quickstart](https://truesince.ai/docs/) · [From PIA to contract](https://truesince.ai/docs/workflow) · [Input format](https://truesince.ai/docs/input-format) · [Evidence checks](https://truesince.ai/docs/review) · [CI guide](https://truesince.ai/docs/cli) · [Proof boundary](https://truesince.ai/docs/verification) · [Live demo](https://truesince.ai/#demo)

**Does a new log line still fit the privacy review?**

A support team can store customer emails with tickets. Its logging approval allows account IDs and IP addresses for debugging. A developer adds one more field to the log.

```diff
- logger.info("drafted reply", extra={"account_id": user.account_id, "ip": ticket.ip_address})
+ logger.info("drafted reply", extra={"account_id": user.account_id, "email": user.email})
```

TrueSince Verify checks observed data flows against a structured privacy impact assessment (PIA). A single approval must cover the data, purpose, destination, retention period **and** AI use. Combining the email permission from ticket storage with the destination from logging would be a mistake.

## Inspect an approval with Python

Start with Python 3.11 or later. You can inspect the contract and its source without installing packages or Lean.

```sh
git clone https://github.com/TrueSince/verify.git
cd verify
./truesince readback examples/returns/pia.toml --source examples/returns/assessment.md
```

In this [returns assessment](examples/returns/assessment.md), the team's `Support / references` label covers order and case IDs. Try adding `"Customer.Email"` to that list in a **copy** of [registry.toml](examples/returns/registry.toml). Rerun the command with `--registry PATH_TO_COPY`. The CLI names the changed label, the added field and the approval that needs review. Readback inspects permissions. Use `check` to verify observed flows.

## Check the log change

Install [Elan](https://github.com/leanprover/elan) with `lake` on your PATH. The first check may download the pinned Lean toolchain. From the repository root, try the unapproved support agent change.

```sh
./truesince check examples/support-agent/change.json
```

```text
FAIL  PIA-142  ·  9 flows  ·  1 uncovered  ·  0 rules failed
  support_agent.py:16  email → datadog (operations_debugging)
    A2 allows account_id, ip_address · up to 15 days · no AI use · §3.2
Contract only. Use --review for additional evidence checks.
```

Compare the [log line](examples/support-agent/change/support_agent.py#L16) with [the review](examples/support-agent/pia.md#32-operational-logging) and [approval A2](examples/support-agent/pia.toml#L18). The command exits with code 1. Switch back to the approved fields and check again.

```sh
./truesince check examples/support-agent/fixed.json
```

All nine observations pass. Both snapshots use the same policy and registry. Their Python files are included for inspection. The verifier reads the JSON observations, so editing Python alone will leave the result unchanged.

## Start with your own PIA

A privacy engineer records the approved uses in a [marked Markdown table](examples/returns/assessment.md) or [CSV](examples/returns/decisions.csv). Use the team's existing data, purpose and recipient names in [the registry](examples/returns/registry.toml). The CLI expands named labels into specific permissions for review.

```sh
./truesince draft examples/returns/assessment.md --id RET-42
./truesince readback examples/returns/pia.draft.toml --source examples/returns/assessment.md
./truesince check examples/returns/change.json --source examples/returns/assessment.md
```

The last command checks the [approved example](examples/returns/pia.toml) and flags email in a debug log at `returns.ts:42`. Drafts cannot pass verification. If membership of a referenced label changes, verification stops for another review. Follow the [privacy engineer walkthrough](docs/workflow.md) for the full process and its limits.

## Check evidence alongside the policy

```sh
./truesince check examples/reviews/change.json --review
./truesince check examples/reviews/fixed.json --review
```

Three fictional flows fit the approvals. One lacks a reviewed Article 9 condition, one conflicts with an active sale or sharing opt-out and one relies on an inactive business associate agreement. The first command exits with 1. The second uses updated evidence and suppresses the opted-out disclosure.

[Read the scope and limitations](docs/review.md) before adapting these checks. The verifier cannot certify compliance with GDPR, CCPA or HIPAA.

## Keep the proof

```sh
./truesince check examples/support-agent/change.json --proof Evidence.lean
lake env lean Evidence.lean
```

The first command exits with 1 and writes a fresh file. Run the two commands separately. The second exits with 0 because Lean verifies that **this change violates this policy**. The file includes the inputs, both verdicts and a proof of the exact ordered list of uncovered flows. Use a new filename each time.

The two decisions are independent.

| Proposition | Question |
| --- | --- |
| `pia.WellFormed ctx` | Does each approval satisfy all six illustrative policy rules? |
| `Compliant pia flows` | Does each supplied observation fit at least one approval? |

The default `example` profile requires both. The opt-in `coverage` profile checks only the second proposition and the exact list of findings. If a checked proposition is false, the verifier proves its negation. A compiler error has a separate exit code.

## Use your own inputs

Export observations from a scanner, a runtime monitor or a manual review. Use field labels and source references. Keep real customer values out of these files.

```sh
./truesince check flows.json --policy pia.toml --registry registry.toml --json
```

Without the flags, the CLI looks for the TOML files beside the JSON. See the [input format](docs/input-format.md) for a complete example. No account, API key or hosted service is needed. See the [CI guide](docs/cli.md) for exit codes and artifact handling.

| Exit | `check` | `verify` |
| --- | --- | --- |
| 0 | All selected checks pass | All six demo reports reproduce |
| 1 | Policy, coverage or evidence failed | Unused |
| 2 | Invalid input, proof or tool error | Invalid archive, mismatch or tool error |
| 3 | Evidence pending in review mode | Unused |

## Reproduce the website

```sh
./truesince verify tests/fixtures/website-evidence.zip
```

Or check the [live demo](https://truesince.ai/verification) from this trusted checkout.

```sh
curl -fsS https://truesince.ai/truesince-evidence.zip -o demo.zip
./truesince verify demo.zip
```

The email, IP address and billing examples each contain a failing change and a passing fix. Three failures and three passes mean the demo reproduced. This command understands the PIA-142 demo format only.

## What the proof covers

Lean proves a statement about the policy, registry and observations in the generated file. Reviewers still need to confirm the policy reflects the review, the observations are complete, and the registry accurately describes each recipient. A pass cannot establish legal compliance.

The CLI reconstructs Lean code from validated data. It never runs Python, Lean or build instructions from an evidence ZIP. Hashes can reveal inconsistencies within that ZIP. They cannot authenticate whoever supplied it. See [the verification boundary](docs/verification.md).

## Use the docs with an AI assistant

Start with the [guide index](https://truesince.ai/llms.txt) or [all guides in one file](https://truesince.ai/llms-full.txt). Each docs page has **View Markdown** and **Copy for LLM** controls. For a smaller context, use the [quickstart](https://truesince.ai/docs/index.md), [input schema](https://truesince.ai/docs/input-format.md) or [review examples](https://truesince.ai/docs/review.md) directly.

```sh
curl -fsS https://truesince.ai/llms.txt
```

These files contain public documentation only. Keep customer data, internal policies and real observation logs out of external prompts. Verify any proposed contract locally and have a reviewer confirm its scope.

## Explore the Lean library

```sh
lake build
lake env lean examples/Logging.lean
```

[Logging.lean](examples/Logging.lean) uses the library directly. It also proves that tightening the existing permissions cannot fix the email finding while the same flow is still observed. Start with [Core](FormalPia/Core.lean), [Rules](FormalPia/Rules.lean) and [Theorems](FormalPia/Theorems.lean).

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Release checks](RELEASE.md) · [Apache License 2.0](LICENSE)
