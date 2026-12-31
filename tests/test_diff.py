from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from tests.support import ROOT, run_cli
from verifier import diff, engine
from verifier.model import Invalid, policy, registry

EX = ROOT / "examples" / "returns"


class PermissionDiff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.build()
        cls.pia = policy((EX / "pia.toml").read_bytes(), registry((EX / "registry.toml").read_bytes()))
        cls.log, cls.crm = cls.pia.approvals

    def test_mixed_changes_have_replayable_witnesses(self):
        with tempfile.TemporaryDirectory() as tmp:
            proof = Path(tmp) / "Diff.lean"
            cmd = ("diff", EX / "pia.toml", EX / "proposed.toml", "--json", "--proof", proof)
            result = run_cli(*cmd)
            self.assertEqual(result.returncode, 1, result.stdout)
            info = json.loads(result.stdout)
            self.assertEqual(info["status"], "MIXED")
            self.assertEqual(info["expansion"]["data"], "Customer.Email")
            self.assertEqual(info["restriction"]["retention_days"], 60)
            self.assertEqual(info["proposed_status"], "draft")
            engine.run("lake", "env", "lean", str(proof))
            original = proof.read_text()
            self.assertEqual(run_cli(*cmd).returncode, 2)
            self.assertEqual(proof.read_text(), original)
            with self.assertRaisesRegex(Invalid, "Lean verification failed"):
                engine.compile_module(original.replace("¬ baseline.Covers expansion", "baseline.Covers expansion"))

    def test_same_permissions_after_splitting_and_merging(self):
        rows = [replace(self.log, id=f"LOG{i}", data=[name]) for i, name in enumerate(self.log.data)]
        split = replace(self.pia, approvals=[self.crm, *rows])
        for a, b in [(self.pia, split), (split, self.pia)]:
            result, proof = diff.compare(a, b)
            self.assertEqual(result["status"], "UNCHANGED")
            self.assertIn("withinScope_iff_limitsCovered", proof)
            self.assertEqual(len(result["changes"]), 3)

    def test_ai_and_retention_limits_are_both_checked(self):
        for updated in (replace(self.log, ai_use="training"), replace(self.log, max_retention_days=15)):
            other = replace(self.pia, approvals=[updated, self.crm])
            self.assertEqual(diff.compare(self.pia, other)[0]["status"], "EXPANDED")
            self.assertEqual(diff.compare(other, self.pia)[0]["status"], "NARROWED")

    def test_two_ceilings_from_different_rows_cannot_be_combined(self):
        before = replace(self.pia, approvals=[self.log, replace(self.log, id="AI", max_retention_days=5,
                                                               ai_use="inference")])
        after = replace(self.pia, approvals=[replace(self.log, ai_use="inference")])
        result, _ = diff.compare(before, after)
        self.assertEqual(result["status"], "EXPANDED")
        self.assertEqual(result["expansion"]["retention_days"], 14)
        self.assertEqual(result["expansion"]["ai_use"], "inference")

    def test_old_policy_must_be_approved(self):
        r = run_cli("diff", EX / "proposed.toml", EX / "pia.toml")
        self.assertEqual(r.returncode, 2)
        self.assertIn("approved", r.stderr)

    def test_identical_and_new_registry_key(self):
        first = EX / "pia.toml"
        self.assertEqual(run_cli("diff", first, first).returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            folder.joinpath("registry.toml").write_text((EX / "registry.toml").read_text() + '\n[data.NewField]\n')
            second = folder / "proposal.toml"
            second.write_text(first.read_text().replace('["Customer.Email"]', '["Customer.Email", "NewField"]'))
            r = run_cli("diff", first, second)
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertIn("Newly allowed · NewField", r.stdout)
