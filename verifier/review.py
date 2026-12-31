"""Optional, observation-level evidence. Only validated constructors enter Lean."""
from .model import array, choice, identifier, require, table
from .render import lstr

KEYS = ("gdpr_special", "ccpa_sale_sharing", "hipaa_agreement")
DECISIONS = ("clear", "review", "block")
PREFIX = "TRUESINCE-REVIEW "


def reference(value):
    return lstr("" if value is None else identifier(value, "evidence reference", label=True))


def _scope(key, value):
    if value is None:
        return ".unknown"
    item = table(value, key)
    if item.keys() == {"excluded_by"}:
        return f".excluded {reference(item['excluded_by'])}"
    if key == "gdpr_special":
        require(item.keys() == {"approval", "article_9", "ref"}, "invalid special-data review")
        approval = identifier(item["approval"], "approval", label=True)
        condition = item["article_9"]
        ground = "none"
        if condition is not None:
            choice(condition, tuple("abcdefghij"), "Article 9(2) condition")
            ground = f"some .{condition}"
        return f".applies ⟨{lstr(approval)}, {ground}, {reference(item['ref'])}⟩"
    field = "opted_out" if key == "ccpa_sale_sharing" else "in_force"
    require(item.keys() == {field, "ref"}, f"invalid {key} review")
    flag = item[field]
    require(flag is None or type(flag) is bool, f"{field} must be boolean or null")
    truth = "none" if flag is None else "some true" if flag else "some false"
    return f".applies ⟨{truth}, {reference(item['ref'])}⟩"


def split(rows):
    """Missing scope stays unknown. Never infer exclusion from omission."""
    flows, facts = [], []
    for row in array(rows, "flows", 1000):
        data = table(row, "flow").copy()
        review = table(data.pop("review", {}), "review")
        require(set(review) <= set(KEYS), "unknown review field")
        facts.append("⟨" + ", ".join(_scope(k, review.get(k)) for k in KEYS) + "⟩")
        flows.append(data)
    return flows, facts


def definitions(facts, count):
    require(len(facts) == count and count > 0, "every observation needs a review")
    items = ",\n  ".join(facts)
    return (
        f"def facts : List Review.Facts := [\n  {items}\n]\n"
        "theorem one_review_per_flow : facts.length = flows.length := by decide +kernel\n"
        "def assessments := Review.results pia (flows.zip facts)\n"
        f'#eval IO.println ("{PREFIX}" ++ Review.render assessments)\n\n'
    )


def parse(output, count):
    lines = [line[len(PREFIX):] for line in output.splitlines() if line.startswith(PREFIX)]
    require(len(lines) == 1, "expected a single evidence report")
    overall, *rows = lines[0].split("|")
    require(len(rows) == count, "evidence report length mismatch")
    findings = []
    for index, row in enumerate(rows):
        labels = row.split(",")
        require(len(labels) == len(KEYS) and all(x in DECISIONS for x in labels),
                "invalid review decision")
        findings.append({"flow_index": index, **dict(zip(KEYS, labels))})
    return {"decision": choice(overall, DECISIONS, "review decision"), "results": findings}


def theorems(report):
    items = ",\n  ".join(
        "⟨" + ", ".join("." + row[key] for key in KEYS) + "⟩" for row in report["results"])
    return (
        f"theorem exact_assessments : assessments = [\n  {items}\n] := by decide +kernel\n"
        f"theorem review_result : Review.combine assessments = .{report['decision']} "
        ":= by decide +kernel\n"
    )
