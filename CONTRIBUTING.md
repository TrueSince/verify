# Contributing

Start with the [logging example](examples/Logging.lean) and the [verification boundary](docs/verification.md). Use Python 3.11 or later and Elan. The Lean version is pinned in `lean-toolchain`.

```sh
lake build
lake env lean -DwarningAsError=true examples/Logging.lean
lake env lean -DwarningAsError=true examples/Review.lean
python3 -m unittest discover -s tests -v
```

The tests use the checked-in website fixture and require no online account. Use fictional examples and redact sensitive paths or values from reports.

* For a rule change, include a policy that passes and one that fails. Check that the named result and proof still agree.
* For a new observation adapter, export the [input format](docs/input-format.md) and document what the adapter can miss. Keep source execution out of the verifier.
* For changes to evidence replay, include a valid example and a modified copy that should be rejected. Preserve the distinction between verification errors and proven policy failures.

Preserve the general Lean proofs without proof placeholders or added axioms. Describe any change to the trusted inputs or proof boundary.
