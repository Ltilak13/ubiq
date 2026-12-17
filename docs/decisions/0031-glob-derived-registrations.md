---
name: glob-derived-registrations
question: 291
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-17
by: "an agent proposed it for step decision-0031 of plan quick-adoption, at the owner's request of 2026-12-17"
built: false
options: [keep the catalog, exclusion, and install lists by hand, derive each list from a glob and keep hand-written entries for exceptions, derive each list from a glob and drop the hand-written entries]
outcome:
  - "A catalog names its `items` by a glob as well as by a list. A catalog with a glob lists every file the glob matches, and a hand-written entry adds a file outside the glob. A glob that matches no file is an error, so a mistyped glob cannot empty the catalog without a report."
  - "A coverage exclusion in a schema names a `glob` as well as a `source`, with one `reason` for every file the glob matches. The glob excludes only a file that no typed record represents: a typed record under the glob stays covered, and wins over the glob. A `source` entry stays for one file that no glob describes, and a hand `source` entry that names a typed record's source stays a conflict."
  - "A test or script that names the bundled skills reads them from the same glob of `skills/*/SKILL.md`, not from a list typed again. The test that remains compares the glob with what the package ships."
  - "A catalog that keeps its list keeps E006 for an entry that names no file and E007 for a covered file that no entry lists. A catalog that takes a glob has no E007, because every matched file is listed by definition. The cross-check against an independent list is the cost, and it is accepted for a catalog whose entries the path already says."
  - "Hand-written entries stay for exceptions: a file that a glob cannot describe, and a reason that is not true of every file the glob matches. Ubiq reports a hand-written entry that the glob already covers, so an exception does not turn into a second list."
---

# Derive a registration from a glob, and declare only the exceptions

Adding one skill to this repository needs four files today. The skill file is one. The
others are `.ubiq/catalogs/skills.json`, the coverage exclusions in
`.ubiq/schemas/goal-governance.yaml`, and the hardcoded list in
`tests/test_skill_install.py`. Each restates a fact the path already carries: this file
is a skill. The [quick adoption goal](../goals/quick-adoption-goal.md) asks that a new
file of a registered kind need no list edit (AC1), and that adding a skill touch at most
two files.

`question` is #291, the issue of that criterion. `closes` is false: this decision settles
how the lists derive, not the whole criterion.

## What a list is for

A hand-kept catalog does one thing a glob cannot: it is an inventory that the files do not
write. A file that disappears, or a file that was never listed, shows up as E006 or E007
because two independent sources disagree. A catalog derived from the same glob that
selects the files cannot disagree with them.

That check is worth its cost where the list guards a fact the path does not carry, such as
a workflow that must be described or a file that must not ship. It is not worth its cost
where the list repeats the path. A skill is `skills/NAME/SKILL.md` by rule, so a list of
skills only repeats the directory listing, and every added skill pays for it.

## Options

Keeping the lists by hand leaves AC1 unreachable: a skill touches four files at best. It
keeps the independent check everywhere, including where it checks nothing.

Deriving each list and dropping the hand-written entries reaches the budget, but a file
that needs an exception, such as a shared procedure that is not a policy, has nowhere to
say so. The exclusion `reason` exists because a reason is a fact a path cannot carry.

Deriving each list and keeping hand-written entries for exceptions reaches the budget and
keeps the reasons. The rule is the same in each place: the glob is the default, and an
entry is an exception that says why. A glob that matches nothing is reported, and so is an
entry that repeats the glob, so the exceptions stay few.

## What it leaves open

Whether a skill's overlay, with its `routes:` and `readme:`, may default from the skill's
frontmatter is a separate question about what those fields mean. This decision does not
answer it. The plan [quick-adoption](../plans/quick-adoption.md) carries that step, and
it needs the owner's review of the field's meaning before it lands.
