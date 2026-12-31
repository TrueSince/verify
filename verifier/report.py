"""Attach reviewer context to checked findings and render CLI output."""
import shlex

from . import engine, review


def show_init(result, directory, prefix):
    print(f"Created a fictional {result['sample']} project in {directory}. Replace the sample before real use.")
    for name, outcome in (("flows.json", "passes"), ("change.json", "flags email")):
        print(f"  {shlex.join([*prefix, 'check', str(directory / name)])}  # {outcome}")


def show_bundle(result):
    for record in result["cases"]:
        show(record, record["case"])
    print("Reproduced all six reports, including the three expected failures.")


def check_result(checked, profile, pia, flows, *, source_matched):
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
    result.update(status=status, profile=profile, flow_count=len(flows),
                  certified=status == "PASS", review=extra)
    if source_matched:
        result["source_matches"] = True
    annotate(result, pia)
    return result


def annotate(result, pia):
    for finding in result["violations"]:
        finding["candidates"] = [
            {"id": a.id, "section": a.section} for a in pia.approvals
            if finding["recipient"] in a.recipients and finding["purpose"] in a.purposes
        ]


def explain(finding, approvals):
    """Show the relevant contract rows. Only Lean decides coverage."""
    candidates = [approvals[row["id"]] for row in finding["candidates"]]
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
    approvals = {a.id: a for a in pia.approvals} if pia else {}
    for finding in record["violations"]:
        print(f"  {finding['evidence']}  {finding['data']} → {finding['recipient']}"
              f" ({finding['purpose']})")
        if pia:
            explain(finding, approvals)
    for rule in record["failed_rules"]:
        print(f"  {rule['approval']}  {rule['rule']}")


def show_check(result, pia, flows):
    show(result, pia=pia)
    if not result["review"]:
        print("Contract only. Use --review for additional evidence checks.")
        return
    for row in result["review"]["results"]:
        flow = flows[row["flow_index"]]
        for key in review.KEYS:
            if row[key] != "clear":
                print(f"  {flow.evidence[0]}  {flow.data} → {flow.recipient}  {key}  {row[key].upper()}")
    print("Lean checked the contract and three evidence checks per flow.")
