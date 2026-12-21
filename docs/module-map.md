# Module map

This flowchart shows which modules in [src/ubiq](../src/ubiq) import which. A
solid arrow from `a` to `b` means `a` imports `b` when it loads. An import that a
longer path of solid arrows already implies is left out, so the chart shows the
hierarchy. A dashed arrow is an import inside a function: it runs when the
function is called, and it can point back up the hierarchy. The thick outlines
mark the core load path, from `config` through the records and schemas to
`build`. A box holds the modules of one package, such as `tracking`, and each of
them is named by its path below `src/ubiq`.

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
    79 modules in src/ubiq. A solid arrow from a to b means a imports b when it loads.
    An import that a longer path of solid arrows implies is left out.
    A dashed arrow is an import inside a function, which runs when the function is called.
    The core load path is config, glossary, records, schemas, build.
    These modules import no other ubiq module: codes, globs, kinds, revision, support.
  }
  m_adoption["adoption"]
  m_advances["advances"]
  m_authored_mermaid["authored_mermaid"]
  m_base["base"]
  m_baseline["baseline"]
  m_blocks["blocks"]
  m_breakage["breakage"]
  m_build["build"]
  m_candidates["candidates"]
  m_catalog["catalog"]
  m_check["check"]
  m_cli["cli"]
  m_codes["codes"]
  m_collisions["collisions"]
  m_commands["commands"]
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
  m_goal_index["goal_index"]
  m_graph["graph"]
  m_identifiers["identifiers"]
  m_index["index"]
  m_integrity["integrity"]
  m_interactions["interactions"]
  m_kinds["kinds"]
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
  m_repeated_steps["repeated_steps"]
  m_review["review"]
  m_revision["revision"]
  m_scan["scan"]
  m_scenarios["scenarios"]
  m_schema_diagram["schema_diagram"]
  m_schemas["schemas"]
  m_scope_review["scope_review"]
  m_spec_kit["spec_kit"]
  m_state_diagram["state_diagram"]
  m_step_refs["step_refs"]
  m_support["support"]
  m_support_check["support_check"]
  m_symbols["symbols"]
  m_trial_results["trial_results"]
  m_trials["trials"]
  m_vale["vale"]
  m_view_edits["view_edits"]
  m_workflow_diagram["workflow_diagram"]
  m_writes["writes"]
  m_xref["xref"]
  subgraph checked
    m_checked_authored["checked.authored"]
    m_checked_lists["checked.lists"]
    m_checked_outlines["checked.outlines"]
    m_checked_table_keys["checked.table_keys"]
    m_checked_tables["checked.tables"]
    m_checked_task_lists["checked.task_lists"]
  end
  subgraph tracking
    m_tracking_github["tracking.github"]
    m_tracking_landed["tracking.landed"]
    m_tracking_ready["tracking.ready"]
    m_tracking_sync["tracking.sync"]
  end
  m_adoption --> m_checked_lists
  m_adoption --> m_checked_outlines
  m_adoption --> m_checked_table_keys
  m_adoption --> m_checked_task_lists
  m_adoption --> m_mermaid
  m_adoption --> m_query
  m_adoption --> m_scenarios
  m_adoption --> m_tracking_sync
  m_advances --> m_proof
  m_authored_mermaid --> m_graph
  m_base --> m_kinds
  m_baseline --> m_base
  m_blocks --> m_markdown
  m_breakage --> m_feature_impact
  m_build --> m_authored_mermaid
  m_build --> m_checked_lists
  m_build --> m_checked_outlines
  m_build --> m_checked_table_keys
  m_build --> m_checked_task_lists
  m_build --> m_coverage
  m_build --> m_cycles
  m_build --> m_dependencies
  m_build --> m_goal_index
  m_build --> m_identifiers
  m_build --> m_interactions
  m_build --> m_moves
  m_build --> m_plan_index
  m_build --> m_record_maps
  m_build --> m_reference_blocks
  m_build --> m_related
  m_build --> m_repeated_steps
  m_build --> m_schema_diagram
  m_build --> m_spec_kit
  m_build --> m_state_diagram
  m_build --> m_step_refs
  m_build --> m_tracking_sync
  m_build --> m_workflow_diagram
  m_candidates --> m_markdown
  m_candidates --> m_records
  m_catalog --> m_check
  m_catalog --> m_config
  m_catalog --> m_files
  m_check --> m_scan
  m_check --> m_vale
  m_checked_authored --> m_graph
  m_checked_lists --> m_checked_authored
  m_checked_outlines --> m_checked_authored
  m_checked_table_keys --> m_checked_tables
  m_checked_tables --> m_checked_authored
  m_checked_task_lists --> m_checked_authored
  m_checked_task_lists --> m_proof
  m_cli --> m_collisions
  m_cli --> m_new
  m_cli --> m_overlap
  m_cli --> m_query
  m_cli --> m_scope_review
  m_cli --> m_tracking_ready
  m_cli --> m_view_edits
  m_collisions --> m_build
  m_collisions --> m_feature_impact
  m_commands --> m_index
  m_config --> m_candidates
  m_config --> m_globs
  m_config --> m_scan
  m_coverage --> m_discovery
  m_coverage --> m_index
  m_coverage --> m_review
  m_cycles --> m_schemas
  m_decisions --> m_index
  m_dependencies --> m_glossary
  m_dependencies --> m_readmes
  m_discovery --> m_globs
  m_discovery --> m_records
  m_feature_impact --> m_interactions
  m_feature_impact --> m_scenarios
  m_field_edits --> m_baseline
  m_field_edits --> m_check
  m_field_edits --> m_index
  m_field_edits --> m_revision
  m_files --> m_globs
  m_files --> m_scan
  m_glossary --> m_files
  m_glossary --> m_index
  m_goal_index --> m_index
  m_graph --> m_check
  m_graph --> m_config
  m_identifiers --> m_records
  m_index --> m_schemas
  m_integrity --> m_globs
  m_integrity --> m_records
  m_interactions --> m_graph
  m_interactions --> m_proof
  m_interactions --> m_symbols
  m_markdown --> m_base
  m_mermaid --> m_graph
  m_moves --> m_schemas
  m_new --> m_index
  m_overlap --> m_graph
  m_plan --> m_commands
  m_plan --> m_files
  m_plan_index --> m_index
  m_proof --> m_index
  m_proof --> m_tracking_landed
  m_pytest_plugin --> m_adoption
  m_query --> m_coverage
  m_query --> m_dependencies
  m_readmes --> m_field_edits
  m_record_maps --> m_baseline
  m_record_maps --> m_mermaid
  m_record_maps --> m_revision
  m_record_maps --> m_schemas
  m_records --> m_base
  m_reference_blocks --> m_codes
  m_reference_blocks --> m_plan
  m_related --> m_graph
  m_repeated_steps --> m_scenarios
  m_review --> m_graph
  m_review --> m_revision
  m_scan --> m_blocks
  m_scan --> m_records
  m_scenarios --> m_proof
  m_schema_diagram --> m_schemas
  m_schemas --> m_integrity
  m_schemas --> m_xref
  m_scope_review --> m_records
  m_spec_kit --> m_markdown
  m_state_diagram --> m_mermaid
  m_step_refs --> m_schemas
  m_support_check --> m_schemas
  m_support_check --> m_support
  m_symbols --> m_support_check
  m_tracking_github --> m_markdown
  m_tracking_github --> m_tracking_landed
  m_tracking_landed --> m_base
  m_tracking_landed --> m_revision
  m_tracking_ready --> m_tracking_sync
  m_tracking_sync --> m_decisions
  m_tracking_sync --> m_plan
  m_tracking_sync --> m_tracking_github
  m_tracking_sync --> m_trial_results
  m_trial_results --> m_trials
  m_trials --> m_advances
  m_vale --> m_records
  m_view_edits --> m_build
  m_view_edits --> m_writes
  m_workflow_diagram --> m_catalog
  m_workflow_diagram --> m_mermaid
  m_writes --> m_base
  m_xref --> m_config
  m_build -.-> m_adoption
  m_cli -.-> m_adoption
  m_cli -.-> m_breakage
  m_records -.-> m_markdown
  m_reference_blocks -.-> m_cli
  m_schemas -.-> m_index
  m_tracking_ready -.-> m_scenarios
  m_tracking_sync -.-> m_scenarios
  classDef core stroke-width:3px
  class m_config,m_glossary,m_records,m_schemas,m_build core
```
<!-- /ubiq:module-map -->
