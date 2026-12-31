"""Data-only input boundary. Unknown references and ambiguous values are errors."""
from __future__ import annotations

import json
import re
import tomllib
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


def days(value, field, minimum=0):
    require(type(value) is int and minimum <= value <= 1_000_000,
            f"{field} must be an integer in {minimum}..1000000")
    return value


def choice(value, options, field):
    require(isinstance(value, str) and value in options, f"unknown {field}")
    return value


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
    max_retention_days: int


@dataclass(frozen=True)
class Approval:
    id: str
    data: list[str]
    purposes: list[str]
    recipients: list[str]
    legal_basis: str
    max_retention_days: int
    ai_use: str


@dataclass(frozen=True)
class Pia:
    id: str
    approvals: list[Approval]


@dataclass(frozen=True)
class Flow:
    data: str
    purpose: str
    recipient: str
    retention_days: int
    ai_use: str
    evidence: list[str]


def registry(raw: bytes) -> Registry:
    obj = tomllib.loads(raw.decode("utf-8"))
    fields = {
        "data": {"aliases", "sensitivity", "description"},
        "purposes": {"description"},
        "recipients": {"kind", "region", "transfer", "ai_use", "retention_days", "description"},
    }
    require(set(obj) <= {*fields, "company", "sinks"}, "unknown registry section")
    for name, allowed in fields.items():
        items = table(obj.get(name), name)
        require(0 < len(items) <= 256, f"{name} needs 1–256 entries")
        for key, value in items.items():
            identifier(key, name)
            require(set(table(value, name)) <= allowed, f"unknown field in {name}.{key}")
    require(UNATTRIBUTED not in obj["purposes"], "unattributed is a reserved purpose")
    for d in obj["data"].values():
        choice(d.get("sensitivity"), ("standard", "financial", "special", "credential"), "sensitivity")
    for r in obj["recipients"].values():
        choice(r.get("kind"), ("internal", "processor", "ai_provider", "third_party"), "recipient kind")
        choice(r.get("region"), ("eea", "uk", "us", "other"), "region")
        choice(r.get("transfer"), ("none", "adequacy", "dpf", "scc", "bcr"), "transfer")
        choice(r.get("ai_use"), AI_USE, "recipient AI use")
        days(r.get("retention_days"), "recipient retention")
    company = table(obj.get("company"), "company")
    require(set(company) <= {"name", "max_retention_days"}, "unknown company field")
    return Registry(obj["data"], obj["purposes"], obj["recipients"],
                    days(company.get("max_retention_days"), "company retention", 1))


def policy(raw: bytes, reg: Registry) -> Pia:
    obj = tomllib.loads(raw.decode("utf-8"))
    require(set(obj) <= {"pia", "approvals", "code"}, "unknown policy section")
    meta = table(obj.get("pia"), "pia")
    require(set(meta) <= {"id", "title", "prose", "status"}, "unknown policy field")
    require(set(table(obj.get("code", {}), "code")) <= {"purposes"}, "unknown code field")
    require(meta.get("status") == "approved", "the policy must be marked approved")
    approvals = []
    seen = set()
    for row in array(obj.get("approvals"), "approvals"):
        a = table(row, "approval")
        require(not set(a) - {*Approval.__annotations__, "section"}, "unknown approval field")
        name = identifier(a.get("id"), "approval", label=True)
        require(name not in seen, f"duplicate approval ID {name}")
        seen.add(name)
        approvals.append(Approval(
            name, many(a.get("data"), reg.data, "approval data"),
            many(a.get("purposes"), reg.purposes, "approval purposes"),
            many(a.get("recipients"), reg.recipients, "approval recipients"),
            choice(a.get("legal_basis"), BASES, "legal basis"),
            days(a.get("max_retention_days"), "approval retention"),
            choice(a.get("ai_use"), AI_USE, "approval AI use")))
    return Pia(identifier(meta.get("id"), "pia", label=True), approvals)


def observations(values, reg: Registry) -> list[Flow]:
    flows = []
    for idx, row in enumerate(array(values, "flows", 1000)):
        f = table(row, "flow")
        require(set(f) == set(Flow.__annotations__), f"unexpected or missing fields in flow {idx}")
        recipient = choice(f["recipient"], reg.recipients, "flow recipient")
        facts = reg.recipients[recipient]
        retention = days(f["retention_days"], "flow retention")
        ai_use = choice(f["ai_use"], AI_USE, "flow AI use")
        require((retention, ai_use) == (facts["retention_days"], facts["ai_use"]),
                f"flow {idx} contradicts declared recipient settings")
        evidence = array(f["evidence"], "evidence", 64)
        for loc in evidence:
            require(isinstance(loc, str) and re.fullmatch(r"[A-Za-z0-9_./-]{1,220}:[1-9][0-9]{0,8}", loc),
                    f"flow {idx} requires path:line evidence")
            require(not loc.startswith("/") and ".." not in loc.split("/"), "invalid evidence path")
        flows.append(Flow(choice(f["data"], reg.data, "flow data"),
                          choice(f["purpose"], [*reg.purposes, UNATTRIBUTED], "flow purpose"),
                          recipient, retention, ai_use, evidence))
    return flows
