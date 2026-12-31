# Run checks in CI

Run the verifier from a trusted checkout pinned to a reviewed revision. Use protected copies of the policy and registry. A pull request that can rewrite its own approval can make a finding disappear.

## Commands

Run `./truesince init privacy` to create a project with a fictional, approved example. It creates `registry.toml`, `assessment.md`, `pia.toml`, `flows.json` and `change.json`. Existing paths are checked before writing. Replace the example with independently reviewed inputs before adopting it in CI.

```sh
./truesince check examples/support-agent/fixed.json --json
./truesince check examples/reviews/fixed.json --review --json
./truesince verify tests/fixtures/website-evidence.zip
```

| Option | Behavior |
| --- | --- |
| `init [DIRECTORY]` | Create a sample project in the specified directory, defaulting to `privacy`. |
| `draft SOURCE --id ID` | Create `pia.draft.toml` beside a marked Markdown or CSV source. Use `--out FILE` for a new path. Existing files are protected. |
| `readback CONTRACT` | Display the expanded permissions of a draft or approved TOML contract. |
| `check FLOWS` | Read a JSON array of observations. |
| `--source FILE` | With `readback` or `check`, require the source digest and all decision rows to match. Supply the marked Markdown or CSV explicitly. |
| `--policy FILE` | Use the specified TOML policy. Defaults to `pia.toml` beside the observations. |
| `--registry FILE` | Use the specified TOML vocabulary. Defaults to `registry.toml` beside the positional input for `draft`, `readback` or `check`. |
| `--review` | Require an evidence or scope decision for each of three extra checks on every flow. |
| `--proof FILE` | Save the checked Lean module. Existing files are protected. |
| `verify ZIP` | Reproduce the six reports in the PIA-142 website archive. |
| `--json` | Emit one JSON object for the selected command. |

## Exit codes

| Code | Meaning | Suggested CI action |
| --- | --- | --- |
| 0 | Contract passes, or the ZIP reproduces | Continue after checking the intended command ran. |
| 1 | A policy rule, coverage check or evidence requirement failed | Fix the flow or seek a new approval. |
| 2 | Input, toolchain, proof or replay error | Correct the problem and rerun. |
| 3 | Additional evidence is pending | Request review and keep the change on hold. |

Successful `draft` and `readback` commands return 0 for successful preparation or inspection only. They return 2 on an input or file error. A successful ZIP replay includes three deliberately failing examples. Use `check` to decide whether your observations pass.

## Preserve failures

In a shell step, capture the exit code before displaying or collecting the JSON. Configure the runner to retain artifacts on failure. Limit access to those artifacts because field names and source references may reveal internal design.

```sh
set -eu
status=0
./truesince check examples/reviews/change.json \
  --review --json --proof Evidence.lean > report.json || status=$?
cat report.json
exit "$status"
```

The example exits with 1. Run in a fresh workspace so the proof path is unused. For your own CI job, replace the example path and pass explicit `--policy` and `--registry` paths from the trusted revision.

## Read the report

`status` is the overall check result. The historical field `certified` is true only for a pass within the selected scope. `theorems` separates policy validity from flow coverage. `violations` contains uncovered observations and `failed_rules` lists policy failures.

Each violation includes `candidates`, the approval IDs and sections sharing the observation's purpose and recipient. These are clues for the reviewer. None covers the entire flow. Review results also include the observation's `evidence` paths.

For invalid input, read `error` and the optional `file` field. A path such as `flows[1].purpose` refers to the second observation. Suggested spellings never change your inputs.

Check the expected `profile` in CI. In `coverage`, `theorems.pia_well_formed` is null because no example rules ran. With `--source`, a completed check includes `source_matches: true`. Without that option the CLI never opens a document named in the contract. See [the authoring workflow](workflow.md).

When evidence checks run, `review.results` uses zero-based `flow_index` values and `review.decision` summarizes only the additional checks. A null `review` means the command checked the base contract alone. Treat malformed output or a nonzero exit as a stopped check.

## Replay the public evidence

```sh
curl -fsS https://truesince.ai/truesince-evidence.zip -o demo.zip
./truesince verify demo.zip
```

Use the trusted local verifier directly on the ZIP. Read [what a proof covers](verification.md) before using a report as audit evidence.
