"""CLI for checking declared flows and reproducing TrueSince evidence."""
import argparse
import json
import sys
import zipfile
import zlib
from pathlib import Path

from . import authoring, bundle, engine, review
from .model import observations, policy, read_json, registry, require


def load(path):
    with path.open("rb") as stream:
        raw = stream.read(bundle.LIMIT + 1)
    require(len(raw) <= bundle.LIMIT, "input exceeds 2 MiB")
    return raw


def explain(finding, pia):
    """Show the relevant contract rows. Only Lean decides coverage."""
    candidates = [a for a in pia.approvals
                  if finding["recipient"] in a.recipients and finding["purpose"] in a.purposes]
    if not candidates:
        print("    No approval pairs this recipient with this purpose.")
    limits = {"none": "no AI use", "inference": "inference only", "training": "training permitted"}
    for a in candidates:
        section = f" · §{a.section}" if a.section else ""
        print(f"    {a.id} allows {', '.join(a.data)} · up to {a.max_retention_days} days"
              f" · {limits[a.ai_use]}{section}")


def show(record, name=None, pia=None):
    status = record.get("status") or ("PASS" if record["certified"] else "FAIL")
    heading = name or record["pia"]
    suffix = ""
    if record.get("review"):
        decisions = [row[key] for row in record["review"]["results"] for key in review.KEYS]
        suffix = f"  ·  {decisions.count('block')} blocked  ·  {decisions.count('review')} pending"
    rules = (f"{len(record['failed_rules'])} rules failed" if record['theorems']['pia_well_formed'] is not None
             else "coverage only · policy rules skipped")
    print(f"{status}  {heading}  ·  {record['flow_count']} flows  ·  "
          f"{len(record['violations'])} uncovered  ·  {rules}{suffix}")
    for finding in record["violations"]:
        print(f"  {finding['evidence']}  {finding['data']} → {finding['recipient']}"
              f" ({finding['purpose']})")
        if pia:
            explain(finding, pia)
    for rule in record["failed_rules"]:
        print(f"  {rule['approval']}  {rule['rule']}")


def parser():
    ap = argparse.ArgumentParser(prog="truesince", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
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
    check.add_argument("--proof", type=Path, help="write a replayable Lean proof to a new file")
    check.add_argument("--review", action="store_true",
                       help="require a scope decision or evidence for three additional checks per flow")
    verify = sub.add_parser("verify", help="reproduce all six reports in a TrueSince demo ZIP")
    verify.add_argument("archive", type=Path)
    for cmd in (draft, readback, check, verify):
        cmd.add_argument("--json", action="store_true", help="emit JSON for CI")
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command in ("draft", "readback"):
            drafting = args.command == "draft"
            path = args.source if drafting else args.contract
            reg = registry(load(args.registry or path.with_name("registry.toml")))
            raw = load(path)
            if drafting:
                contract = authoring.draft(raw, path, args.id, reg)
                require(len(contract) <= bundle.LIMIT, "expanded contract exceeds 2 MiB")
                out = args.out or path.with_name("pia.draft.toml")
                result = authoring.readback(contract, reg, raw)
                with out.open("xb") as target:
                    target.write(contract)
                result["output"] = str(out)
            else:
                result = authoring.readback(raw, reg, load(args.source) if args.source else None)
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
            else:
                if drafting:
                    print(f"Wrote {out}")
                authoring.describe(result)
            return 0
        if args.command == "check":
            reg = registry(load(args.registry or args.flows.with_name("registry.toml")))
            raw = load(args.policy or args.flows.with_name("pia.toml"))
            pia = policy(raw, reg)
            if args.source:
                authoring.readback(raw, reg, load(args.source))
            rows = read_json(load(args.flows))
            facts = None
            if args.review:
                rows, facts = review.split(rows)
            flows = observations(rows, reg)
            engine.build()
            report, proof = engine.check(reg, pia, flows, facts=facts)
            result = {**engine.summary(report), "flow_count": len(flows)}
            extra = report.get("review")
            status = "PASS" if result["certified"] else "FAIL"
            if extra:
                if extra["decision"] == "block":
                    status = "FAIL"
                elif extra["decision"] == "review" and status != "FAIL":
                    status = "REVIEW"
            result.update(status=status, profile=reg.profile, certified=status == "PASS", review=extra)
            if args.source:
                result["source_matches"] = True
            if args.proof:
                with args.proof.open("x", encoding="utf-8") as target:
                    target.write(proof)
            if args.json:
                print(json.dumps(result))
            else:
                show(result, pia=pia)
                if extra:
                    for row in extra["results"]:
                        flow = flows[row["flow_index"]]
                        for key in review.KEYS:
                            if row[key] != "clear":
                                print(f"  {flow.evidence[0]}  {flow.data} → {flow.recipient}"
                                      f"  {key}  {row[key].upper()}")
                    print("Lean checked the contract and three evidence checks per flow.")
                else:
                    print("Contract only. Use --review for additional evidence checks.")
            return {"PASS": 0, "FAIL": 1, "REVIEW": 3}[status]

        engine.build()
        results = bundle.verify(args.archive)
        if args.json:
            print(json.dumps({"reproduced": True, "cases": results}))
        else:
            for record in results:
                show(record, record["case"])
            print("Reproduced all six reports, including the three expected failures.")
        return 0
    except (ValueError, OSError, KeyError, TypeError, OverflowError, RecursionError,
            zipfile.BadZipFile, zlib.error, EOFError) as exc:
        reason = str(exc) if not isinstance(exc, KeyError) else f"missing input {exc}"
        if args.json:
            print(json.dumps({"error": reason}))
        else:
            print(f"ERROR  {reason}", file=sys.stderr)
        return 2
