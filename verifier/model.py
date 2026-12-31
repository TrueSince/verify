"""Data-only input boundary. Unknown references and ambiguous values are errors."""
from __future__ import annotations

import difflib
import json
import re
import tomllib
import unicodedata
from dataclasses import dataclass


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def read_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def nonfinite(_):
        raise Invalid("invalid JSON number")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=nonfinite)


def table(value, field):
    require(isinstance(value, dict), f"{field} must be an object")
    return value


def array(value, field, limit=256):
    require(isinstance(value, list) and 0 < len(value) <= limit,
            f"{field} must contain 1–{limit} entries")
    return value


def identifier(value, field, *, label=False):
    pattern = r"[A-Za-z][A-Za-z0-9_.-]{0,95}" if label else r"[A-Za-z][A-Za-z0-9_]{0,63}"
    require(isinstance(value, str) and re.fullmatch(pattern, value, re.ASCII),
            f"invalid identifier in {field}")
    return value


def term(value, field):
    """Catalog keys are human-facing names. They never become raw Lean syntax."""
    require(isinstance(value, str) and 0 < len(value) <= 96 and value == value.strip()
            and unicodedata.normalize("NFC", value) == value
            and value[0].isalnum()
            and all(c.isalnum() or c in " ._:/-()" or unicodedata.category(c) in ("Mn", "Mc")
                    for c in value), f"invalid catalog term in {field}")
    return value


def days(value, field, minimum=0):
    require(type(value) is int and minimum <= value <= 1_000_000,
            f"{field} must be an integer in {minimum}..1000000")
    return value


def choice(value, options, field):
    if isinstance(value, str) and value in options:
        return value
    if not isinstance(value, str) or len(value) > 96:
        raise Invalid(f"expected a known {field} name of up to 96 characters")
    nearby = difflib.get_close_matches(value, options, n=1, cutoff=0.72)
    hint = f" Did you mean {nearby[0]!r}?" if nearby else ""
    raise Invalid(f"unknown {field} {value!r}.{hint}")


def many(values, options, field):
    result = [choice(v, options, field) for v in array(values, field)]
    require(len(result) == len(set(result)), f"duplicate value in {field}")
    return result


UNATTRIBUTED = "unattributed"
AI_USE = ("none", "inference", "training")
BASES = ("consent", "explicit_consent", "contract", "legal_obligation",
         "vital_interests", "public_task", "legitimate_interests")


@dataclass(frozen=True)
class Registry:
    data: dict
    purposes: dict
    recipients: dict
    max_retention_days: int | None
    profile: str
    labels: dict


@dataclass(frozen=True)
class Approval:
    id: str
    data: list[str]
    purposes: list[str]
    recipients: list[str]
    legal_basis: str | None
    max_retention_days: int
    ai_use: str
    section: str | None = None


@dataclass(frozen=True)
class Pia:
    id: str
    approvals: list[Approval]
    status: str


@dataclass(frozen=True)
class Flow:
    data: str
    purpose: str
    recipient: str
    retention_days: int
    ai_use: str
    evidence: list[str]


DIMENSIONS = {"data": "data_label", "purposes": "purpose_label", "recipients": "recipient_label"}
PROFILES = ("example", "coverage")


def registry(raw: bytes) -> Registry:
    obj = tomllib.loads(raw.decode("utf-8"))
    company = table(obj.get("company"), "company")
    profile = choice(company.get("profile", "example"), PROFILES, "company profile")
    fields = {
        "data": {"aliases", "description"},
        "purposes": {"description"},
        "recipients": {"ai_use", "retention_days", "description"},
    }
    company_fields = {"name", "profile"}
    if profile == "example":
        fields["data"].add("sensitivity")
        fields["recipients"].update(("kind", "region", "transfer"))
        company_fields.add("max_retention_days")
    require(set(company) <= company_fields, f"unknown company field for {profile} profile")
    require(set(obj) <= {*fields, "company", "sinks", "labels"}, "unknown registry section")
    for name, allowed in fields.items():
        items = table(obj.get(name), name)
        require(0 < len(items) <= 256, f"{name} needs 1–256 entries")
        for key, value in items.items():
            term(key, name)
            require(set(table(value, name)) <= allowed, f"unknown field in {name}.{key}")
    require(UNATTRIBUTED not in obj["purposes"], "unattributed is a reserved purpose")
    if profile == "example":
        for d in obj["data"].values():
            choice(d.get("sensitivity"), ("standard", "financial", "special", "credential"), "sensitivity")
        for r in obj["recipients"].values():
            choice(r.get("kind"), ("internal", "processor", "ai_provider", "third_party"), "recipient kind")
            choice(r.get("region"), ("eea", "uk", "us", "other"), "region")
            choice(r.get("transfer"), ("none", "adequacy", "dpf", "scc", "bcr"), "transfer")
    for r in obj["recipients"].values():
        choice(r.get("ai_use"), AI_USE, "recipient AI use")
        days(r.get("retention_days"), "recipient retention")
    labels = table(obj.get("labels", {}), "labels")
    require(labels.keys() <= DIMENSIONS.keys(), "unknown label dimension")
    for dim, groups in labels.items():
        require(len(table(groups, dim)) <= 256, "too many labels")
        for group, members in groups.items():
            term(group, dim)
            many(members, obj[dim], f"members of {dim} label {group}")
    cap = days(company.get("max_retention_days"), "company retention", 1) if profile == "example" else None
    return Registry(obj["data"], obj["purposes"], obj["recipients"], cap, profile, labels)


def label_members(reg, dim, name):
    groups = reg.labels.get(dim, {})
    return groups[choice(name, groups, f"{dim} label")]


def _dimension(a, reg, dim):
    field = DIMENSIONS[dim]
    if field not in a:
        return many(a.get(dim), getattr(reg, dim), f"approval {a['id']} {dim}")
    # A retired key may be absent from the new catalog. Compare the snapshot
    # to the validated label before attempting a lookup of individual members.
    entries = [term(v, dim) for v in array(a.get(dim), "approval " + dim)]
    reviewed = set(entries)
    require(len(entries) == len(reviewed), f"duplicate value in approval {dim}")
    current = set(label_members(reg, dim, a[field]))
    if current != reviewed:
        section = f" §{a['section']}" if "section" in a else ""
        changes = [f"{a['id']}{section} · {field} {a[field]!r} membership changed."]
        for action, values in (("Added", current - reviewed), ("Removed", reviewed - current)):
            if values:
                changes.append(f"{action} {', '.join(sorted(values))}.")
        raise Invalid(" ".join([*changes, "Review the contract again."]))
    return entries


def policy(raw: bytes, reg: Registry, *, allow_draft=False) -> Pia:
    obj = tomllib.loads(raw.decode("utf-8"))
    require(set(obj) <= {"pia", "approvals", "code"}, "unknown policy section")
    meta = table(obj.get("pia"), "pia")
    require(set(meta) <= {"id", "title", "prose", "status", "profile", "source_sha256"}, "unknown policy field")
    require(meta.get("profile", "example") == reg.profile, "policy and registry profiles must match")
    if "source_sha256" in meta:
        require(isinstance(meta["source_sha256"], str) and re.fullmatch("[0-9a-f]{64}", meta["source_sha256"]),
                "invalid source digest")
    require(set(table(obj.get("code", {}), "code")) <= {"purposes"}, "unknown code field")
    status = meta.get("status")
    require(status == "approved" or (allow_draft and status == "draft"),
            "the policy must be marked approved")
    approvals = []
    seen = set()
    for row in array(obj.get("approvals"), "approvals"):
        a = table(row, "approval")
        require(set(a) <= {*Approval.__annotations__, *DIMENSIONS.values()}, "unknown approval field")
        if "section" in a:
            term(a["section"], "section")
        name = identifier(a.get("id"), "approval", label=True)
        require(name not in seen, f"duplicate approval ID {name}")
        seen.add(name)
        basis = a.get("legal_basis")
        if basis is not None or reg.profile == "example":
            choice(basis, BASES, "legal basis")
        approvals.append(Approval(
            name, *(_dimension(a, reg, dim) for dim in DIMENSIONS), basis,
            days(a.get("max_retention_days"), "approval retention"),
            choice(a.get("ai_use"), AI_USE, "approval AI use"), a.get("section")))
    return Pia(identifier(meta.get("id"), "pia", label=True), approvals, status)


def observations(values, reg: Registry) -> list[Flow]:
    flows = []
    for idx, row in enumerate(array(values, "flows", 1000)):
        where = f"flows[{idx}]"
        f = table(row, where)
        missing = Flow.__annotations__.keys() - f.keys()
        extra = f.keys() - Flow.__annotations__.keys()
        if missing or extra:
            details = []
            if missing:
                details.append("missing " + ", ".join(sorted(missing)))
            if extra:
                details.append("unexpected " + ", ".join(repr(k[:96]) for k in sorted(extra)[:5]))
            raise Invalid(f"{where} · " + " · ".join(details))
        recipient = choice(f["recipient"], reg.recipients, where + ".recipient")
        facts = reg.recipients[recipient]
        retention = days(f["retention_days"], where + ".retention_days")
        ai_use = choice(f["ai_use"], AI_USE, where + ".ai_use")
        for key in ("retention_days", "ai_use"):
            require(f[key] == facts[key], f"{where}.{key} {f[key]!r} contradicts declared recipient settings"
                    f" for {recipient!r} ({facts[key]!r})")
        evidence = array(f["evidence"], where + ".evidence", 64)
        for n, loc in enumerate(evidence):
            require(isinstance(loc, str) and re.fullmatch(r"[A-Za-z0-9_./-]{1,220}:[1-9][0-9]{0,8}", loc),
                    f"{where}.evidence[{n}] requires a relative path:line")
            require(not loc.startswith("/") and ".." not in loc.split("/"), f"{where}.evidence[{n}] invalid path")
        flows.append(Flow(choice(f["data"], reg.data, where + ".data"),
                          choice(f["purpose"], [*reg.purposes, UNATTRIBUTED], where + ".purpose"),
                          recipient, retention, ai_use, evidence))
    return flows
