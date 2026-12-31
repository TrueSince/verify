from contextlib import redirect_stdout
from io import StringIO
import unittest

from integrations.github import annotate, command, error, path


class GitHubAction(unittest.TestCase):
    def test_flags_are_separate_arguments(self):
        env = {"TS_FLOWS": "-flows.json", "TS_POLICY": "review folder/pia.toml",
               "TS_REGISTRY": "data/registry.toml", "TS_SOURCE": "PIA.md", "TS_REVIEW": "true"}
        self.assertEqual(command(env), ["check", "--json", "--policy=review folder/pia.toml",
                                       "--registry=data/registry.toml", "--source=PIA.md",
                                       "--review", "--", "-flows.json"])
        with self.assertRaises(ValueError):
            command({**env, "TS_REVIEW": "yes"})

    def test_workspace_relative_paths(self):
        for bad in ("", "../elsewhere", "/etc/other", "dir/../../file", "x\ny"):
            with self.assertRaises(ValueError):
                path(bad)

    def test_annotation_points_at_first_evidence_and_section(self):
        finding = {"data": "email", "recipient": "logger", "purpose": "debugging",
                   "candidates": [{"id": "A2", "section": "3.2"}],
                   "evidence": "main.py:16, util.py:10"}
        report = {"status": "FAIL", "profile": "coverage", "pia": "Returns", "flow_count": 1,
                  "violations": [finding], "failed_rules": []}
        with redirect_stdout(StringIO()) as out:
            annotate(report, "src")
        text = out.getvalue()
        self.assertIn("file=src/main.py,line=16::", text)
        self.assertIn("Review A2 §3.2", text)
        self.assertEqual(text.count("::error "), 1)

    def test_untrusted_input_cannot_start_a_second_workflow_command(self):
        with redirect_stdout(StringIO()) as out:
            error("bad%0A\r\n::warning::injected", ("folder,with:punctuation", 9))
        self.assertEqual(out.getvalue().splitlines(), [
            "::error title=TrueSince,file=folder%2Cwith%3Apunctuation,line=9::bad%250A%0D%0A::warning::injected"])
