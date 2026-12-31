"""CLI for checking declared flows and reproducing TrueSince evidence."""
import argparse
import json
import shlex
import sys
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path

from . import authoring, bundle, diff, engine, report, review
from .model import observations, policy, read_json, registry, require


def load(path):
    with path.open("rb") as stream:
        raw = stream.read(bundle.LIMIT + 1)
    require(len(raw) <= bundle.LIMIT, "input exceeds 2 MiB")
    return raw


def parser():
    ap = argparse.ArgumentParser(prog="truesince", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="create a working project with fictional returns data")
    init.add_argument("directory", type=Path, nargs="?", default=Path("privacy"),
                      help="project directory (default: privacy)")
    draft = sub.add_parser("draft", help="turn a marked PIA table or a decision CSV into draft TOML")
    draft.add_argument("source", type=Path)
    draft.add_argument("--id", required=True, help="PIA identifier")
    draft.add_argument("--out", type=Path, help="new file, default: pia.draft.toml beside the source")
    readback = sub.add_parser("readback", help="inspect the scope of a draft or approved contract")
    readback.add_argument("contract", type=Path)
    for cmd in (draft, readback):
        cmd.add_argument("--registry", type=Path, help="default: registry.toml beside the input")
    check = sub.add_parser("check", help="check observed flows against an approved contract")
    for cmd in (readback, check):
        cmd.add_argument("--source", type=Path, help="check the source digest and exact decision table")
    check.add_argument("flows", type=Path, help="JSON array of observations")
    check.add_argument("--registry", type=Path, help="default: registry.toml beside the observations")
    check.add_argument("--policy", type=Path, help="default: pia.toml beside the observations")
    compare = sub.add_parser("diff", help="compare an approved baseline with a proposed policy")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("proposed", type=Path)
    compare.add_argument("--registry", type=Path, help="shared registry (default: beside each contract)")
    for cmd in (check, compare):
        cmd.add_argument("--proof", type=Path, help="write a replayable Lean proof to a new file")
    check.add_argument("--review", action="store_true",
                       help="require a scope decision or evidence for three additional checks per flow")
    verify = sub.add_parser("verify", help="reproduce all six reports in a TrueSince demo ZIP")
    verify.add_argument("archive", type=Path)
    for cmd in (init, draft, readback, check, compare, verify):
        cmd.add_argument("--json", action="store_true", help="emit JSON for CI")
    return ap


@contextmanager
def input_file(path):
    """Attach file context without changing the underlying validation message."""
    try:
        yield
    except ValueError as exc:
        if getattr(exc, "path", None) is None:
            exc.path = path
        raise


def read_registry(path, explicit):
    path = explicit or path.with_name("registry.toml")
    with input_file(path):
        return registry(load(path))


def init(args):
    directory = args.directory
    sample = engine.ROOT / "examples" / "returns"
    # Keep one tested example as the template. Copy only these tracked inputs.
    files = {directory / name: load(sample / name) for name in
             ("registry.toml", "pia.toml", "assessment.md", "change.json")}
    files[directory / "flows.json"] = load(sample / "fixed.json")
    for path in files:
        require(not (path.exists() or path.is_symlink()), f"refusing to overwrite {path}")
    directory.mkdir(parents=True, exist_ok=True)
    for path, raw in files.items():
        with path.open("xb") as stream:
            stream.write(raw)
    if not args.json:
        print(f"Created a fictional returns project in {directory}. Replace the sample before real use.")
        prefix = [] if engine.PREBUILT else [sys.argv[0]]
        for name, outcome in (("flows.json", "passes"), ("change.json", "flags email")):
            print(f"  {shlex.join([*prefix, 'check', str(directory / name)])}  # {outcome}")
    return {"sample": "returns", "files": [str(path) for path in files]}, 0


def draft(args):
    path = args.source
    reg = read_registry(path, args.registry)
    with input_file(path):
        raw = load(path)
        contract = authoring.draft(raw, path, args.id, reg)
        result = authoring.readback(contract, reg, raw)
    out = args.out or path.with_name("pia.draft.toml")
    require(len(contract) <= bundle.LIMIT, "expanded contract exceeds 2 MiB")
    with out.open("xb") as stream:
        stream.write(contract)
    result["output"] = str(out)
    return result, 0


def readback(args):
    reg = read_registry(args.contract, args.registry)
    with input_file(args.contract):
        return authoring.readback(load(args.contract), reg, load(args.source) if args.source else None), 0


def write_proof(path, proof):
    if path:
        with path.open("x", encoding="utf-8") as target:
            target.write(proof)


def compare(args):
    baseline = read_registry(args.baseline, args.registry)
    proposed = read_registry(args.proposed, args.registry)
    require(baseline.profile == proposed.profile, "compare contracts with the same profile")
    with input_file(args.baseline):
        old = policy(load(args.baseline), baseline)
    with input_file(args.proposed):
        new = policy(load(args.proposed), proposed, allow_draft=True)
    engine.build()
    result, proof = diff.compare(old, new)
    write_proof(args.proof, proof)
    if not args.json:
        diff.describe(result)
    return result, int(result["expansion"] is not None)


def check(args):
    reg = read_registry(args.flows, args.registry)
    path = args.policy or args.flows.with_name("pia.toml")
    with input_file(path):
        raw = load(path)
        pia = policy(raw, reg)
        if args.source:
            authoring.readback(raw, reg, load(args.source))
    with input_file(args.flows):
        rows = read_json(load(args.flows))
        rows, facts = review.split(rows) if args.review else (rows, None)
        flows = observations(rows, reg)
    engine.build()
    checked, proof = engine.check(reg, pia, flows, facts=facts)
    result = engine.summary(checked)
    extra = checked.get("review")
    status = "PASS" if result["certified"] else "FAIL"
    if extra:
        for row in extra["results"]:
            row["evidence"] = flows[row["flow_index"]].evidence
        if extra["decision"] == "block":
            status = "FAIL"
        elif extra["decision"] == "review" and status == "PASS":
            status = "REVIEW"
    result.update(status=status, profile=reg.profile, flow_count=len(flows),
                  certified=status == "PASS", review=extra)
    if args.source:
        result["source_matches"] = True
    report.annotate(result, pia)
    write_proof(args.proof, proof)
    if not args.json:
        report.show_check(result, pia, flows)
    return result, {"PASS": 0, "FAIL": 1, "REVIEW": 3}[status]


def verify(args):
    engine.build()
    results = bundle.verify(args.archive)
    if not args.json:
        for record in results:
            report.show(record, record["case"])
        print("Reproduced all six reports, including the three expected failures.")
    return {"reproduced": True, "cases": results}, 0


def main(argv=None):
    args = parser().parse_args(argv)
    commands = {"init": init, "check": check, "diff": compare, "draft": draft,
                "readback": readback, "verify": verify}
    try:
        result, code = commands[args.command](args)
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        elif args.command in ("draft", "readback"):
            if "output" in result:
                print(f"Wrote {result['output']}")
            authoring.describe(result)
        return code
    except (ValueError, OSError, KeyError, TypeError, OverflowError, RecursionError,
            zipfile.BadZipFile, zlib.error, EOFError) as exc:
        reason = str(exc) if not isinstance(exc, KeyError) else f"missing input {exc}"
        path = getattr(exc, "path", None)
        if args.json:
            error = {"error": reason}
            if path:
                error["file"] = str(path)
            print(json.dumps(error))
        else:
            context = f"{path} · " if path else ""
            print(f"ERROR  {context}{reason}", file=sys.stderr)
        return 2
