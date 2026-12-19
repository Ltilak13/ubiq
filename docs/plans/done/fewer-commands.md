---
name: fewer-commands
status: done
issue: 776
priority: P2
steps:
  command-surface-decision:
    requires: []
    branch: claude/bold-cray-0tj2v3
    pr: 652
    status: done
    review:
      by: Ltilak13
      note: Decision 0024 fixes the 17 command names and the rule for a removed name, and the owner merged it and its stack.
      at: af9768fdc1c4d258f615d4be8fbe7cf557a38181
      date: 2026-12-14
      untestable: A decision is a judgment; no executable test can decide which names ubiq keeps.
  generators-into-maps:
    requires: [command-surface-decision]
    checks:
      - tests/test_command_surface.py::test_maps_writes_every_generated_list_in_one_run
      - tests/test_command_surface.py::test_check_names_maps_for_each_stale_generated_list
      - tests/test_command_surface.py::test_the_four_generators_print_maps_and_exit_2
    edits:
      - test: tests/test_command_surface.py::test_the_four_generators_print_maps_and_exit_2
        why: "Decision 0035 replaces `COMMAND_GROUPS` with the command catalog, so the test reads the catalog's command names, and requires the removed name to be in none of its groups, where it required the old heading to be gone."
    branch: fc/generators-into-maps
    base: fc/related-into-graph
    pr: 667
  doctor-to-script:
    requires: [command-surface-decision]
    checks:
      - tests/test_doctor.py::test_the_doctor_script_passes_when_ubiq_imports_from_the_checkout
      - tests/test_doctor.py::test_the_doctor_script_fails_and_names_both_paths_when_another_ubiq_shadows_the_checkout
      - tests/test_doctor.py::test_the_doctor_script_outside_a_ubiq_checkout_says_so_without_failing
      - tests/test_doctor.py::test_ubiq_has_no_doctor_command
      - tests/test_doctor.py::test_dev_env_runs_the_doctor_script
    branch: fc/doctor-to-script
    base: claude/bold-cray-0tj2v3
    pr: 655
  diagram-command:
    requires: [command-surface-decision]
    checks:
      - tests/test_command_surface.py::test_diagram_state_prints_the_state_diagram_of_a_records_facts
      - tests/test_command_surface.py::test_diagram_schema_prints_the_bound_schemas
      - tests/test_command_surface.py::test_the_two_diagram_names_print_their_replacement_and_exit_2
    edits:
      - test: tests/test_command_surface.py::test_the_two_diagram_names_print_their_replacement_and_exit_2
        why: "Decision 0035 replaces `COMMAND_GROUPS` with the command catalog, so the test reads the catalog's command names, and no longer names the group that holds `diagram`."
    branch: fc/diagram-command
    base: fc/adoption-plan
    pr: 658
  related-into-graph:
    requires: [command-surface-decision]
    checks:
      - tests/test_command_surface.py::test_graph_edge_lists_the_records_one_edge_away
      - tests/test_command_surface.py::test_graph_edge_rejects_options_of_the_edge_graph
      - tests/test_command_surface.py::test_related_prints_its_replacement_and_exits_2
      - tests/test_command_surface.py::test_a_stale_related_view_names_the_graph_command
    branch: fc/related-into-graph
    base: fc/vocabulary-lookup
    pr: 661
  adoption-plan:
    requires: [command-surface-decision]
    checks:
      - tests/test_command_surface.py::test_adoption_plan_prints_what_plan_printed
      - tests/test_command_surface.py::test_adoption_plan_options_need_plan
      - tests/test_command_surface.py::test_ubiq_plan_prints_its_replacement_and_exits_2
      - tests/test_command_surface.py::test_a_removed_name_runs_nothing_whatever_its_options
    edits:
      - test: tests/test_command_surface.py::test_ubiq_plan_prints_its_replacement_and_exits_2
        why: "Decision 0035 replaces `COMMAND_GROUPS` with the command catalog, so the test reads the catalog's command names; the assertion is unchanged."
    branch: fc/adoption-plan
    base: fc/doctor-to-script
    pr: 657
  vocabulary-lookup:
    requires: [command-surface-decision]
    checks:
      - tests/test_command_surface.py::test_terms_refs_lists_every_use_of_a_term
      - tests/test_command_surface.py::test_terms_candidates_lists_unrecorded_names
      - tests/test_command_surface.py::test_terms_rejects_options_of_another_mode
      - tests/test_command_surface.py::test_refs_and_candidates_print_their_replacement_and_exit_2
    branch: fc/vocabulary-lookup
    base: fc/diagram-command
    pr: 660
  command-count-guard:
    requires:
      - generators-into-maps
      - doctor-to-script
      - diagram-command
      - related-into-graph
      - adoption-plan
      - vocabulary-lookup
    checks:
      - tests/test_command_surface.py::test_the_parser_has_no_more_top_level_commands_than_the_stated_maximum
      - tests/test_command_surface.py::test_each_removed_name_points_at_a_command_that_stays
    edits:
      - test: tests/test_command_surface.py::test_the_parser_has_no_more_top_level_commands_than_the_stated_maximum
        why: "Decision 0035 replaces `COMMAND_GROUPS` with the command catalog. The count assertion is unchanged; the check that each command is in exactly one group moved to tests/test_cli_options.py::test_help_groups_every_command_exactly_once, which reads the catalog."
    branch: fc/command-count-guard
    base: fc/generators-into-maps
    pr: 668
  command-catalog-decision:
    requires: [command-count-guard]
    branch: claude/command-catalog-decision
    pr: 851
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision command-catalog by merging pull request 851."
      at: b2d64129a895177c0c03f533c80501ca00df808c
      date: 2026-12-19
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  command-catalog:
    requires: [command-catalog-decision]
    branch: claude/epic-franklin-146d26-command-catalog
    base: claude/command-catalog-decision
    pr: 923
    checks:
      - tests/test_command_catalog.py::test_commands_sort_by_the_adoption_position_of_their_earliest_feature_then_by_name
      - tests/test_command_catalog.py::test_adoption_plan_names_the_commands_that_implement_each_feature
---

# Reduce the number of ubiq commands

`ubiq --help` lists 27 commands at commit 6dff252. The help groups them under five
headings (`COMMAND_GROUPS` in [cli.py](../../../src/ubiq/cli.py)), but each one is still a name
that a new user reads and that the docs, the skills and the tests keep current. This plan
removes ten of them and leaves 17. No behavior goes away: each removed command becomes a
mode of a command that stays, or a script of this repository.

The plan is `active`, so the sync opens an issue for each step that has none, and one for
the plan itself, which names no `issue`; its steps' issues are sub-issues of that one. A step gets
`checks:` in the pull request that starts its work, which cites the tests that prove it.
See [plan behavior](../../github-sync.md#plan-behavior) for how each step syncs.

## What the commands look like today

The count of mentions is the number of times `ubiq <command>` appears in the Markdown,
workflow, script and source files of this repository outside `tests/`, at commit 6dff252.
It is a rough measure of use, not a ranking.

| Group in `--help` | Command | Mentions | After this plan |
| --- | --- | --- | --- |
| Check a repository | `init` | 19 | stays |
| Check a repository | `discover` | 8 | stays; see the open questions |
| Check a repository | `check` | 261 | stays |
| Check a repository | `terms` | 4 | stays, and takes `refs` and `candidates` |
| Check a repository | `refs` | 13 | `terms --refs TERM` |
| Check a repository | `explain` | 8 | stays; see the open questions |
| Check a repository | `candidates` | 15 | `terms --candidates` |
| Check a repository | `new` | 14 | stays |
| Check a repository | `coverage` | 17 | stays |
| Check a repository | `overlap` | 22 | stays |
| Explore records | `query` | 41 | stays |
| Explore records | `graph` | 41 | stays, and takes `related` |
| Explore records | `related` | 19 | `graph TARGET --edge EDGE` |
| Explore records | `impact` | 11 | stays; see the open questions |
| Explore records | `compare` | 7 | stays; see the open questions |
| Explore records | `maps` | 69 | stays, and takes the four generators |
| Explore records | `state-diagram` | 6 | `diagram state TARGET` |
| Explore records | `schema-diagram` | 9 | `diagram schema` |
| Adopt ubiq | `plan` | 25 | `adoption --plan` |
| Adopt ubiq | `adoption` | 25 | stays |
| Track work on GitHub | `sync` | 101 | stays |
| Track work on GitHub | `next` | 42 | stays |
| Maintain ubiq's own repository | `decisions` | 31 | `maps` |
| Maintain ubiq's own repository | `plans` | not counted | `maps` |
| Maintain ubiq's own repository | `support` | 15 | `maps` |
| Maintain ubiq's own repository | `reference` | not counted | `maps` |
| Maintain ubiq's own repository | `doctor` | 13 | a script in `scripts/` |

## Steps

The steps are listed in the order that their `requires` allow, and `ubiq check` reports a step
that comes before one it requires or that the list leaves out
([checked lists](../../spec.md#checked-lists)).

<!-- ubiq:check as=ordered edge=requires within=steps complete=true -->
1. `command-surface-decision`: Propose a decision record that fixes the 17 names in the
   table and the rule for a removed name, then accept it in a separate pull request
   ([propose and accept a decision](../../decisions/README.md#propose-and-accept-a-decision)).
   The proposal for the rule: a removed name stays for one minor release as a hidden
   subcommand that prints the replacement and exits 2, and the release after that removes
   it. The decision also answers the open questions below. Every other step starts after it.
2. `generators-into-maps`: `decisions`, `plans`, `support` and `reference` each take
   `--root` and `--write`, preview a generated block, and exit 1 when it is stale. `maps`
   does the same for record maps. Make `ubiq maps` preview every generated block and
   `ubiq maps --write` rewrite them, and remove the four commands. A repository that has
   no decision, plan or support records has nothing to generate for them, so its output
   does not change. Update the pre-commit hooks, [AGENTS.md](../../../AGENTS.md) and the
   messages of `ubiq check` that name the old commands.
3. `doctor-to-script`: `doctor` fails when the running `ubiq` does not import from this
   checkout's `src/`. Only [dev-env.sh](../../../scripts/dev-env.sh) and the contributors of
   this repository need it. Move the check into a script that `dev-env.sh` calls, and remove
   the command.
4. `diagram-command`: Replace `state-diagram TARGET` and `schema-diagram` with
   `diagram state TARGET` and `diagram schema`, with the same options and output.
5. `related-into-graph`: `related TARGET --edge EDGE [--forward]` lists the records one
   edge away from a record, and `graph [TARGET] [--callers] [--kind KIND]` shows the same
   edges. Give `graph` the `--edge` selection and the flat list that `related` prints, and
   remove `related`. The docs that name `related` change with it.
6. `adoption-plan`: `ubiq plan` lists ubiq's own features in adoption order, and it has
   nothing to do with the plan records in this folder or with `ubiq next`, which reports
   plan steps. Move it to `ubiq adoption --plan`, with `--next`, `--used` and `--features`
   unchanged, and remove `plan`.
7. `vocabulary-lookup`: `terms`, `refs` and `candidates` all answer a question about the
   glossary. Keep `terms`, and move the other two to `terms --refs TERM` and
   `terms --candidates`, each with its present options.
8. `command-count-guard`: Add a test that fails when the parser has more top-level
   commands than a stated maximum, set to the count after the steps above. A new command
   then needs a change to that number in the same pull request, which a reviewer sees.
   [test_reference_blocks.py](../../../tests/test_reference_blocks.py) already fails when a
   command is missing from the generated command list.
9. `command-catalog-decision`: Propose [decision 0035](../../decisions/0035-command-catalog.md),
   which lists the 17 commands in a catalog that names each command's `--help` group and
   the features it implements, so that `--help`, the generated command list and
   `ubiq adoption --plan` share one grouping and order. The steps that build it follow
   the decision.
10. `command-catalog`: Build decision 0035. Add `src/ubiq/commands.json`, bind it to a
    schema whose `implements` names features, and make `--help`, the `view=commands`
    block of the guide and `ubiq adoption --plan` read its groups and order. Remove
    `COMMAND_GROUPS`.
<!-- /ubiq:check -->

Each step that removes a command also regenerates the command list in the docs
(`ubiq reference --write` until `generators-into-maps` lands, then `ubiq maps --write`),
and updates `COMMAND_GROUPS`, the [guide](../../guide.md), and the skills that name the command.

## Open questions for the decision

- `discover` and `explain` both describe what `init` and `check` would read. They might
  become `init --preview` and `check --explain`. This plan leaves them alone because their
  output formats differ from their would-be hosts.
- `impact --since REV` reports the records a change touches, and `compare --since REV`
  reports the findings a change adds or resolves. They might become one command with two
  reports. This plan leaves them alone because CI calls each one by name in adopting
  repositories.
- Whether the generators stay reachable to other repositories at all. `decisions`,
  `plans` and `support` generate lists from record kinds that an adopting repository can
  also have, so this plan keeps them inside `maps` instead of moving them to `scripts/`.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=8f8d11ced3d0 -->
```mermaid
flowchart LR
  accTitle: Which fewer-commands steps wait on which?
  accDescr {
    fewer-commands has 10 steps.
    No prerequisites: command-surface-decision.
    adoption-plan waits on command-surface-decision.
    command-catalog waits on command-catalog-decision.
    command-catalog-decision waits on command-count-guard.
    command-count-guard waits on adoption-plan, diagram-command, doctor-to-script, generators-into-maps, related-into-graph and vocabulary-lookup.
    diagram-command waits on command-surface-decision.
    doctor-to-script waits on command-surface-decision.
    generators-into-maps waits on command-surface-decision.
    related-into-graph waits on command-surface-decision.
    vocabulary-lookup waits on command-surface-decision.
    Nothing waits on command-catalog.
    Implemented by pull requests: adoption-plan (#657), command-catalog (#923), command-catalog-decision (#851), command-count-guard (#668), command-surface-decision (#652), diagram-command (#658), doctor-to-script (#655), generators-into-maps (#667), related-into-graph (#661) and vocabulary-lookup (#660).
  }
  step_1["adoption-plan"]
  step_2["command-catalog"]
  step_3["command-catalog-decision"]
  step_4["command-count-guard"]
  step_5["command-surface-decision"]
  step_6["diagram-command"]
  step_7["doctor-to-script"]
  step_8["generators-into-maps"]
  step_9["related-into-graph"]
  step_10["vocabulary-lookup"]
  pr_657["Pull request #35;657"]
  pr_923["Pull request #35;923"]
  pr_851["Pull request #35;851"]
  pr_668["Pull request #35;668"]
  pr_652["Pull request #35;652"]
  pr_658["Pull request #35;658"]
  pr_655["Pull request #35;655"]
  pr_667["Pull request #35;667"]
  pr_661["Pull request #35;661"]
  pr_660["Pull request #35;660"]
  step_5 --> step_1
  step_3 --> step_2
  step_4 --> step_3
  step_1 --> step_4
  step_6 --> step_4
  step_7 --> step_4
  step_8 --> step_4
  step_9 --> step_4
  step_10 --> step_4
  step_5 --> step_6
  step_5 --> step_7
  step_5 --> step_8
  step_5 --> step_9
  step_5 --> step_10
  step_1 -->|implemented by| pr_657
  step_2 -->|implemented by| pr_923
  step_3 -->|implemented by| pr_851
  step_4 -->|implemented by| pr_668
  step_5 -->|implemented by| pr_652
  step_6 -->|implemented by| pr_658
  step_7 -->|implemented by| pr_655
  step_8 -->|implemented by| pr_667
  step_9 -->|implemented by| pr_661
  step_10 -->|implemented by| pr_660
  click pr_657 "https://github.com/Ltilak13/ubiq/pull/657"
  click pr_923 "https://github.com/Ltilak13/ubiq/pull/923"
  click pr_851 "https://github.com/Ltilak13/ubiq/pull/851"
  click pr_668 "https://github.com/Ltilak13/ubiq/pull/668"
  click pr_652 "https://github.com/Ltilak13/ubiq/pull/652"
  click pr_658 "https://github.com/Ltilak13/ubiq/pull/658"
  click pr_655 "https://github.com/Ltilak13/ubiq/pull/655"
  click pr_667 "https://github.com/Ltilak13/ubiq/pull/667"
  click pr_661 "https://github.com/Ltilak13/ubiq/pull/661"
  click pr_660 "https://github.com/Ltilak13/ubiq/pull/660"
```

**Open the records**

- [Pull request #657](https://github.com/Ltilak13/ubiq/pull/657)
- [Pull request #923](https://github.com/Ltilak13/ubiq/pull/923)
- [Pull request #851](https://github.com/Ltilak13/ubiq/pull/851)
- [Pull request #668](https://github.com/Ltilak13/ubiq/pull/668)
- [Pull request #652](https://github.com/Ltilak13/ubiq/pull/652)
- [Pull request #658](https://github.com/Ltilak13/ubiq/pull/658)
- [Pull request #655](https://github.com/Ltilak13/ubiq/pull/655)
- [Pull request #667](https://github.com/Ltilak13/ubiq/pull/667)
- [Pull request #661](https://github.com/Ltilak13/ubiq/pull/661)
- [Pull request #660](https://github.com/Ltilak13/ubiq/pull/660)
<!-- /ubiq:map -->

</details>
