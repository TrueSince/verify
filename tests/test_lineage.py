"""The two export formats describe the same two fields sent to a support log."""
import json
from pathlib import Path
import tempfile
import unittest

from tests.support import ROOT, run_cli
from verifier import lineage
from verifier.model import registry


SAMPLES = ROOT / "examples/lineage"
POLICY = ROOT / "examples/returns"
REG = registry((POLICY / "registry.toml").read_bytes())
OL = (SAMPLES / "openlineage.jsonl").read_bytes()
CSV = (SAMPLES / "databricks.csv").read_bytes()


def convert(raw, fmt="openlineage"):
    routes = lineage.mapping((SAMPLES / f"{fmt}.toml").read_bytes(), fmt, REG)
    return lineage.convert(raw, Path("inputs/export"), fmt, routes, REG)


class Lineage(unittest.TestCase):
    def test_equivalent_fields_keep_export_locations(self):
        event = convert(OL)
        rows = convert(CSV, "databricks")
        self.assertEqual([f.pop("evidence") for f in rows], [["inputs/export:2"], ["inputs/export:3"]])
        self.assertEqual([f.pop("evidence") for f in event], [["inputs/export:1"]] * 2)
        self.assertEqual(event, rows)
        self.assertEqual([f["data"] for f in event], ["Orders.ID", "Customer.Email"])
        self.assertEqual(event[1]["retention_days"], 14)
        self.assertEqual(convert(OL + OL)[3]["evidence"], ["inputs/export:2"])

    def test_no_silent_omissions_or_unknown_transforms(self):
        for token, replacement in [(b"COMPLETE", b"START"), (b"copy_debug_fields", b"other"),
                                   (b"columnLineage", b"other"), (b"IDENTITY", b"MASKED"),
                                   (b"DIRECT", b"INDIRECT"), (b"false", b"true"),
                                   (b"transformations", b"legacy"), (b"raw.returns", b"other"),
                                   (b'"field":"email"', b'"field":"other"'),
                                   (b'"fields":', b'"dataset":[{}],"fields":'),
                                   (b'"fields":', b'"fields":{},"fields":')]:
            with self.subTest(token=token), self.assertRaises(ValueError):
                convert(OL.replace(token, replacement, 1))
        event = json.loads(OL)
        facets = event["outputs"][0]["facets"]
        facets["schema"] = {"fields": [{"name": "order_id"}, {"name": "email"}, {"name": "phone"}]}
        with self.assertRaisesRegex(ValueError, "disagree"):
            convert(json.dumps(event).encode())

    def test_csv_validates_header_and_every_row(self):
        for raw in (b"", CSV.splitlines()[0], CSV.replace(b"entity_id", b"workspace_id"),
                    CSV.replace(b"JOB,42", b"JOB,"), CSV + b"bad,row\n",
                    CSV.replace(b",email\n", b",token\n"), CSV.replace(b"820,", b"821,")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                convert(raw, "databricks")

    def test_reject_mapping_ambiguity_and_bad_taxonomy(self):
        raw = (SAMPLES / "openlineage.toml").read_bytes()
        for variant in (raw + raw, raw.replace(b"Customer.Email", b"Unknown"),
                        raw.replace(b"job =", b"extra = true\njob ="),
                        raw.replace(b'"warehouse", ', b"")):
            with self.assertRaises(ValueError):
                lineage.mapping(variant, "openlineage", REG)

    def test_cli_import_and_check(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "flows.json"
            args = ("import-lineage", "examples/lineage/databricks.csv", "--format", "databricks",
                    "--mapping", SAMPLES / "databricks.toml", "--registry", POLICY / "registry.toml",
                    "--out", path, "--json")
            result = run_cli(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["observations"], 2)
            self.assertEqual(run_cli(*args).returncode, 2)
            check = run_cli("check", path, "--registry", POLICY / "registry.toml",
                            "--policy", POLICY / "pia.toml")
            self.assertEqual(check.returncode, 1, check.stderr)
            self.assertIn("databricks.csv:3", check.stdout)
            self.assertIn("Customer.Email", check.stdout)

    def test_error_after_valid_event_does_not_write_partial_export(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "events.jsonl"
            path.write_bytes(OL + OL.replace(b"email", b"other"))
            result = run_cli("import-lineage", path.name, "--format", "openlineage",
                             "--mapping", SAMPLES / "openlineage.toml",
                             "--registry", POLICY / "registry.toml",
                             "--out", "flows.json", "--json", cwd=temp)
            self.assertEqual(result.returncode, 2)
            self.assertIn("line 2", json.loads(result.stdout)["error"])
            self.assertFalse(path.with_name("flows.json").exists())
