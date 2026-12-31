# Release checks

Test from a clean copy of the intended revision. Use the pinned Lean version and the Python versions in the verification workflow.

```sh
lake build
lake env lean -DwarningAsError=true examples/Logging.lean
lake env lean -DwarningAsError=true examples/Review.lean
python3 -m unittest discover -s tests -v
./truesince verify tests/fixtures/website-evidence.zip
docker build -t truesince-verify .
docker run --rm --network=none -v "$PWD:/work:ro" truesince-verify check examples/returns/fixed.json
```

Compare the fixture results with the [website example](https://truesince.ai/verification). Each of the three changes must fail and each corresponding fix must pass. Review any change to the format, toolchain or rule semantics before updating the fixture.

Check that `./truesince diff examples/returns/pia.toml examples/returns/proposed.toml` prints `MIXED` and exits with 1. Review the pinned action revision in the [CI guide](docs/cli.md).

Before tagging a release, confirm the CI run is green and inspect the archive for unintentional source, data or credentials. Record the exact revision used for replay. Explain any change to the meaning of a pass in the release notes.
