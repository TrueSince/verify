"""Replay the six reports in the published PIA-142 demonstration ZIP."""
import hashlib
import json
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from . import engine
from .model import observations, policy, read_json, registry, require, table

CASES = {
    "email": ("email", "datadog", "operations_debugging"),
    "ip": ("ip_address", "datadog", "operations_debugging"),
    "billing": ("card_last4", "anthropic", "support_automation"),
}
FILES = ("support_agent.py", "storage.py", "clients.py", "models.py")
LIMIT = 2 * 1024 * 1024


def expected_members():
    expected = {"README.md", "lean-toolchain", "lakefile.toml", "lake-manifest.json",
                "FormalPia.lean", "FormalPia/Core.lean", "FormalPia/Rules.lean",
                "FormalPia/Report.lean", "registry.toml", "pia.md"}
    for case in CASES:
        expected.add(f"{case}.toml")
        for phase in ("change", "fixed"):
            label = f"{case}_{phase}"
            expected.update(f"{label}/{name}" for name in FILES)
            expected.update((f"Generated/PIA_142_{label}.lean", f"results/{label}.json"))
    return expected


def _read(zipfile):
    """Read bounded bytes. No extraction, imports, subprocesses or build files from the ZIP."""
    members = {}
    total = 0
    entries = zipfile.infolist()
    require(len(entries) <= 100, "too many ZIP members")
    for item in entries:
        name = item.filename
        path = PurePosixPath(name)
        require(name == item.orig_filename and not path.is_absolute() and ".." not in path.parts and "\\" not in name
                and str(path) == name, "invalid ZIP member name")
        require(name not in members, "duplicate ZIP member")
        require(item.compress_type in (ZIP_DEFLATED, ZIP_STORED) and not item.flag_bits & 1,
                "unsupported ZIP encoding")
        require(item.file_size <= LIMIT, "ZIP member too large")
        total += item.file_size
        require(total <= 4 * LIMIT, "unpacked ZIP too large")
        members[name] = zipfile.read(item)
    require(members.keys() == expected_members(), "unexpected or missing PIA-142 demo files")
    return members


def _case(blobs, case, phase):
    label = f"{case}_{phase}"
    record = table(read_json(blobs[f"results/{label}.json"]), label)
    inputs = table(record.get("inputs"), "inputs")
    paths = {f"{label}/{name}": f"{label}/{name}" for name in FILES}
    paths.update({"registry.toml": "registry.toml", f"{case}.toml": f"{case}.toml",
                  "generated_lean": f"Generated/PIA_142_{label}.lean"})
    require(inputs.keys() == paths.keys(), f"{label}: unexpected input manifest")
    for key, name in paths.items():
        require(hashlib.sha256(blobs[name]).hexdigest() == inputs[key],
                f"{label}: input hash mismatch for {key}")
    require(record.get("source") == blobs[f"{label}/support_agent.py"].decode(),
            f"{label}: displayed source mismatch")
    reg = registry(blobs["registry.toml"])
    require(reg.profile == "example", "unexpected website profile")
    pia = policy(blobs[f"{case}.toml"], reg)
    require(pia.id == "PIA-142", "not a PIA-142 demo")
    flows = observations(record.get("flows"), reg)
    for f in flows:
        for loc in f.evidence:
            file, line = loc.rsplit(":", 1)
            require(file in FILES and int(line) <= len(blobs[f"{label}/{file}"].splitlines()),
                    f"{label}: invalid source location")
    report, _ = engine.check(reg, pia, flows, label=label, expected_source=blobs[paths["generated_lean"]])
    for key, value in engine.summary(report).items():
        # JSON equality must distinguish false from 0, true from 1.
        require(json.dumps(record.get(key), sort_keys=True) == json.dumps(value, sort_keys=True),
                f"{label}: reported {key} disagrees with Lean")
    actual = [(v["data"], v["recipient"], v["purpose"]) for v in report["violations"]]
    require(report["well_formed"] and actual == ([CASES[case]] if phase == "change" else []),
            f"{label}: unexpected demonstration outcome")
    return {"case": label, **engine.summary(report), "flow_count": len(flows)}


def verify(path):
    require(path.stat().st_size <= 4 * LIMIT, "ZIP too large")
    with ZipFile(path) as archive:
        blobs = _read(archive)
    return [_case(blobs, case, phase) for case in CASES for phase in ("change", "fixed")]
