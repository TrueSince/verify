<img src="docs/truesince.png" alt="TrueSince" width="60">

# TrueSince Verify

**Does a new log line still fit the privacy review?**

A support team can store customer emails with tickets. Its logging approval allows account IDs and IP addresses for debugging. A developer adds one more field to the log.

```diff
- logger.info("drafted reply", extra={"account_id": user.account_id, "ip": ticket.ip_address})
+ logger.info("drafted reply", extra={"account_id": user.account_id, "email": user.email})
```

TrueSince Verify checks observed data flows against a structured privacy impact assessment (PIA). A single approval must cover the data, purpose, destination, retention period **and** AI use. Combining the email permission from ticket storage with the destination from logging would be a mistake.

## Try the change

Install Python 3.11+ and [Elan](https://github.com/leanprover/elan) with `lake` on your PATH. Run from the root of this repository. The first run may download the pinned Lean toolchain. There are no Python dependencies to install.

```sh
./truesince check examples/support-agent/change.json
```

```text
FAIL  PIA-142  ·  9 flows  ·  1 uncovered  ·  0 rules failed
  support_agent.py:16  email → datadog (operations_debugging)
    A2 allows account_id, ip_address · up to 15 days · no AI use
Lean checked both decisions against the supplied facts.
```

Compare the [log line](examples/support-agent/change/support_agent.py#L16) with [the review](examples/support-agent/pia.md#32-operational-logging) and [approval A2](examples/support-agent/pia.toml#L18). The command exits with code 1. Switch back to the approved fields and check again.

```sh
./truesince check examples/support-agent/fixed.json
```

All nine observations pass. Both snapshots use the same policy and registry. Their Python files are included for inspection. The verifier reads the JSON observations, so editing Python alone will leave the result unchanged.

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

A pass requires both. If a proposition is false, the verifier proves its negation. A compiler error has a separate exit code.

## Use your own inputs

Export observations from a scanner, a runtime monitor or a manual review. Use field labels and source references. Keep real customer values out of these files.

```sh
./truesince check flows.json --policy pia.toml --registry registry.toml --json
```

Without the flags, the CLI looks for the TOML files beside the JSON. See the [input format](docs/input-format.md) for a complete example. No account, API key or hosted service is needed.

| Exit | `check` | `verify` |
| --- | --- | --- |
| 0 | Both decisions pass | All six demo reports reproduce |
| 1 | A policy rule or coverage failed | Unused |
| 2 | Invalid input, proof or tool error | Invalid archive, mismatch or tool error |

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

## Explore the Lean library

```sh
lake build
lake env lean examples/Logging.lean
```

[Logging.lean](examples/Logging.lean) uses the library directly. It also proves that tightening the existing permissions cannot fix the email finding while the same flow is still observed. Start with [Core](FormalPia/Core.lean), [Rules](FormalPia/Rules.lean) and [Theorems](FormalPia/Theorems.lean).

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Release checks](RELEASE.md) · [Apache License 2.0](LICENSE)
