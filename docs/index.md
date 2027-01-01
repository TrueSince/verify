# Check your first privacy contract

A developer adds an email address to a debug log. Storing email in the ticket database was approved. Sending it to the logger was never part of that review. TrueSince Verify shows you the exact flow that crossed the boundary.

## Get the examples

Clone the repository. Choose the local or Docker setup below. No TrueSince account or API key is required.

```sh
git clone https://github.com/TrueSince/verify.git
cd verify
```

### Local setup

Use Python 3.11 or later and [Elan](https://github.com/leanprover/elan#installation) with Lake on your PATH. No Python packages are required.

```sh
python3 --version
lake build
```

The first build can download the Lean version pinned in [lean-toolchain](../lean-toolchain). Subsequent checks run locally. If your shell cannot find Lake, restart it after installing Elan.

### Docker setup

Docker handles Python and Lean on Linux amd64 and arm64. The build checks the pinned Lean archive digest. Checks can then run offline.

```sh
docker build -t truesince-verify .
docker run --rm --network=none -v "$PWD:/work:ro" truesince-verify check examples/support-agent/change.json
docker run --rm --network=none -v "$PWD:/work:ro" truesince-verify check examples/support-agent/fixed.json
```

The change exits with 1 and the fix with 0. The container reads relative paths under `/work`. To run `init`, `draft` or save a proof, mount a writable directory and use your local user ID. For example, on macOS or Linux run the following from a directory where you want a sample project.

```sh
docker run --rm --network=none --user "$(id -u):$(id -g)" -v "$PWD:/work" truesince-verify init privacy
```

## Catch the change

```sh
./truesince check examples/support-agent/change.json
```

```text
FAIL  PIA-142  ·  9 flows  ·  1 uncovered  ·  0 rules failed
  support_agent.py:16  email → datadog (operations_debugging)
    A2 allows account_id, ip_address · up to 15 days · no AI use · §3.2
Contract only. Use --review for additional evidence checks.
```

The command exits with **1**. Compare [line 16](../examples/support-agent/change/support_agent.py#L16) to [approval A2](../examples/support-agent/pia.toml#L18). A2 allows an account ID or IP address in the debug log. A4 allows email in the database. One approval has to cover the entire flow.

## Check the fix

```sh
./truesince check examples/support-agent/fixed.json
```

The [fixed log](../examples/support-agent/fixed/support_agent.py#L16) uses the approved fields. All nine observations now pass with the same policy and registry.

The CLI reads observations supplied as JSON. The Python files illustrate the source behind this example. To check a change to your own application, supply fresh observations from your existing tools or [import column lineage](lineage.md) from OpenLineage or Databricks Unity Catalog.

## Keep a proof

```sh
./truesince check examples/support-agent/change.json --proof Evidence.lean
```

The same finding returns exit code 1 and writes a new Lean file. Run this next command separately from the repository root.

```sh
lake env lean Evidence.lean
```

This time the exit code is **0**. Lean verified the claim that the observed flow falls outside the approved policy. Use a fresh filename each time. Only compile Lean from a trusted source.

## Where to go next

- [Turn a PIA into a contract](workflow.md) with your team's taxonomy and a reviewed decision table.
- [Supply your own observations](input-format.md) with two TOML files and a JSON array.
- [Check additional evidence](review.md) for a special-category processing decision, a sale or sharing opt-out, or a required agreement.
- [Use the GitHub Action or CLI](cli.md) to annotate pull requests and compare contract revisions.
- [Inspect the proof boundary](verification.md) and reproduce the [website demo](https://truesince.ai/verification).
