---
term: adding work
ns: part
---

# Adding work

Work in this repository is a record, and its issue is a view that the sync keeps.
Follow [track-work](../../skills/track-work/SKILL.md): pick the record, cite the tests
that prove it before the work starts, and let the sync close the issue when they pass on
`main`. The [GitHub sync](../github-sync.md) reference owns each record kind's behavior.

## Rules of this repository

- Add a criterion to the goal that owns its outcome. Add a goal only when no goal owns
  it, and stay within the [work-in-progress limits](../goals/README.md#limiting-work-in-progress).
- Prove a record with `checks:` or tagged scenarios. A `review` stands in only where no test
  can decide the criterion, and its `untestable` says why
  ([cited tests](../github-sync.md#cited-tests)).
- Renaming a cited test means editing the record that cites it, even in a `done` plan: change
  the id in its `checks:` and don't keep a stale name. `ubiq check` reports E020 with the
  record file and line to edit.
- To edit a cited test and keep its name, add an `edits:` entry to the record that cites it, naming
  the test and why it changed ([cited tests](../github-sync.md#cited-tests)). Don't rename the test to
  change a citation.
- Each record kind's schema in `.ubiq/schemas/` names its fields.
- Propose a decision that needs the owner's judgment in its own pull request, and stack
  the steps that build it on that pull request. The owner's merge accepts it
  ([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).

## Integration pull request

When several plan steps land through one pull request, each of them names it in `pr`.
Keep `issue` on every step that has one: a step with `pr` and no `issue` is tracked
only by the pull request, so its issue never closes
([plan behavior](../github-sync.md#plan-behavior)). Open the pull request first, then
commit each step's `branch`, `pr`, and `checks` together. A pushed head with a step's
`branch` but not its `pr` is `step-pr` drift ([landing checks](../github-sync.md#landing-checks)).
Once the step is proved and its pull requests merged, its branch name may be reused.

To create, retarget, or force-push a stack of pull requests from a cloud session, follow
[stacks in cloud sessions](stacks.md).

## Commands

```sh
ubiq check                                        # schemas, citations (E020), judged records (W014)
python3 -m pytest <cited node ids>                # the proof, locally
python3 scripts/run_sync_scenarios.py results.json
ubiq sync github --dry-run --results results.json # what merging would open or close
```
