# Verification boundary

## What happens during a check

1. The CLI parses the TOML and JSON, validates identifiers and references, then renders finite Lean types from the registry. It constructs a policy and a list of observations. This translation is part of the trusted code.
2. Lean evaluates the policy predicates and produces a proposed report. The CLI checks that the verdicts agree with the individual rule results and findings.
3. The CLI generates a proposition for each decision, including a negation for a failed check. Lean checks each proof with `decide +kernel`. An additional equality checked by `rfl` ties the complete violation list to the supplied observations, including order and duplicates.
4. Only after the second Lean run succeeds does the CLI report a pass or policy failure. `--proof` saves the file that was checked. The file imports this checkout's `FormalPia` library. Keep its revision and the pinned toolchain with the evidence.

The checker trusts the local source tree, Python, Elan, Lake, Lean and the execution environment. The generated file is a readable way to inspect the translation. A proof of the translated statement cannot rule out mistakes in an input adapter.

## From review to proof

The [authoring commands](workflow.md) translate an explicit decision table and expand catalog labels in Python. The optional `--source` check compares the exact source bytes to the recorded digest and compares the reconstructed permissions, including sections and label references, to the TOML. Reordering the TOML rows or their members does not affect that comparison. These checks do not authenticate the source or its approver.

Lean receives the expanded permissions and observations. It does not interpret PIA prose, assess the completeness of the decision table or confirm that a catalog label has the intended meaning. Protect the reviewed inputs independently of the change under test.

## Policy checks

[Rules.lean](../FormalPia/Rules.lean) defines six example constraints. The default `example` profile checks all six. When both TOML files select `coverage`, the CLI skips these rules and produces no policy validity theorem. Flow coverage and the exact list of violations are checked in either profile.

| Report name | Condition for a passing approval |
| --- | --- |
| `art9_special_category_basis` | For data marked special, the declared basis is explicit consent, legal obligation or vital interests. |
| `international_transfer_mechanism` | Every recipient outside the EEA has a transfer label other than `none`. |
| `no_training_on_sensitive_data` | Training uses only data marked standard. |
| `credentials_stay_internal` | Only internal recipients may receive credentials. |
| `training_requires_consent` | Training with any external recipient has a consent or explicit consent label. |
| `retention_bounded` | The approval's retention ceiling is positive and at most the company ceiling. |

These labels describe the model's assumptions. The rules cannot determine whether a legal basis or transfer is valid. The fictional registry values in the examples are illustrative and make no claims about actual providers.

The optional [evidence checks](review.md) add three results per observation. Lean checks that every supplied flow has exactly one review row, verifies the list of per-flow decisions and checks the combined result. The input adapter is responsible for associating the right facts with each flow.

## How coverage works

For every observed flow, the verifier searches for one approval containing that data element, purpose and recipient. Retention and AI use must each be at or below the same approval's ceiling. Evidence identifies an observation for a reviewer. A source location has no bearing on permission.

[Theorems.lean](../FormalPia/Theorems.lean) proves that an observation occurs in the violation list exactly when it is observed and uncovered. It also connects the six rule decisions to the policy predicate.

`new.NarrowerThan old` requires each new approval to fit a single old approval on all five coverage dimensions. When it holds, an uncovered observation stays uncovered under the new policy. When it fails, the test alone cannot establish scope expansion. For instance, two separate rows can sometimes be merged without changing the permitted flows. The relation ignores legal basis, policy validity and reviewer intent.

## How contract diff works

The [scope theorem](../FormalPia/Scope.lean) handles the remaining cases. For each approved data, purpose and recipient combination, test a hypothetical flow at **both** ceilings simultaneously. Any row covering that flow covers all shorter retention periods and lower AI uses for that combination. Combining ceilings from two different rows would be unsound.

The CLI checks inclusion in both directions. Python proposes either a row subsumption proof, a proof using every combination at its limits, or an example flow permitted only on one side. Lean checks the claim in each direction. A split or merge that preserves permissions is `UNCHANGED`. The search stops with an error after 20,000 combinations in unmatched rows per direction. Lean can reach its own resource limits sooner.

## Replaying a website ZIP

Run `verify` from a trusted copy of this repository. The verifier reads the expected files in memory, checks the manifest hashes, compares the displayed source and line references, and reconstructs the generated challenge bytes. It then builds fresh proofs locally and compares the decisions, rule failures and uncovered flows to the six reports.

The website's original challenges always ask for positive proofs. For a failed change the positive goal is false. The verifier proves that negative decision directly.

The CLI permits stored and deflated ZIP entries, with a 2 MiB limit per member, 8 MiB archive and total uncompressed limits, and a fixed set of demo paths. It never extracts the ZIP or invokes its scripts, Lean code or toolchain. It does not validate the behavior of the bundled library, README or build files. A successful replay gives no assurance that opening or running those files is safe.

Reproduction checks internal consistency only. Someone who can rewrite the archive could replace the observations and recompute hashes. Independently authenticate the source of evidence, review the scanner's coverage and compare actual configuration with the declared facts. Keep untrusted input processing isolated from credentials and sensitive workloads. The CLI provides input limits and timeouts, with no operating-system sandbox.
