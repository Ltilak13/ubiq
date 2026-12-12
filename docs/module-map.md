# Module map

This flowchart shows which modules in [src/ubiq](../src/ubiq) import which. A
solid arrow from `a` to `b` means `a` imports `b` when it loads. An import that a
longer path of solid arrows already implies is left out, so the chart shows the
hierarchy. A dashed arrow is an import inside a function: it runs when the
function is called, and it can point back up the hierarchy. The thick outlines
mark the core load path, from `config` through the records and schemas to
`build`.

[module_map.py](../scripts/module_map.py) generates the chart from the Python
imports, and CI fails when the chart differs from the code. After you change an
import, regenerate it:

```sh
python scripts/module_map.py
```

<!-- ubiq:module-map -->
```mermaid
flowchart TD
  accTitle: Which ubiq modules import which?
  accDescr {
    58 modules in src/ubiq. A solid arrow from a to b means a imports b when it loads.
    An import that a longer path of solid arrows implies is left out.
    A dashed arrow is an import inside a function, which runs when the function is called.
    The core load path is config, glossary, records, schemas, build.
    These modules import no other ubiq module: baseline, globs, kinds, revision, support, writes.
  }
  m_adoption["adoption"]
  m_advances["advances"]
  m_authored_mermaid["authored_mermaid"]
  m_baseline["baseline"]
  m_blocks["blocks"]
  m_build["build"]
  m_candidates["candidates"]
  m_catalog["catalog"]
  m_check["check"]
  m_cli["cli"]
  m_config["config"]
  m_coverage["coverage"]
  m_cycles["cycles"]
  m_decisions["decisions"]
  m_dependencies["dependencies"]
  m_discovery["discovery"]
  m_feature_impact["feature_impact"]
  m_field_edits["field_edits"]
  m_files["files"]
  m_globs["globs"]
  m_glossary["glossary"]
  m_graph["graph"]
  m_index["index"]
  m_integrity["integrity"]
  m_interactions["interactions"]
  m_kinds["kinds"]
  m_landed["landed"]
  m_markdown["markdown"]
  m_mermaid["mermaid"]
  m_moves["moves"]
  m_new["new"]
  m_overlap["overlap"]
  m_plan["plan"]
  m_plan_index["plan_index"]
  m_proof["proof"]
  m_pytest_plugin["pytest_plugin"]
  m_query["query"]
  m_readmes["readmes"]
  m_record_maps["record_maps"]
  m_records["records"]
  m_reference_blocks["reference_blocks"]
  m_related["related"]
  m_review["review"]
  m_revision["revision"]
  m_scan["scan"]
  m_scenarios["scenarios"]
  m_schema_diagram["schema_diagram"]
  m_schemas["schemas"]
  m_spec_kit["spec_kit"]
  m_state_diagram["state_diagram"]
  m_step_refs["step_refs"]
  m_support["support"]
  m_support_check["support_check"]
  m_symbols["symbols"]
  m_sync["sync"]
  m_view_edits["view_edits"]
  m_writes["writes"]
  m_xref["xref"]
  m_adoption --> m_coverage
  m_adoption --> m_mermaid
  m_adoption --> m_plan
  m_adoption --> m_readmes
  m_adoption --> m_scenarios
  m_advances --> m_schemas
  m_authored_mermaid --> m_graph
  m_authored_mermaid --> m_schemas
  m_build --> m_authored_mermaid
  m_build --> m_catalog
  m_build --> m_dependencies
  m_build --> m_discovery
  m_build --> m_record_maps
  m_build --> m_reference_blocks
  m_build --> m_related
  m_build --> m_spec_kit
  m_candidates --> m_markdown
  m_catalog --> m_check
  m_catalog --> m_config
  m_check --> m_files
  m_cli --> m_build
  m_cli --> m_decisions
  m_cli --> m_new
  m_cli --> m_overlap
  m_cli --> m_plan_index
  m_cli --> m_query
  m_cli --> m_sync
  m_cli --> m_view_edits
  m_config --> m_candidates
  m_config --> m_globs
  m_config --> m_scan
  m_coverage --> m_index
  m_coverage --> m_review
  m_cycles --> m_schemas
  m_decisions --> m_schemas
  m_dependencies --> m_glossary
  m_dependencies --> m_readmes
  m_dependencies --> m_revision
  m_discovery --> m_config
  m_feature_impact --> m_interactions
  m_feature_impact --> m_scenarios
  m_field_edits --> m_baseline
  m_field_edits --> m_scan
  m_files --> m_globs
  m_files --> m_scan
  m_glossary --> m_index
  m_graph --> m_check
  m_graph --> m_config
  m_index --> m_schemas
  m_integrity --> m_check
  m_interactions --> m_graph
  m_interactions --> m_symbols
  m_landed --> m_check
  m_markdown --> m_records
  m_mermaid --> m_graph
  m_moves --> m_schemas
  m_new --> m_schemas
  m_overlap --> m_graph
  m_plan --> m_schemas
  m_plan_index --> m_schemas
  m_proof --> m_schemas
  m_pytest_plugin --> m_scenarios
  m_query --> m_coverage
  m_readmes --> m_check
  m_readmes --> m_config
  m_record_maps --> m_baseline
  m_record_maps --> m_mermaid
  m_record_maps --> m_schemas
  m_reference_blocks --> m_plan
  m_related --> m_graph
  m_review --> m_graph
  m_review --> m_revision
  m_scan --> m_blocks
  m_scan --> m_kinds
  m_scan --> m_markdown
  m_scenarios --> m_proof
  m_schema_diagram --> m_schemas
  m_schemas --> m_integrity
  m_schemas --> m_xref
  m_spec_kit --> m_check
  m_state_diagram --> m_mermaid
  m_step_refs --> m_schemas
  m_support_check --> m_schemas
  m_support_check --> m_support
  m_symbols --> m_support_check
  m_sync --> m_index
  m_sync --> m_landed
  m_sync --> m_plan
  m_sync --> m_proof
  m_sync --> m_revision
  m_view_edits --> m_authored_mermaid
  m_view_edits --> m_field_edits
  m_view_edits --> m_writes
  m_xref --> m_config
  m_adoption -.-> m_query
  m_adoption -.-> m_sync
  m_blocks -.-> m_check
  m_blocks -.-> m_index
  m_build -.-> m_adoption
  m_build -.-> m_advances
  m_build -.-> m_coverage
  m_build -.-> m_cycles
  m_build -.-> m_decisions
  m_build -.-> m_interactions
  m_build -.-> m_moves
  m_build -.-> m_plan_index
  m_build -.-> m_proof
  m_build -.-> m_scenarios
  m_build -.-> m_schema_diagram
  m_build -.-> m_state_diagram
  m_build -.-> m_step_refs
  m_build -.-> m_support_check
  m_build -.-> m_symbols
  m_build -.-> m_sync
  m_cli -.-> m_adoption
  m_cli -.-> m_feature_impact
  m_cli -.-> m_interactions
  m_cli -.-> m_schema_diagram
  m_cli -.-> m_state_diagram
  m_cli -.-> m_support_check
  m_cli -.-> m_symbols
  m_config -.-> m_record_maps
  m_coverage -.-> m_discovery
  m_decisions -.-> m_index
  m_decisions -.-> m_writes
  m_field_edits -.-> m_schemas
  m_files -.-> m_schemas
  m_markdown -.-> m_index
  m_plan_index -.-> m_index
  m_plan_index -.-> m_writes
  m_proof -.-> m_index
  m_pytest_plugin -.-> m_adoption
  m_record_maps -.-> m_index
  m_records -.-> m_markdown
  m_records -.-> m_schemas
  m_reference_blocks -.-> m_build
  m_reference_blocks -.-> m_cli
  m_reference_blocks -.-> m_writes
  m_scan -.-> m_index
  m_scan -.-> m_schemas
  m_schemas -.-> m_index
  m_symbols -.-> m_index
  m_sync -.-> m_advances
  m_sync -.-> m_decisions
  m_sync -.-> m_scenarios
  m_view_edits -.-> m_build
  m_view_edits -.-> m_record_maps
  classDef core stroke-width:3px
  class m_config,m_glossary,m_records,m_schemas,m_build core
```
<!-- /ubiq:module-map -->
