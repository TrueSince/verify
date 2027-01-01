<img src="docs/truesince.png" alt="TrueSince" width="60">

# TrueSince Verify

[![Verify](https://github.com/TrueSince/verify/actions/workflows/verify.yml/badge.svg)](https://github.com/TrueSince/verify/actions/workflows/verify.yml)
[![GitHub Marketplace](https://img.shields.io/github/v/release/TrueSince/verify?label=Marketplace&logo=github&color=214af5&logoColor=white)](https://github.com/marketplace/actions/truesince-verify)

[Documentation](https://truesince.ai/docs/) · [GitHub Action](https://truesince.ai/docs/cli#github-action) · [Live demo](https://truesince.ai/#demo)

**Does a new log line still fit the privacy review?**

A support team may keep email in the ticket database. Its logging approval allows only account IDs and IP addresses. A developer changes one line.

```diff
- logger.info("drafted reply", extra={"account_id": user.account_id, "ip": ticket.ip_address})
+ logger.info("drafted reply", extra={"account_id": user.account_id, "email": user.email})
```

TrueSince Verify checks observed data flows against a structured privacy impact assessment (PIA). One approval must cover the field, purpose, recipient, retention and AI use together. Lean 4 checks the verdict and the exact list of uncovered flows.

Already collect column lineage? [Import OpenLineage events or Databricks Unity Catalog CSV](docs/lineage.md) with the experimental CLI, then check the resulting observations locally or in CI.

## Check a pull request

Compare two one-line changes in the [example returns service](https://github.com/TrueSince/verify-example). [Logging a case ID passes](https://github.com/TrueSince/verify-example/pull/1). [Logging a customer email fails](https://github.com/TrueSince/verify-example/pull/2/files). The annotation cites the section of the privacy review that covers the log.

On a Linux runner with Docker and Python 3, add this step after checking out the proposed change in `candidate/` and the trusted base revision in `baseline/`. The [complete workflow](https://truesince.ai/docs/cli#github-action) includes both checkouts and read-only permissions.

```yaml
- uses: TrueSince/verify@e72558886b3999b87464f7ef51f374c86998edc6 # v0.1.0
  with:
    flows: candidate/privacy/flows.json
    policy: baseline/privacy/pia.toml
    registry: baseline/privacy/registry.toml
```

Supply fresh observations from a scanner, runtime monitor or reviewer. The Action checks that export and annotates uncovered flows at the first reported source line. It needs no write token. The job succeeds only on `PASS`. Its `status` output distinguishes `FAIL`, `REVIEW` and `ERROR`.

## Try the log change locally

```sh
git clone https://github.com/TrueSince/verify.git
cd verify
```

With Python 3.11+ and [Elan](https://github.com/leanprover/elan) on your PATH, run the following. The first check may download the pinned Lean toolchain. No Python packages or accounts are required.

```sh
./truesince check examples/support-agent/change.json
```

Or use Docker to run the same check with Python and Lean bundled.

```sh
docker build -t truesince-verify .
docker run --rm --network=none -v "$PWD:/work:ro" truesince-verify check examples/support-agent/change.json
```

```text
FAIL  PIA-142  ·  9 flows  ·  1 uncovered  ·  0 rules failed
  support_agent.py:16  email → datadog (operations_debugging)
    A2 allows account_id, ip_address · up to 15 days · no AI use · §3.2
Contract only. Use --review for additional evidence checks.
```

Exit 1 is expected. Compare [the log line](examples/support-agent/change/support_agent.py#L16) with [approval A2](examples/support-agent/pia.toml#L18). Replace `change.json` with `fixed.json` to see all nine observations pass.

The Python sources illustrate the observations. Editing source alone won't change the verdict.

## Start a project

With just Python you can create the fictional returns project and inspect its approvals.

```sh
./truesince init privacy
./truesince readback privacy/pia.toml --source privacy/assessment.md
```

Try adding `"Customer.Email"` to the `Support / references` group in the new `privacy/registry.toml`. Run readback again. The verifier identifies the added field and stops for review. Undo the edit before trying the commands below.

| Task | Command | Guide |
| --- | --- | --- |
| Turn a reviewed Markdown table or CSV into a draft | `./truesince draft privacy/assessment.md --id RET-42` | [PIA workflow](https://truesince.ai/docs/workflow) |
| Use your own catalog and observed flows | `./truesince check privacy/flows.json` | [Input format](https://truesince.ai/docs/input-format) |
| Review a proposed permission change | `./truesince diff examples/returns/pia.toml examples/returns/proposed.toml` | [Compare contracts](https://truesince.ai/docs/cli#compare-a-proposal) |
| Check additional evidence | `./truesince check examples/reviews/change.json --review` | [Review examples](https://truesince.ai/docs/review) |
| Replay the six demo results | `./truesince verify tests/fixtures/website-evidence.zip` | [Proof boundary](https://truesince.ai/docs/verification) |

Keep actual customer values out of these files. Review the policy and catalog independently of application changes.

## Inspect a proof

```sh
./truesince check examples/support-agent/change.json --proof Evidence.lean
lake env lean Evidence.lean
```

Run these separately with a new proof filename. The first exits with 1. The second exits with 0 because Lean verified that the supplied change violates the contract.

The default `example` profile checks six illustrative policy rules as well as coverage. Teams can select `coverage` in both TOML files to skip the illustrative rules. A proof cannot establish scanner completeness, reviewer authority, translation accuracy or legal compliance.

Explore [Core](FormalPia/Core.lean), [Theorems](FormalPia/Theorems.lean) and [Scope](FormalPia/Scope.lean). The [contributing guide](CONTRIBUTING.md) covers local development.

[Markdown guides](https://truesince.ai/llms.txt) · [Full text](https://truesince.ai/llms-full.txt) · [Security](SECURITY.md) · [Release checks](RELEASE.md) · [Apache 2.0](LICENSE)
