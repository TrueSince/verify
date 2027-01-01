"""CLI for checking declared flows and reproducing TrueSince evidence."""
import argparse
import json
import sys
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path

from . import authoring, bundle, diff, engine, lineage, report, review
from .model import observations, policy, read_json, registry, require


def load(path):
    with path.open("rb") as stream:
        raw = stream.read(bundle.LIMIT + 1)
    require(len(raw) <= bundle.LIMIT, "input exceeds 2 MiB")
    return raw


def parser():
    ap = argparse.ArgumentParser(prog="truesince", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    def add(name, handler, help_text):
        cmd = sub.add_parser(name, help=help_text)
        cmd.set_defaults(handler=handler)
        cmd.add_argument("--json", action="store_true", help="emit JSON for CI")
        return cmd

    start = add("init", init, "create a working project with fictional returns data")
    start.add_argument("directory", type=Path, nargs="?", default=Path("privacy"),
                       help="project directory (default: privacy)")

    create = add("draft", draft, "turn a marked PIA table or a decision CSV into draft TOML")
    create.add_argument("source", type=Path)
    create.add_argument("--id", required=True, help="PIA identifier")
    create.add_argument("--out", type=Path, help="new file, default: pia.draft.toml beside the source")

    inspect = add("readback", readback, "inspect the scope of a draft or approved contract")
    inspect.add_argument("contract", type=Path)

    convert = add("import-lineage", import_lineage, "convert a column lineage export into observations")
    convert.add_argument("export", type=Path, help="workspace-relative export path used for evidence")
    convert.add_argument("--format", choices=lineage.FORMATS, required=True)
    convert.add_argument("--mapping", type=Path, required=True, help="reviewed TOML column mappings")
    convert.add_argument("--registry", type=Path, help="default: registry.toml beside the mapping")
    convert.add_argument("--out", type=Path, required=True, help="new JSON file for check")

    check_flows = add("check", check, "check observed flows against an approved contract")
    check_flows.add_argument("flows", type=Path, help="JSON array of observations")
    check_flows.add_argument("--policy", type=Path, help="default: pia.toml beside the observations")
    check_flows.add_argument("--review", action="store_true", help="run three extra evidence checks per flow")

    compare_policies = add("diff", compare, "compare an approved baseline with a proposed policy")
    compare_policies.add_argument("baseline", type=Path)
    compare_policies.add_argument("proposed", type=Path)

    replay = add("verify", verify, "reproduce all six reports in a TrueSince demo ZIP")
    replay.add_argument("archive", type=Path)

    for cmd in (create, inspect, check_flows, compare_policies):
        cmd.add_argument("--registry", type=Path, help="default: registry.toml beside each input")
    for cmd in (inspect, check_flows):
        cmd.add_argument("--source", type=Path, help="check the source digest and exact decision table")
    for cmd in (check_flows, compare_policies):
        cmd.add_argument("--proof", type=Path, help="write a replayable Lean proof to a new file")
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


def emit(args, result, describe, *context):
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        describe(result, *context)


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
    emit(args, {"sample": "returns", "files": [str(path) for path in files]},
         report.show_init, directory, [] if engine.PREBUILT else [sys.argv[0]])
    return 0


def draft(args):
    path = args.source
    reg = read_registry(path, args.registry)
    with input_file(path):
        raw = load(path)
        contract = authoring.draft(raw, path, args.id, reg)
        require(len(contract) <= bundle.LIMIT, "expanded contract exceeds 2 MiB")
        result = authoring.readback(contract, reg, raw)
    out = args.out or path.with_name("pia.draft.toml")
    with out.open("xb") as stream:
        stream.write(contract)
    result["output"] = str(out)
    emit(args, result, authoring.describe)
    return 0


def import_lineage(args):
    reg = read_registry(args.mapping, args.registry)
    with input_file(args.mapping):
        routes = lineage.mapping(load(args.mapping), args.format, reg)
    with input_file(args.export):
        rows = lineage.convert(load(args.export), args.export, args.format, routes, reg)
        raw = (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        require(len(raw) <= bundle.LIMIT, "observations exceed 2 MiB")
    with args.out.open("xb") as stream:
        stream.write(raw)
    if args.json:
        print(json.dumps({"output": str(args.out), "observations": len(rows)}))
    else:
        print(f"Wrote {len(rows)} observations to {args.out}. Run check to verify them.")
    return 0


def readback(args):
    reg = read_registry(args.contract, args.registry)
    with input_file(args.contract):
        source = load(args.source) if args.source else None
        result = authoring.readback(load(args.contract), reg, source)
    emit(args, result, authoring.describe)
    return 0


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
    emit(args, result, diff.describe)
    return int(result["expansion"] is not None)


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
    result = report.check_result(checked, reg.profile, pia, flows, source_matched=bool(args.source))
    write_proof(args.proof, proof)
    emit(args, result, report.show_check, pia, flows)
    return {"PASS": 0, "FAIL": 1, "REVIEW": 3}[result["status"]]


def verify(args):
    engine.build()
    results = bundle.verify(args.archive)
    emit(args, {"reproduced": True, "cases": results}, report.show_bundle)
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.handler(args)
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
