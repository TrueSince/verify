# Release checks

Test from a clean copy of the intended revision. Use the pinned Lean version and the Python versions in the verification workflow.

```sh
lake build
lake env lean -DwarningAsError=true examples/Logging.lean
lake env lean -DwarningAsError=true examples/Review.lean
python3 -m unittest discover -s tests -v
./truesince verify tests/fixtures/website-evidence.zip
```

Compare the fixture results with the [website example](https://truesince.ai/verification). Each of the three changes must fail and each corresponding fix must pass. Review any change to the format, toolchain or rule semantics before updating the fixture.

Before tagging a release, confirm the CI run is green and inspect the archive for unintentional source, data or credentials. Record the exact revision used for replay. Explain any change to the meaning of a pass in the release notes.
