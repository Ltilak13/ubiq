"""The pull request that proposes a decision, read from the plan step that tracks the decision.

A decision's `by` says which step tracks it ("for step NAME of plan NAME"). That step's `pr` is the
decision's own pull request. The commit that first set `accept_on_merge: true` is not: a later layer
can set it, or a rebase can move it, and the commit then lands on another layer's pull request.
The decision gate and the acceptance job both call this, so they name the same pull request.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

TRACKED = re.compile(r"\bfor step (\S+) of plan ([^\s,;.]+)")


def step_pull(step: object) -> int | None:
    """The first pull request a plan step names, or None."""
    pr = step.get("pr") if isinstance(step, dict) else None
    number = pr[0] if isinstance(pr, list) and pr else pr
    return number if isinstance(number, int) and not isinstance(number, bool) else None


def proposal_pull(record: Mapping, plans: Mapping[str, Mapping]) -> int | None:
    """The pull request of the step that tracks the decision `record`, or None when none is recorded.

    `plans` maps a plan's name to its frontmatter. The step is the one that `by` names; a record that names
    none is tracked by the step with its own name, when exactly one plan has it."""
    found = TRACKED.search(str(record.get("by") or ""))
    if found:
        step, plan = found.groups()
        return step_pull(((plans.get(plan) or {}).get("steps") or {}).get(step))
    named = {step_pull(steps[record["name"]]) for plan in plans.values()
             if isinstance(steps := plan.get("steps") or {}, dict) and record.get("name") in steps}
    return named.pop() if len(named) == 1 else None
