"""End-to-end contract authoring from a reviewed decision table."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

from verifier import authoring, engine, review
from verifier.model import Invalid, observations, policy, read_json, registry

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "returns"
PIA = EX / "assessment.md"
CSV = EX / "decisions.csv"
CATALOG = (EX / "registry.toml").read_bytes()
CONTRACT = (EX / "pia.toml").read_bytes()


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "truesince"), *args], capture_output=True,
                          text=True, cwd=ROOT, timeout=180)


class Authoring(unittest.TestCase):
    def setUp(self):
        self.reg = registry(CATALOG)

    def test_both_formats_round_trip(self):
        for path in (PIA, CSV):
            with self.subTest(path=path):
                source = path.read_bytes()
                raw = authoring.draft(source, path, "RET-42", self.reg)
                result = authoring.readback(raw, self.reg, source)
                self.assertEqual(result["status"], "draft")
                self.assertTrue(result["source_matches"])
                self.assertEqual(result["approvals"], authoring.readback(CONTRACT, self.reg)["approvals"])
                self.assertEqual(result["approvals"][0]["labels"], {"data": "Support / references"})
                self.assertEqual(result["approvals"][0]["section"], "3.1")
                with self.assertRaisesRegex(Invalid, "approved"):
                    policy(raw, self.reg)
                if path == PIA:
                    self.assertEqual(raw.replace(b'"draft"', b'"approved"'), CONTRACT)

    def test_readback_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "pia.draft.toml"
            args = ("draft", PIA, "--out", dest, "--id", "RET-42", "--json")
            first = cli(*args)
            self.assertEqual(first.returncode, 0, first.stderr + first.stdout)
            self.assertEqual(json.loads(first.stdout)["status"], "draft")
            result = cli("readback", dest, "--registry", EX / "registry.toml", "--source", PIA)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Review all 2 combinations", result.stdout)
            self.assertEqual(cli("check", EX / "fixed.json", "--policy", dest).returncode, 2)
            dest.write_bytes(b"leave this alone")
            self.assertEqual(cli(*args).returncode, 2)
            self.assertEqual(dest.read_bytes(), b"leave this alone")

    def test_source_and_permissions_checked_independently(self):
        with self.assertRaisesRegex(Invalid, "changed since drafting"):
            authoring.readback(CONTRACT, self.reg, PIA.read_bytes() + b"\n")
        for before, after in [(b' = 14', b' = 365'), (b'3.2', b'3.1'),
                              (b'["Returns CRM"]', b'["Returns CRM", "Support logs / EU"]'),
                              (b'data_label = "Support / references"\n', b'')]:
            with self.subTest(after=after), self.assertRaisesRegex(Invalid, "differ"):
                authoring.readback(CONTRACT.replace(before, after), self.reg, PIA.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edited.toml"
            path.write_bytes(CONTRACT.replace(b' = 14', b' = 365'))
            result = cli("check", EX / "fixed.json", "--policy", path, "--source", PIA)
            self.assertEqual(result.returncode, 2)
            self.assertIn("differ", result.stderr)

    def test_group_drift_cannot_silently_expand_permissions(self):
        for changed in (b'"Orders.ID"', b'"Orders.ID", "Returns.CaseID", "Customer.Email"'):
            reg = registry(CATALOG.replace(b'"Orders.ID", "Returns.CaseID"', changed))
            with self.assertRaisesRegex(Invalid, "membership changed"):
                policy(CONTRACT, reg)
        reordered = registry(CATALOG.replace(b'"Orders.ID", "Returns.CaseID"', b'"Returns.CaseID", "Orders.ID"'))
        self.assertTrue(authoring.readback(CONTRACT, reordered, PIA.read_bytes())["source_matches"])

    def test_label_diff_when_a_catalog_key_is_retired(self):
        changed = CATALOG.replace(b"Returns.CaseID", b"Returns.Reference")
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "registry.toml"
            catalog.write_bytes(changed)
            for cmd, path in (("readback", EX / "pia.toml"), ("check", EX / "fixed.json")):
                result = cli(cmd, path, "--registry", catalog, "--source", PIA, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(json.loads(result.stdout)["error"],
                                 "LOG §3.1 · data_label 'Support / references' membership changed. "
                                 "Added Returns.Reference. Removed Returns.CaseID. Review the contract again.")

    def test_referenced_purpose_and_recipient_groups_are_pinned(self):
        catalog = CATALOG + b'''
[labels.purposes]
"Support purposes" = ["Troubleshoot returns"]
[labels.recipients]
"Log sinks" = ["Support logs / EU"]
'''
        src = CSV.read_bytes().replace(b'Troubleshoot returns,Support logs / EU',
                                       b'@Support purposes,@Log sinks')
        reg = registry(catalog)
        raw = authoring.draft(src, CSV, "RET-42", reg).replace(b'"draft"', b'"approved"')
        self.assertEqual(policy(raw, reg).approvals, policy(CONTRACT, self.reg).approvals)
        for original, addition, field in [(b'Troubleshoot returns', b'Contact customer', 'purpose_label'),
                                          (b'Support logs / EU', b'Returns CRM', 'recipient_label')]:
            changed = catalog.replace(b'= ["' + original + b'"]',
                                      b'= ["' + original + b'", "' + addition + b'"]')
            with self.assertRaisesRegex(Invalid, field + ".*Added " + addition.decode()):
                policy(raw, registry(changed))

    def test_snapshot_duplicates_cannot_hide_in_a_set(self):
        bad = CONTRACT.replace(b'["Orders.ID",', b'["Orders.ID", "Orders.ID",')
        with self.assertRaisesRegex(Invalid, "duplicate value"):
            policy(bad, self.reg)

    def test_diagnostic_identifies_the_input_and_suggests_a_catalog_term(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "typo.json"
            path.write_bytes((EX / "fixed.json").read_bytes().replace(b"Contact customer", b"Contact costumer"))
            result = cli("check", path, "--policy", EX / "pia.toml", "--registry", EX / "registry.toml", "--json")
            self.assertEqual(result.returncode, 2)
            msg = json.loads(result.stdout)
            self.assertEqual(msg["file"], str(path))
            self.assertIn("flows[1].purpose", msg["error"])
            self.assertIn("Did you mean 'Contact customer'?", msg["error"])

    def test_missing_and_extra_fields_are_identified(self):
        row = read_json((EX / "fixed.json").read_bytes())[0]
        row["retention"] = row.pop("retention_days")
        with self.assertRaisesRegex(Invalid, "missing retention_days.*unexpected 'retention'"):
            observations([row], self.reg)

    def test_show_full_cross_product(self):
        reg = registry(CATALOG + b'''
[labels.purposes]
Both = ["Troubleshoot returns", "Contact customer"]
[labels.recipients]
Tools = ["Returns CRM", "Support logs / EU"]
''')
        src = CSV.read_bytes().replace(b'Troubleshoot returns,Support logs / EU', b'@Both,@Tools')
        raw = authoring.draft(src, CSV, "RET-42", reg)
        row = authoring.readback(raw, reg, src)["approvals"][0]
        self.assertEqual(row["combinations"], 8)
        self.assertEqual(row["labels"]["recipients"], "Tools")

    def test_bad_decisions_never_become_approvals(self):
        for before, after in [(b'@Support / references', b'@Unknown'), (b'Customer.Email', b'*'),
                              (b'LOG', b'CRM'), (b'14', b''), (b'14', b'probably 30'),
                              (b'ai_use', b'ai_allowed'), (b'none', b'no'), (b'3.1', b'')]:
            with self.subTest(after=after), self.assertRaises(Invalid):
                authoring.draft(CSV.read_bytes().replace(before, after), CSV, "RET-42", self.reg)
        for bad in (b"Approved for support.", PIA.read_bytes() * 2, PIA.read_bytes().replace(b'| LOG', b'LOG')):
            with self.assertRaises(Invalid):
                authoring.draft(bad, PIA, "RET-42", self.reg)

    def test_profile_is_explicit_on_both_sides(self):
        default = registry((ROOT / "examples/support-agent/registry.toml").read_bytes())
        for raw, reg in [(CONTRACT, default), (CONTRACT.replace(b'profile = "coverage"\n', b''), self.reg)]:
            with self.assertRaisesRegex(Invalid, "profiles"):
                policy(raw, reg)
        for bad in [CATALOG.replace(b'coverage', b'custom'), CATALOG.replace(b'profile', b'max_retention_days = 10\nprofile'),
                    CATALOG.replace(b'[data."Orders.ID"]', b'[data."Orders.ID"]\nsensitivity = "standard"'),
                    CATALOG.replace(b"Orders.ID", b"Orders\\nID"), CATALOG.replace(b'labels.data', b'labels.typo'),
                    CATALOG.replace(b'"Orders.ID",', b'"Unknown",')]:
            with self.assertRaises(Invalid):
                registry(bad)

    def test_default_profile_still_requires_basis(self):
        reg = registry((ROOT / "examples/support-agent/registry.toml").read_bytes())
        row = "A2,3.2,account_id,operations_debugging,datadog,15,none"
        for suffix, extra in (("", ""), (",legal_basis", ",legitimate_interests")):
            source = (",".join(authoring.HEADERS) + suffix + "\n" + row + extra).encode()
            if not suffix:
                with self.assertRaisesRegex(Invalid, "legal basis"):
                    authoring.draft(source, CSV, "Test", reg)
            else:
                raw = authoring.draft(source, CSV, "Test", reg)
                self.assertEqual(tomllib.loads(raw.decode())["pia"]["profile"], "example")


class CheckCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.build()

    def test_changed_log_and_reviewed_fix(self):
        failed = cli("check", EX / "change.json", "--source", PIA)
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertIn("returns.ts:42  Customer.Email → Support logs / EU", failed.stdout)
        self.assertIn("LOG allows Orders.ID, Returns.CaseID · up to 14 days · no AI use · §3.1", failed.stdout)
        report = json.loads(cli("check", EX / "change.json", "--json").stdout)
        self.assertEqual(report["violations"][0]["candidates"], [{"id": "LOG", "section": "3.1"}])
        with tempfile.TemporaryDirectory() as tmp:
            proof = Path(tmp) / "Coverage.lean"
            fixed = cli("check", EX / "fixed.json", "--source", PIA, "--proof", proof, "--json")
            self.assertEqual(fixed.returncode, 0, fixed.stderr + fixed.stdout)
            report = json.loads(fixed.stdout)
            self.assertEqual(report["profile"], "coverage")
            self.assertIsNone(report["theorems"]["pia_well_formed"])
            self.assertTrue(report["source_matches"] and report["theorems"]["system_compliant"])
            self.assertNotIn("policy_result", proof.read_text())
            self.assertIn("coverage_result", proof.read_text())
            engine.run("lake", "env", "lean", str(proof))

    def test_catalog_terms_round_trip_through_lean(self):
        def localize(raw):
            return raw.replace(b"Customer.Email", "顧客.Référence".encode())
        reg = registry(localize(CATALOG))
        pia = policy(localize(CONTRACT), reg)
        flows = observations(read_json(localize((EX / "change.json").read_bytes())), reg)
        report, _ = engine.check(reg, pia, flows)
        self.assertEqual([v["data"] for v in report["violations"]], ["顧客.Référence"])

    def test_missing_basis_never_clears_an_applicable_review(self):
        reg = registry(CATALOG)
        row = read_json((EX / "fixed.json").read_bytes())[0]
        row["review"] = {"gdpr_special": {"approval": "LOG", "article_9": "a", "ref": "Sample"},
                         "ccpa_sale_sharing": {"excluded_by": "Scope1"},
                         "hipaa_agreement": {"excluded_by": "Scope2"}}
        rows, facts = review.split([row])
        report, _ = engine.check(reg, policy(CONTRACT, reg), observations(rows, reg), facts=facts)
        self.assertEqual(report["review"]["decision"], "review")
        self.assertEqual(report["review"]["results"][0]["gdpr_special"], "review")
