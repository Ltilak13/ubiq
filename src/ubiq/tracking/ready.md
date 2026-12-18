---
symbols:
  ready_work:
    id: symbol:ubiq.tracking.ready.ready_work
    feature: github-sync
    term: ready work
    unreferenced: cmd_next prints it, and its tests run it through `ubiq next`.
    scenarios: [tests/test_ready_work.py::test_ready_steps_are_open_steps_whose_requires_are_all_proved]
    params:
      type: object
      additionalProperties: false
      properties:
        plans: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
        open_pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Sequence[Pull] | None", "x-python-default": "None"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
        closed_pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Sequence[Pull] | None", "x-python-default": "None"}
      required: ["plans"]
    result: {"type": "array", "x-python-type": "list[dict[str, Any]]"}
    errors: false
  cmd_next:
    id: symbol:ubiq.tracking.ready.cmd_next
    feature: github-sync
    term: cmd next
    scenarios: [tests/test_ready_work.py::test_an_open_pull_request_covers_a_step_through_its_pr_or_its_branch]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
      required: ["args"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: false
---

# ready.py

## `ready_work`

The plan steps that can start now, with the pull requests that cover them and the steps whose work already landed. A ready step is `ready` only when both the open and the closed pull requests were read, and `unverified` otherwise.

## `cmd_next`

Print the ready work, as text or JSON, and name what it could not read. When the pull requests were not read, each ready step has `status` `unverified` instead of `ready`, in the JSON and as `unverified, not known free` in the text, so a reader of the output never takes it for a free step. The command still exits 0: a report that marks its own gap is a result, and exit 2 stays for a run that could not report.
