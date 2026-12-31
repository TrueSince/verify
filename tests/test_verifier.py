import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from verifier import bundle, engine
from verifier.model import Invalid, observations, policy, read_json, registry

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "support-agent"
ZIP = ROOT / "tests" / "fixtures" / "website-evidence.zip"


def run_cli(*argv, cwd=ROOT):
    return subprocess.run([sys.executable, str(ROOT / "truesince"), *argv], cwd=cwd, capture_output=True,
                          text=True, timeout=180, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


class NewProject(unittest.TestCase):
    def test_scaffold_works_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("init", "--json", cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(len(json.loads(result.stdout)["files"]), 5)
            for name, code in (("flows", 0), ("change", 1)):
                run = run_cli("check", f"privacy/{name}.json", "--source", "privacy/assessment.md", cwd=tmp)
                self.assertEqual(run.returncode, code, run.stderr + run.stdout)

    def test_init_refuses_collision_before_writing_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "my project"
            folder.mkdir()
            existing = folder / "flows.json"
            existing.write_text("keep me")
            result = run_cli("init", folder, cwd=tmp)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(existing.read_text(), "keep me")
            self.assertEqual(list(folder.iterdir()), [existing])


class DataBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry((EX / "registry.toml").read_bytes())
        cls.policy = (EX / "pia.toml").read_bytes()
        cls.sample = read_json((EX / "fixed.json").read_bytes())[0]

    def test_invalid_flows_never_pass_by_default(self):
        for diff in ({"ai_use": "none"}, {"retention_days": 1}, {"retention_days": True},
                     {"purpose": "unknown"}, {"extra": "unrecognized"}, {"data": "made_up"},
                     {"evidence": ["../../x.py:2"]}, {"evidence": ["x.py:1\n#eval bad"]}):
            with self.subTest(diff=diff), self.assertRaises(Invalid):
                observations([{**self.sample, **diff}], self.reg)
        for empty in ([], {}, None):
            with self.assertRaises(Invalid):
                observations(empty, self.reg)

    def test_invalid_policy_cannot_be_approved(self):
        for before, after in [(b'"approved"', b'"draft"'), (b'"A2"', b'"A1"'),
                              (b'"operations_debugging"', b'"bogus"'),
                              (b'max_retention_days = 15', b'max_retention_days = true'),
                              (b'"A1"', b'"A1; end"')]:
            with self.subTest(after=after), self.assertRaises(Invalid):
                policy(self.policy.replace(before, after), self.reg)

    def test_duplicate_keys_and_nonfinite_numbers_rejected(self):
        for bad in (b'{"a": 1, "a": 2}', b'{"x":NaN}'):
            with self.assertRaises(Invalid):
                read_json(bad)

    def test_unknown_policy_constraints_rejected(self):
        with self.assertRaisesRegex(Invalid, "unknown policy section"):
            policy(self.policy + b'\n[prohibited]\npurposes = ["marketing"]\n', self.reg)
        with self.assertRaisesRegex(Invalid, "unknown field"):
            registry((EX / "registry.toml").read_bytes().replace(
                b"[data.email]", b"[data.email]\nnever_log = true"))

    def test_invalid_zip_member_is_never_extracted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "untrusted.zip"
            with ZipFile(path, "w") as z:
                z.writestr("../unexpected-file", "x")
            with self.assertRaisesRegex(Invalid, "member name"):
                bundle.verify(path)
            self.assertFalse((Path(tmp).parent / "unexpected-file").exists())

    def test_no_arbitrary_case_names(self):
        with self.assertRaises(Invalid):
            engine.check(None, None, [], label="name\n#eval invalid")


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.build()
        with ZipFile(ZIP) as archive:
            cls.bundle = bundle._read(archive)

    def test_real_website_bundle(self):
        r = run_cli("verify", ZIP, "--json")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        cases = json.loads(r.stdout)["cases"]
        self.assertEqual(len(cases), 6)
        self.assertEqual(sum(c["certified"] for c in cases), 3)
        self.assertEqual({v["data"] for c in cases for v in c["violations"]},
                         {"email", "card_last4", "ip_address"})

    def test_tampered_python_input(self):
        bad = {**self.bundle, "email_change/storage.py": b"changed"}
        with self.assertRaisesRegex(Invalid, "hash mismatch"):
            bundle._case(bad, "email", "change")

    def test_tampered_pass_claim(self):
        name = "results/email_change.json"
        row = read_json(self.bundle[name])
        row["certified"] = True
        with self.assertRaisesRegex(Invalid, "certified disagrees"):
            bundle._case({**self.bundle, name: json.dumps(row).encode()}, "email", "change")

    def test_dropped_observation_does_not_match_generated_lean(self):
        name = "results/email_change.json"
        row = read_json(self.bundle[name])
        row["flows"].pop()
        with self.assertRaisesRegex(Invalid, "generated Lean disagrees"):
            bundle._case({**self.bundle, name: json.dumps(row).encode()}, "email", "change")

    def test_rewritten_lean_is_never_run_even_with_updated_hash(self):
        import hashlib
        name = "results/email_change.json"
        source = "Generated/PIA_142_email_change.lean"
        row = read_json(self.bundle[name])
        changed = self.bundle[source] + b'\n#eval IO.println "wrong"\n'
        row["inputs"]["generated_lean"] = hashlib.sha256(changed).hexdigest()
        with patch.object(engine, "_eval", side_effect=AssertionError("unexpected execution")):
            with self.assertRaisesRegex(Invalid, "generated Lean disagrees"):
                bundle._case({**self.bundle, source: changed, name: json.dumps(row).encode()},
                             "email", "change")

    def test_failure_has_a_replayable_negative_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            proof = Path(tmp) / "Replay.lean"
            r = run_cli("check", EX / "change.json", "--proof", proof, cwd=tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("support_agent.py:16", r.stdout)
            self.assertIn("A2 allows account_id, ip_address", r.stdout)
            self.assertIn("theorem exact_violations", proof.read_text())
            self.assertIn("¬ (Compliant pia flows)", proof.read_text())
            self.assertIn('"compliant": false', engine.run("lake", "env", "lean", str(proof)))

    def test_pass(self):
        r = run_cli("check", EX / "fixed.json", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(json.loads(r.stdout)["certified"])

    def test_policy_rule_is_separate_from_flow_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pia.toml"
            path.write_text((EX / "pia.toml").read_text().replace("days = 15", "days = 366"))
            r = run_cli("check", EX / "fixed.json", "--policy", path, "--json")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            result = json.loads(r.stdout)
            self.assertTrue(result["theorems"]["system_compliant"])
            self.assertEqual(result["failed_rules"][0]["rule"], "retention_bounded")

    def test_invalid_input_is_an_error_not_a_policy_failure(self):
        r = run_cli("check", EX / "missing.json", "--json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("error", json.loads(r.stdout))

    def test_no_extra_build_scripts_in_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "extra.zip"
            with ZipFile(path, "w") as z:
                for name, blob in self.bundle.items():
                    z.writestr(name, blob)
                z.writestr("lakefile.lean", "unexpected file")
            with self.assertRaisesRegex(Invalid, "unexpected or missing"):
                bundle.verify(path)

    def test_compiler_error_never_counts_as_a_violation(self):
        with patch.object(engine, "build", side_effect=Invalid("toolchain unavailable")):
            import contextlib
            import io
            from verifier.cli import main
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = main(["check", str(EX / "change.json"), "--json"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output.getvalue()), {"error": "toolchain unavailable"})

    def test_generic_policy_with_lean_keywords_and_repeated_findings(self):
        reg = registry(b"""
[company]
max_retention_days = 90
[data.theorem]
sensitivity = "standard"
[data.name]
sensitivity = "standard"
[purposes.where]
[recipients.end]
kind = "internal"
region = "eea"
transfer = "none"
retention_days = 8
ai_use = "none"
""")
        pia = policy(b"""
[pia]
id = "Test-1"
status = "approved"
[[approvals]]
id = "A"
data = ["theorem"]
purposes = ["where"]
recipients = ["end"]
legal_basis = "contract"
max_retention_days = 8
ai_use = "none"
""", reg)
        allowed = {"data": "theorem", "purpose": "where", "recipient": "end",
                   "retention_days": 8, "ai_use": "none", "evidence": ["lookup.go:5"]}
        other = {**allowed, "data": "name"}
        orphan = {**allowed, "purpose": "unattributed"}
        flows = observations([other, allowed, orphan, other], reg)
        report, proof = engine.check(reg, pia, flows)
        self.assertEqual([f["data"] for f in report["violations"]], ["name", "theorem", "name"])
        self.assertIn("exact_violations", proof)
        self.assertFalse(report["compliant"])

    def test_kernel_rejects_an_incorrect_list_even_with_the_right_pass_fail(self):
        reg = registry((EX / "registry.toml").read_bytes())
        pia = policy((EX / "pia.toml").read_bytes(), reg)
        flows = observations(read_json((EX / "change.json").read_bytes()), reg)
        report, proof = engine.check(reg, pia, flows)
        self.assertFalse(report["compliant"])
        before, marker, claimed = proof.partition("theorem exact_violations")
        self.assertIn(".item_email", claimed)
        wrong = before + marker + claimed.replace(".item_email", ".item_account_id")
        with self.assertRaisesRegex(Invalid, "Lean verification failed"):
            engine._eval(wrong)

    def test_proof_write_never_replaces_an_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "previous.lean"
            out.write_text("previous proof")
            result = run_cli("check", EX / "fixed.json", "--proof", out)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(out.read_text(), "previous proof")

    def test_documented_adapter_contract(self):
        guide = (ROOT / "docs" / "input-format.md").read_text()
        fixtures = re.findall(r"## (\w+\.\w+)\n\n```\w+\n(.*?)```", guide, re.DOTALL)
        self.assertEqual(len(fixtures), 3)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, contents in fixtures:
                (folder / name).write_text(contents)
            good = run_cli("check", "flows.json", cwd=folder)
            self.assertEqual(good.returncode, 0, good.stderr + good.stdout)
            path = folder / "flows.json"
            path.write_text(path.read_text().replace('"account_id"', '"email"'))
            result = run_cli("check", "flows.json", cwd=folder)
            self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
            self.assertIn("A1 allows account_id", result.stdout)
            path.write_text(path.read_text().replace("14", "30"))
            result = run_cli("check", "flows.json", cwd=folder)
            self.assertEqual(result.returncode, 2)
            self.assertIn("contradicts declared recipient settings", result.stderr)


class ReviewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex = ROOT / "examples" / "reviews"
        cls.rows = read_json((cls.ex / "change.json").read_bytes())

    def test_contextual_decisions_are_proven_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Proof.lean"
            r = run_cli("check", self.ex / "change.json", "--review", "--proof", path, "--json")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            result = json.loads(r.stdout)
            self.assertTrue(all(result["theorems"].values()))
            self.assertEqual(result["status"], "FAIL")
            self.assertFalse(result["certified"])
            rows = result["review"]["results"]
            self.assertEqual(rows[0]["gdpr_special"], "review")
            self.assertEqual(rows[1]["ccpa_sale_sharing"], "block")
            self.assertEqual(rows[2]["hipaa_agreement"], "block")
            source = path.read_text()
            self.assertIn("theorem one_review_per_flow", source)
            self.assertIn("theorem exact_assessments", source)
            self.assertIn("Review.combine assessments = .block", source)
            engine.run("lake", "env", "lean", str(path))
            claimed = source.replace("Review.combine assessments = .block",
                                     "Review.combine assessments = .clear")
            with self.assertRaisesRegex(Invalid, "Lean verification failed"):
                engine._eval(claimed)

    def test_omitted_reviews_need_attention(self):
        r = run_cli("check", EX / "fixed.json", "--review", "--json")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["status"], "REVIEW")
        self.assertFalse(data["certified"])
        self.assertEqual(len(data["review"]["results"]), 9)

    def test_complete_review_and_suppression_of_opted_out_flow(self):
        r = run_cli("check", self.ex / "fixed.json", "--review", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        result = json.loads(r.stdout)
        self.assertEqual(result["review"]["decision"], "clear")
        self.assertTrue(result["certified"])
        self.assertEqual(result["flow_count"], 2)

    def test_review_metadata_cannot_be_silently_ignored(self):
        r = run_cli("check", self.ex / "fixed.json", "--json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("error", json.loads(r.stdout))

    def test_only_whitelisted_review_facts_are_rendered(self):
        from verifier import review
        for invalid in [{"gdpr_special": {"approval": "A1", "article_9": "k", "ref": "ref"}},
                        {"gdpr_special": {"excluded_by": "scope\n#eval invalid"}},
                        {"ccpa_sale_sharing": {"opted_out": 0, "ref": "ref"}},
                        {"hipaa_agreement": {"in_force": "yes", "ref": "ref"}},
                        {"unknown": None}]:
            with self.subTest(invalid=invalid), self.assertRaises(Invalid):
                review.split([{"review": invalid}])

    def test_other_approval_cannot_supply_evidence(self):
        from verifier import review
        row = self.rows[0]
        data = {**row["review"], "gdpr_special": {"approval": "A2", "article_9": "b", "ref": "Ref"}}
        values, facts = review.split([{**row, "review": data}])
        reg = registry((self.ex / "registry.toml").read_bytes())
        pia = policy((self.ex / "pia.toml").read_bytes(), reg)
        report, _ = engine.check(reg, pia, observations(values, reg), facts=facts)
        self.assertEqual(report["review"]["decision"], "block")
