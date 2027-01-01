"""Convert reviewed column lineage exports to observations without reading approvals."""
import csv
import io
import tomllib

from .model import Invalid, UNATTRIBUTED, array, choice, observations, read_json, require, table


def name(value, where):
    require(isinstance(value, str) and value.strip() and value == value.strip()
            and value.isprintable(), f"{where}: expected a nonempty name")
    return value


def names(obj, keys, where):
    return tuple(name(obj.get(k), f"{where}.{k}") for k in keys)


def openlineage(raw):
    """One completed RunEvent per line. Only direct unmasked copies are supported."""
    for n, line in enumerate(raw.split(b"\n"), 1):
        if not line.strip():
            continue
        where = f"line {n}"
        event = table(read_json(line), where)
        require(event.get("eventType") == "COMPLETE", f"{where}: expected a COMPLETE RunEvent")
        name(table(event.get("run"), "run").get("runId"), f"{where} runId")
        job = names(table(event.get("job"), "job"), ("namespace", "name"), where)
        inputs = {names(table(item, "input"), ("namespace", "name"), where)
                  for item in array(event.get("inputs"), f"{where} inputs")}
        for out in array(event.get("outputs"), f"{where} outputs"):
            dest = names(table(out, "output"), ("namespace", "name"), where)
            facets = table(out.get("facets"), f"{where} output facets")
            lineage = table(facets.get("columnLineage"), f"{where} columnLineage")
            require(lineage.get("dataset", []) == [], f"{where}: dataset dependencies need review")
            fields = table(lineage.get("fields"), f"{where} fields")
            require(fields, f"{where}: missing column lineage")
            if "schema" in facets:
                schema = table(facets["schema"], "schema")
                columns = array(schema.get("fields"), "schema fields", 1000)
                declared = {name(table(col, "schema field").get("name"), where) for col in columns}
                require(declared == fields.keys() and len(declared) == len(columns),
                        f"{where}: output schema and column lineage disagree")
            for target, details in fields.items():
                sources = table(details, "column").get("inputFields")
                require(isinstance(sources, list) and len(sources) == 1,
                        f"{where}: expected exactly one source per output column")
                src = table(sources[0], "input field")
                source = names(src, ("namespace", "name", "field"), where)
                require(source[:2] in inputs, f"{where}: source absent from declared inputs")
                transforms = array(src.get("transformations"), f"{where} transformations")
                for t in transforms:
                    table(t, "transformation")
                    require(t.get("type") == "DIRECT" and t.get("subtype") == "IDENTITY"
                            and t.get("masking") is False,
                            f"{where}: only unmasked DIRECT IDENTITY mappings are supported")
                yield n, (job, dest, source, name(target, where))


def databricks(raw):
    """Projection of Unity Catalog system.access.column_lineage, scoped to one metastore."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    job_keys = ("workspace_id", "entity_type", "entity_id")
    source_keys = ("source_table_full_name", "source_column_name")
    required = {*job_keys, *source_keys, "target_table_full_name", "target_column_name"}
    try:
        header = reader.fieldnames or []
        require(len(set(header)) == len(header) and required <= set(header),
                "expected unique Unity Catalog column lineage headers")
        for row in reader:
            n = reader.line_num
            where = f"CSV line {n}"
            require(None not in row and None not in row.values(), f"{where}: wrong column count")
            yield n, (names(row, job_keys, where), names(row, ("target_table_full_name",), where),
                      names(row, source_keys, where), name(row["target_column_name"], where))
    except csv.Error as exc:
        raise Invalid(f"invalid CSV at line {reader.line_num}") from exc


# Lengths of the job, destination and source keys for each export.
FORMATS = {"openlineage": (openlineage, 2, 2, 3), "databricks": (databricks, 3, 1, 2)}


def mapping(raw, fmt, reg):
    config = tomllib.loads(raw.decode("utf-8"))
    require(set(config) == {"routes"}, "expected only [[routes]] in lineage mapping")
    _, job_size, dest_size, source_size = FORMATS[fmt]

    def key(obj, field, size):
        values = array(obj[field], field)
        require(len(values) == size, f"{fmt} {field} requires {size} components")
        return tuple(name(v, field) for v in values)

    result = {}
    for route in array(config["routes"], "routes"):
        require(set(table(route, "route")) == {"job", "destination", "columns", "purpose", "recipient"},
                "expected job, destination, columns, purpose and recipient in each route")
        job = key(route, "job", job_size)
        dest = key(route, "destination", dest_size)
        purpose = choice(route["purpose"], [*reg.purposes, UNATTRIBUTED], "purpose")
        recipient = choice(route["recipient"], reg.recipients, "recipient")
        for col in array(route["columns"], "columns", 1000):
            require(set(table(col, "column")) == {"source", "target", "data"},
                    "expected source, target and data in each column mapping")
            edge = (job, dest, key(col, "source", source_size), name(col["target"], "target"))
            require(edge not in result, "duplicate lineage mapping")
            result[edge] = (choice(col["data"], reg.data, "data"), purpose, recipient)
    return result


def convert(raw, path, fmt, routes, reg):
    parse = FORMATS[fmt][0]
    rows = []
    for line, edge in parse(raw):
        require(edge in routes, f"line {line}: unmapped job, destination or column pair")
        data, purpose, recipient = routes[edge]
        settings = reg.recipients[recipient]
        rows.append(dict(data=data, purpose=purpose, recipient=recipient,
                         retention_days=settings["retention_days"], ai_use=settings["ai_use"],
                         evidence=[f"{path.as_posix()}:{line}"]))
        require(len(rows) <= 1000, "lineage export exceeds 1,000 observations")
    observations(rows, reg)
    return rows
