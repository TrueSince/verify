"""Translate an explicit decision table into a draft and restate its scope."""
import csv
import hashlib
import io
import json
import re
import tomllib
from pathlib import Path

from .model import DIMENSIONS, Invalid, array, label_members, policy, require

HEADERS = ["approval", "section", "data", "purpose", "recipient", "max_retention_days", "ai_use"]
BEGIN = "<!-- truesince:begin -->"
END = "<!-- truesince:end -->"


def decision_rows(raw, suffix):
    text = raw.decode("utf-8-sig")
    if suffix == ".csv":
        try:
            reader = csv.reader(io.StringIO(text, newline=""), strict=True)
            rows = [[cell.strip() for cell in row] for row in reader if row]
        except csv.Error as exc:
            raise Invalid(f"invalid CSV: {exc}") from exc
    else:
        require(suffix == ".md", "supply a Markdown PIA or a decision CSV")
        lines = [line.strip() for line in text.splitlines()]
        require(lines.count(BEGIN) == lines.count(END) == 1 and lines.index(BEGIN) < lines.index(END),
                "expected one marked decision table. See examples/returns/assessment.md")
        rows = []
        for line in lines[lines.index(BEGIN) + 1:lines.index(END)]:
            if not line:
                continue
            require(line.startswith("|") and line.endswith("|"), "unexpected text inside decision table")
            rows.append([cell.strip() for cell in line[1:-1].split("|")])
        require(len(rows) >= 3 and len(rows[1]) == len(rows[0])
                and all(re.fullmatch(":?-{3,}:?", cell) for cell in rows[1]),
                "expected one Markdown table with a header separator")
        del rows[1]
    require(rows and rows[0] in (HEADERS, HEADERS + ["legal_basis"]),
            "expected these columns in order: " + ", ".join(HEADERS) + " [, legal_basis]")
    header = rows[0]
    for number, cells in enumerate(array(rows[1:], "decisions"), 1):
        require(len(cells) == len(header) and all(cells), f"decision {number}: missing or extra value")
        yield dict(zip(header, cells))


def _assignment(key, value):
    # All serializable values here are integers, strings and lists of strings.
    return key + " = " + json.dumps(value, ensure_ascii=False)


def _permissions(raw, suffix, reg):
    for i, row in enumerate(decision_rows(raw, suffix), 1):
        fields = {"id": row["approval"], "section": row["section"]}
        for dim, column in zip(DIMENSIONS, ("data", "purpose", "recipient")):
            name = row[column]
            if name.startswith("@"):
                fields[DIMENSIONS[dim]] = name[1:]
                fields[dim] = label_members(reg, dim, name[1:])
            else:
                fields[dim] = [name]
        require(re.fullmatch("[0-9]{1,7}", row["max_retention_days"]),
                f"decision {i}: expected an explicit day limit")
        fields["max_retention_days"] = int(row["max_retention_days"])
        fields["ai_use"] = row["ai_use"]
        if "legal_basis" in row:
            fields["legal_basis"] = row["legal_basis"]
        yield fields


def draft(raw, filename, pia_id, reg):
    """Expand a named label exactly once. Always emit an unapproved contract."""
    meta = {"id": pia_id, "profile": reg.profile, "status": "draft", "prose": filename.name,
            "source_sha256": hashlib.sha256(raw).hexdigest()}
    lines = ["[pia]", *(_assignment(k, v) for k, v in meta.items())]
    for fields in _permissions(raw, filename.suffix.lower(), reg):
        lines.extend(["", "[[approvals]]", *(_assignment(k, v) for k, v in fields.items())])
    result = ("\n".join(lines) + "\n").encode()
    policy(result, reg, allow_draft=True)
    return result


def _normalized(rows):
    # Formatting and membership order do not change permission. Preserve duplicate rows.
    return sorted(({**r, **{dim: sorted(r[dim]) for dim in DIMENSIONS}} for r in rows),
                  key=lambda r: r["id"])


def readback(raw, reg, source=None):
    pia = policy(raw, reg, allow_draft=True)
    obj = tomllib.loads(raw.decode())
    meta = obj["pia"]
    if source is not None:
        require(meta.get("source_sha256") == hashlib.sha256(source).hexdigest(),
                "source missing a recorded digest or changed since drafting")
        require(isinstance(meta.get("prose"), str), "missing source filename")
        expected = _permissions(source, Path(meta["prose"]).suffix.lower(), reg)
        require(_normalized(expected) == _normalized(obj["approvals"]),
                "contract permissions differ from the source decision table")
    entries = []
    for a, row in zip(pia.approvals, obj["approvals"], strict=True):
        labels = {dim: row[key] for dim, key in DIMENSIONS.items() if key in row}
        entries.append({"id": a.id, "section": row.get("section"), "data": a.data,
                        "purposes": a.purposes, "recipients": a.recipients,
                        "combinations": len(a.data) * len(a.purposes) * len(a.recipients),
                        "max_retention_days": a.max_retention_days, "ai_use": a.ai_use,
                        "legal_basis": a.legal_basis, "labels": labels})
    return {"pia": pia.id, "status": pia.status, "profile": reg.profile,
            "source_matches": True if source is not None else None, "approvals": entries}


def describe(result):
    if "output" in result:
        print(f"Wrote {result['output']}")
    print(f"{result['pia']}  ·  {result['status'].upper()}  ·  {result['profile']} profile")
    if result["source_matches"]:
        print("Source digest and decision table match the contract.")
    limits = {"none": "no AI use", "inference": "inference at most", "training": "training allowed"}
    for row in result["approvals"]:
        section = f"  §{row['section']}" if row["section"] else ""
        print(f"\n{row['id']}{section}")
        print(f"  {', '.join(row['data'])} → {', '.join(row['recipients'])}")
        print(f"  For {', '.join(row['purposes'])} · up to {row['max_retention_days']} days"
              f" · {limits[row['ai_use']]}")
        if row["legal_basis"]:
            print("  Declared basis · " + row["legal_basis"])
        for dim, group in row["labels"].items():
            print(f"  {dim.capitalize()} label · {group}")
        if row["combinations"] > 1:
            print(f"  Review all {row['combinations']} combinations in this approval.")
    if result["status"] == "draft":
        print("\nReadback only. Compare every permission to the PIA before approval.")
    else:
        print("\nReadback only. Use 'truesince check' to verify observed flows.")
