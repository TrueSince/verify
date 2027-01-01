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
| `import-lineage EXPORT --format FORMAT --mapping FILE --out FILE` | Convert [OpenLineage or Databricks column lineage](lineage.md) to a new observations file. The registry defaults to the mapping directory. Run `check` separately. |
| `check FLOWS` | Read a JSON array of observations. |
| `diff OLD NEW` | Compare approved baseline and proposed TOML permissions. Optionally save a proof with `--proof`. |
| `--source FILE` | With `readback` or `check`, require the source digest and all decision rows to match. Supply the marked Markdown or CSV explicitly. |
| `--policy FILE` | Use the specified TOML policy. Defaults to `pia.toml` beside the observations. |
| `--registry FILE` | Use the specified TOML vocabulary. Defaults to `registry.toml` beside each positional input for `draft`, `readback`, `diff` or `check`. |
| `--review` | Require an evidence or scope decision for each of three extra checks on every flow. |
| `--proof FILE` | Save the checked Lean module. Existing files are protected. |
| `verify ZIP` | Reproduce the six reports in the PIA-142 website archive. |
| `--json` | Emit one JSON object for the selected command. |

## Compare a proposal

```sh
./truesince diff examples/returns/pia.toml examples/returns/proposed.toml
```

The [draft](../examples/returns/proposed.toml) permits email in logs and shortens CRM retention from 60 to 30 days. The command prints `MIXED` and exits with 1. Both changes matter. A shorter retention limit elsewhere cannot cancel a new permission.

The baseline must be approved. The second file may be a draft. For two registry versions, put a `registry.toml` beside each contract. Pass `--registry` to use one file for both. Both profiles must agree. A catalog key must keep its meaning across versions.

| Scope | Meaning | Exit |
| --- | --- | --- |
| `UNCHANGED` | Both versions allow exactly the same flows | 0 |
| `NARROWED` | Some flows lose permission and none gain it | 0 |
| `EXPANDED` | Some flows gain permission and none lose it | 1 |
| `MIXED` | Both gains and losses | 1 |

In JSON, `changes` pairs rows by ID for display. `expansion` and `restriction` each contain one hypothetical flow when applicable. These examples illustrate permission boundaries. They are independent of current recipient settings and observed traffic. Rerun `check` on fresh observations even after a narrowing.

The [proof](verification.md) concerns the five permission dimensions only. Review changes to legal basis, organizational rules, registry facts and approval status separately. Invalid inputs, exhausted resources and proof errors return 2.

## Exit codes

| Code | Meaning | Suggested CI action |
| --- | --- | --- |
| 0 | Selected checks pass, scope does not expand or the ZIP reproduces | Continue after checking the intended command ran. |
| 1 | Scope expanded or a policy, coverage or evidence check failed | Fix the flow or seek a new approval. |
| 2 | Input, toolchain, proof or replay error | Correct the problem and rerun. |
| 3 | Additional evidence is pending | Request review and keep the change on hold. |

`draft`, `readback` and `import-lineage` return 0 for successful preparation or inspection only. They return 2 on an input or file error. A successful ZIP replay includes three deliberately failing examples. Use `check` to decide whether your observations pass.

## GitHub Action

The [example returns service](https://github.com/TrueSince/verify-example) generates fresh observations from two Python calls using a small, service-specific [exporter](https://github.com/TrueSince/verify-example/blob/main/observe.py). Compare the [approved case ID](https://github.com/TrueSince/verify-example/pull/1) with the [flagged email](https://github.com/TrueSince/verify-example/pull/2/files). Both changes keep the email in the CRM. Only the second sends it to the log.

The [TrueSince Verify Action](https://github.com/marketplace/actions/truesince-verify) builds the pinned verifier with Docker on a Linux runner. It mounts the workspace read-only and runs the check offline. It reports source annotations through the workflow log. It needs no write token. A violation points to the first evidence path with the relevant approval references.

Supply a workspace-relative `flows` path. The optional `policy`, `registry`, `source` and `review` inputs correspond to the CLI flags. Use `source-root` when the evidence paths are relative to a subdirectory of the checkout. Only `PASS` succeeds. The `status` output also distinguishes `FAIL`, `REVIEW` and `ERROR`.

For an application with a reviewed `privacy/` directory on the base branch, save this as `.github/workflows/privacy.yml`. It reads observations from the proposed change and the three review files from the base revision. Keep workflow changes under independent review.

```yaml
name: Check privacy contract
on: pull_request
permissions:
  contents: read
jobs:
  privacy:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
        with:
          path: candidate
          persist-credentials: false
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: baseline
          persist-credentials: false
      - uses: TrueSince/verify@e72558886b3999b87464f7ef51f374c86998edc6 # v0.1.0
        with:
          flows: candidate/privacy/flows.json
          policy: baseline/privacy/pia.toml
          registry: baseline/privacy/registry.toml
          source: baseline/privacy/assessment.md
```

Use a reviewed scanner or export step to supply fresh observations. A contributor who can omit a flow from the export can hide a violation. The action consumes the file it receives. Remove the `source` input for manually authored contracts without a structured source. Update the pinned Action revision deliberately when upgrading.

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
