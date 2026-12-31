"""Use the trusted local Lean project. Never invoke Lake inside a supplied archive."""
from dataclasses import asdict
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import review
from .model import Invalid, require
from .render import emit_inputs, flow_literal, website_source

ROOT = Path(__file__).resolve().parents[1]
PREBUILT = os.environ.get("TRUESINCE_PREBUILT") == "1"
PREFIX = "PIAC-JSON "


def run(*cmd):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise Invalid(f"could not run {cmd[0]} (check Elan and the pinned Lean toolchain)") from e
    if proc.returncode:
        msg = (proc.stdout + proc.stderr).strip().replace(str(ROOT), ".")
        raise Invalid(f"Lean verification failed: {msg[:900]}")
    return proc.stdout


def build():
    if not PREBUILT:
        run("lake", "build", "FormalPia")


def module_name(pia, label):
    return "PIAC." + re.sub("[^A-Za-z0-9]", "_", pia.id) + "_" + label


def compile_module(source):
    with tempfile.TemporaryDirectory(prefix="truesince-") as folder:
        filename = Path(folder) / "Replay.lean"
        filename.write_text(source, encoding="utf-8")
        command = ["lean"] if PREBUILT else ["lake", "env", "lean"]
        return run(*command, "-DwarningAsError=true", str(filename))


def _eval(source):
    out = compile_module(source)
    reports = [json.loads(line[len(PREFIX):]) for line in out.splitlines() if line.startswith(PREFIX)]
    require(len(reports) == 1, "expected exactly one Lean report")
    report = reports[0]
    if any(line.startswith(review.PREFIX) for line in out.splitlines()):
        report["review"] = review.parse(out, report["flow_count"])
    return report


def check(reg, pia, flows, *, label="case", expected_source=None, facts=None):
    """Rebuild the report, then make Lean's kernel check both decisions.

    A negative result has its own proof. A failed Lean process is always an error.
    Label is fixed by this package, never a filename from the archive.
    """
    require(re.fullmatch(r"[a-z][a-z_]{0,60}", label), "invalid case label")
    require(pia.status == "approved", "the policy must be marked approved")
    ns = module_name(pia, label)
    if expected_source is not None:
        require(website_source(reg, pia, flows, ns) == expected_source,
                f"{label}: generated Lean disagrees with inputs")
    header = emit_inputs(reg, pia, flows, ns)
    if facts is not None:
        header += review.definitions(facts, len(flows))
    end = f"end {ns}\n"
    report = _eval(header + end)
    require(report["flow_count"] == len(flows) and report["pia"] == pia.id, "unexpected Lean report")
    require(report["compliant"] == (not report["violations"]), "inconsistent violation report")
    if reg.profile == "coverage":
        require(report["well_formed"] is None and report["rules"] == [], "unexpected policy verdict")
    else:
        require(report["well_formed"] == all(r["ok"] for r in report["rules"]), "inconsistent rule report")
    proof = header
    for name, prop, value in (
        ("policy", "pia.WellFormed ctx", report["well_formed"]),
        ("coverage", "Compliant pia flows", report["compliant"]),
    ):
        if value is None:
            continue
        proposition = prop if value else f"¬ ({prop})"
        proof += f"theorem {name}_result : {proposition} := by decide +kernel\n"
    # Construct the claimed list strictly from validated observations. The kernel
    # checks the entire ordered list, including evidence and duplicate occurrences.
    expected = []
    pending = iter(report["violations"])
    finding = next(pending, None)
    for flow in flows:
        if finding == {**asdict(flow), "evidence": ", ".join(flow.evidence)}:
            expected.append(flow_literal(flow))
            finding = next(pending, None)
    require(finding is None, "unrecognized violation in Lean report")
    items = ",\n".join(expected)
    proof += f"theorem exact_violations : violations pia flows = [\n{items}\n] := by rfl\n"
    if facts is not None:
        require("review" in report, "missing evidence decisions")
        proof += review.theorems(report["review"])
    proof += end
    require(_eval(proof) == report, "Lean output changed during proof verification")
    return report, proof


def summary(report):
    return {
        "pia": report["pia"],
        "certified": report["well_formed"] is not False and report["compliant"],
        "theorems": {"pia_well_formed": report["well_formed"], "system_compliant": report["compliant"]},
        "violations": report["violations"],
        "failed_rules": [r for r in report["rules"] if not r["ok"]],
    }
