# Security

Please report a vulnerability privately through the **Security** tab on the official GitHub repository. Use a minimal, fictional reproducer. Omit personal data, real policy files, environment variables and keys. Avoid posting details of an unpatched vulnerability in a public issue.

We focus on the current main branch. Relevant problems include accepting an incorrect proof, treating an incomplete check as a pass, and executing code from a supplied archive.

Run this verifier from a trusted checkout. The ZIP command reads data only. Running Lake inside an untrusted archive, compiling a Lean file supplied by someone else or running a downloaded project can execute code. Keep untrusted input processing separate from privileged credentials.

See the [verification boundary](docs/verification.md) for assumptions about scanner coverage, evidence authenticity and the toolchain.
