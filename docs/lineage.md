# Check column lineage against a privacy assessment

Can a pipeline copy customer email into a support log? Use a column lineage export you already have. TrueSince Verify imports the recorded connections, then checks whether a reviewed privacy impact assessment (PIA) permits each use.

The experimental `import-lineage` command runs locally with Python 3.11+ from the [verifier repository](https://github.com/TrueSince/verify). It reads files offline and needs no warehouse credentials. The Marketplace Action v0.1.0 accepts the resulting JSON. Run the import in a separate step before invoking the Action.

## Try the same decision with two exports

From a fresh [checkout](index.md), create the sample policy and convert a [completed OpenLineage event](../examples/lineage/openlineage.jsonl).

```sh
./truesince init privacy
./truesince import-lineage examples/lineage/openlineage.jsonl \
  --format openlineage --mapping examples/lineage/openlineage.toml \
  --registry privacy/registry.toml --out privacy/from-event.json
./truesince check privacy/from-event.json
```

The import succeeds. The check exits with 1 because [section 3.1](../examples/returns/assessment.md) allows order IDs and case IDs in the log. The email approval covers CRM follow-up only.

```text
FAIL  RET-42  ·  2 flows  ·  1 uncovered  ·  coverage only · policy rules skipped
  examples/lineage/openlineage.jsonl:1  Customer.Email → Support logs / EU (Troubleshoot returns)
    LOG allows Orders.ID, Returns.CaseID · up to 14 days · no AI use · §3.1
```

The same check with the [Unity Catalog CSV](../examples/lineage/databricks.csv) flags line 3 of the export. Use the same `privacy/` directory.

```sh
./truesince import-lineage examples/lineage/databricks.csv \
  --format databricks --mapping examples/lineage/databricks.toml \
  --registry privacy/registry.toml --out privacy/from-csv.json
./truesince check privacy/from-csv.json
```

## Map a job to your vocabulary

A data engineer identifies the source column and where the job writes it. A privacy reviewer confirms the data classification, purpose and recipient. This [OpenLineage mapping](../examples/lineage/openlineage.toml) describes both columns even though one violates the policy.

```toml
[[routes]]
job = ["returns", "copy_debug_fields"]
destination = ["warehouse", "support.debug_log"]
purpose = "Troubleshoot returns"
recipient = "Support logs / EU"
columns = [
  { source = ["warehouse", "raw.returns", "order_id"], target = "order_id", data = "Orders.ID" },
  { source = ["warehouse", "raw.returns", "email"], target = "email", data = "Customer.Email" },
]
```

Use exact, case-sensitive names. Repeat `[[routes]]` for another job or destination. A job, destination, source and target together identify one mapping. Use the reserved purpose `unattributed` when the purpose is unknown. It cannot pass approval coverage.

The [registry](input-format.md) supplies the recipient's declared retention and AI settings. Verify those settings independently. The importer never reads the approved limits from the PIA. The evidence path points to the export record. To annotate application code directly, supply source locations through the [observations format](input-format.md).

## OpenLineage JSON Lines

Supply one completed RunEvent per line, including run ID, job, inputs and outputs. Each output must carry the [column lineage facet](https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet/). Each mapped output column needs one input field with explicit `DIRECT` and `IDENTITY` transformations and `masking: false`. When an output schema is present, its top-level field names must match the lineage fields.

The importer rejects lifecycle events other than `COMPLETE`, dataset dependencies, indirect uses, masking, aggregates and ambiguous expressions. Keep those cases in your review process. Select a scoped export of completed runs before importing. The command reads the supported fields and leaves full schema validation to the producer.

## Databricks Unity Catalog CSV

Export a named-table job from one metastore's [column lineage system table](https://docs.databricks.com/aws/en/admin/system-tables/lineage). Include the header row. Adapt the workspace, entity and time window to your pipeline.

```sql
SELECT workspace_id, entity_type, entity_id,
       source_table_full_name, source_column_name,
       target_table_full_name, target_column_name
FROM system.access.column_lineage
WHERE workspace_id = '820' AND entity_type = 'JOB' AND entity_id = '42'
  AND event_time >= current_timestamp() - INTERVAL 1 DAY
```

The [CSV mapping](../examples/lineage/databricks.toml) uses `[workspace_id, entity_type, entity_id]` for the job, `[target_table_full_name]` for the destination and `[source_table_full_name, source_column_name]` for the source. Reads without a target, path-only records and missing identifiers require separate handling. A column dependency can involve a transformation. Review what each target actually contains before assigning its classification.

## Use in CI

Pin the importer and protect your mapping, registry and contract independently of the change. Keep exports private. They can include SQL, field names and infrastructure details. Use a workspace-relative export path and a fresh output filename. Each input is limited to 2 MiB and the output to 1,000 observations. Duplicate observations are retained.

An empty export, an unknown mapping or unsupported lineage stops the import with exit code 2. Only run [the Action](cli.md) if the import succeeded. Pass the new file as `flows`. A successful import only means the observations were prepared.

A production export describes past runs. To check a pull request, collect lineage for its own isolated test run. Record which revision and run produced the file. A passing check cannot establish that the export is complete, that the mappings are accurate, or that data was deleted on schedule.
