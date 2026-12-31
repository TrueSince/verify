"""Compare permission sets. Python proposes certificates, Lean checks both directions."""
from dataclasses import asdict
from itertools import product

from . import engine, render
from .model import AI_USE, DIMENSIONS, Flow, require


def _changes(old, new):
    before = {a.id: a for a in old.approvals}
    after = {a.id: a for a in new.approvals}
    for name in sorted(before.keys() | after.keys()):
        left, right = before.get(name), after.get(name)
        changes = {}
        for key in (*DIMENSIONS, "max_retention_days", "ai_use", "legal_basis", "section"):
            a, b = getattr(left, key, None), getattr(right, key, None)
            if key in DIMENSIONS:
                a, b = set(a or ()), set(b or ())
                if a != b:
                    changes[key] = {"added": sorted(b - a), "removed": sorted(a - b)}
            elif a != b:
                changes[key] = {"before": a, "after": b}
        if changes:
            kind = "added" if not left else "removed" if not right else "modified"
            yield {"id": name, "kind": kind, "fields": changes}


def _direction(source, target, left, right, label):
    """Prefer the cheap row proof. Search only unmatched rows at their ceilings."""
    direct = True
    budget = 20000
    for a in source.approvals:
        candidates = [b for b in target.approvals
                      if a.max_retention_days <= b.max_retention_days
                      and AI_USE.index(a.ai_use) <= AI_USE.index(b.ai_use)]
        if any(all(set(getattr(a, key)) <= set(getattr(b, key)) for key in DIMENSIONS)
               for b in candidates):
            continue
        direct = False
        for d, p, r in product(a.data, a.purposes, a.recipients):
            budget -= 1
            require(budget >= 0, "comparison exceeded 20000 combinations in unmatched rows")
            if any(d in b.data and p in b.purposes and r in b.recipients for b in candidates):
                continue
            flow = Flow(d, p, r, a.max_retention_days, a.ai_use, [a.id])
            example = asdict(flow)
            del example["evidence"]
            example["approval"] = a.id
            proof = (f"def {label} : Flow D P R :=\n{render.flow_literal(flow)}\n"
                     f"theorem {label}_witness : {left}.Covers {label} ∧ ¬ {right}.Covers {label} "
                     ":= by decide +kernel\n")
            return example, proof

    if direct:
        reason = "Pia.withinScope_of_narrower"
    else:
        reason = f"(Pia.withinScope_iff_limitsCovered {left} {right}).mpr"
    return None, (f"theorem no_{label} : {left}.WithinScope {right} :=\n"
                  f"  {reason} (by decide +kernel)\n")


def compare(old, new):
    require(old.status == "approved", "the baseline must be approved")
    added, forward = _direction(new, old, "proposed", "baseline", "expansion")
    removed, reverse = _direction(old, new, "baseline", "proposed", "restriction")
    proof = render.comparison(old, new) + forward + reverse + "end TrueSinceDiff\n"
    engine.compile_module(proof)
    if added:
        status = "MIXED" if removed else "EXPANDED"
    else:
        status = "NARROWED" if removed else "UNCHANGED"
    return {"baseline": old.id, "proposed": new.id, "proposed_status": new.status,
            "status": status, "changes": list(_changes(old, new)),
            "expansion": added, "restriction": removed}, proof


def describe(result):
    print(f"{result['status']}  {result['baseline']} → {result['proposed']} ({result['proposed_status']})")
    for row in result["changes"]:
        print(f"  {row['id']}  {row['kind']}")
        for key, delta in row["fields"].items():
            if key in DIMENSIONS:
                for sign, action in (("-", "removed"), ("+", "added")):
                    if delta[action]:
                        print(f"    {sign} {key}  {', '.join(delta[action])}")
            else:
                before, after = delta["before"], delta["after"]
                print(f"    {key}  {before if before is not None else '—'} → {after if after is not None else '—'}")
    for key, label in (("expansion", "Newly allowed"), ("restriction", "No longer allowed")):
        flow = result[key]
        if flow:
            print(f"  {label} · {flow['data']} → {flow['recipient']} ({flow['purpose']})"
                  f" · {flow['retention_days']} days · AI use {flow['ai_use']} · {flow['approval']}")
    print("Permission scope only. Review any expansion before approval.")
