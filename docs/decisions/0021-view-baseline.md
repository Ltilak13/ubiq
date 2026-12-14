---
name: view-baseline
question: 134
status: accepted
closes: false
decided: 2026-12-14
by: Ltilak13 decided it in a Claude Code session on 2026-12-14 and accepted it by merging the pull request that sets this status
built: true
options: [compare the view with today's frontmatter only, the file at a git revision, one lock file of digests for the repository, a digest of the view's facts in its own marker]
outcome:
  - A view's baseline is the set of facts it showed when ubiq last wrote it or adopted an edit from it. It is kept as a digest, the first 12 hexadecimal digits of the SHA-256 of the sorted facts as compact JSON.
  - A managed block keeps its baseline in its opening marker as `base=<digest>`. Every `--write` that rewrites a block, or adopts an edit from it, sets `base` to the digest of the facts it then shows.
  - The digest covers only the facts that carry back to frontmatter, such as the arrows of a record map. A change of layout, styling, or the prose around a value is not a change of the view.
  - A run compares three digests, the view's facts as written (V), the facts frontmatter generates now (F), and the baseline (B). When V equals F the view is current. When V equals B, frontmatter changed and the run regenerates the view. When F equals B, the view was edited and the run adopts the edit into frontmatter and then regenerates every other view. Otherwise both changed and disagree, so the run stops, names the view and the frontmatter, and writes nothing.
  - A block without `base`, as every block written before this decision is, has no baseline. Frontmatter wins, as it did before, and the next write that rewrites the block adds `base`. A run adds `base` only to the blocks it rewrites, so this decision changes no file by itself.
  - A field link has no marker, so its label takes its baseline from git. The baseline is the label and the field's value in the files committed at `HEAD`, when they agree there. A link whose files are untracked, or outside git, or whose label and value disagree at `HEAD`, has no baseline, so frontmatter wins. Field links in managed README sections follow the same rule. The three-way rule above applies to the label and the value as text.
---

# Keep each view's baseline in its own marker

The [view-sync plan](../plans/view-sync.md) lets a person or a model change a fact in a
generated view and have one run carry it back to frontmatter. A run that sees a view and
its frontmatter disagree has to know which of them changed. Comparing the view with what
frontmatter generates today shows that they differ, not which side was edited. A run
needs a third state, the last one it generated or adopted.

## Options

- **Compare with today's frontmatter only.** This is how `ubiq maps --write` works now.
  Frontmatter always wins, so an edit to a view is overwritten, never adopted. It can't
  tell an edit from staleness, so it can't report a conflict either.
- **The file at a git revision.** A run reads the view and the record at `HEAD` and
  compares. It needs no new data. But a commit that changes the record without
  regenerating the view makes `HEAD` itself inconsistent. Every later run then sees both
  sides changed. A run outside git, or on an untracked file, has no baseline at all.
- **One lock file of digests.** A file such as `.ubiq/views.lock` maps each view to its
  digest. Each change to a view then edits that one shared file, so two pull requests
  that touch different views conflict on it.
- **A digest of the view's facts in its own marker.** The baseline moves with the view.
  A commit can't separate them, and two pull requests conflict only where they would
  already conflict on the view itself.

The marker digest is the outcome. A digest of facts rather than text keeps the rule about
facts. Rewording or moving lines inside a block changes no fact, so no edit is adopted
and no conflict is reported.

## The rule

| V (view) | F (frontmatter) | Verdict | A run with `--write` |
| --- | --- | --- | --- |
| equals F | equals V | current | changes nothing |
| equals B | differs from B | frontmatter changed | regenerates the view |
| differs from B | equals B | view edited | adopts the edit, then regenerates every view |
| differs from B | differs from B and from V | conflict | names both locations, writes nothing, exits non-zero |

A block without `base` has no B. A run treats such a block as "frontmatter changed"
whenever V differs from F, which matches how ubiq behaved before this decision.

## Consequences

- `ubiq maps --write` sets `base` on each block it rewrites. `ubiq check` reports W016
  for a block whose `base` differs from the facts its records generate.
- The [writing commands](../spec.md#writing-commands) rule applies unchanged. A dry run
  prints the diff, marker included, and a second `--write` changes nothing.
- Step `diagram-edits` reads V back from a record map's Mermaid arrows.

## Views without a marker

A field link such as `[15](#pct)` sits inside a sentence. A digest beside every link would
crowd the prose it lives in, so a field link takes its baseline from the last commit
instead. `ubiq check` reports E013 when a label differs from its field, so a commit that
passed the check has each label equal to its value. That shared text is the baseline:

- When the label changed since `HEAD` and the value did not, the run adopts the label
  into the field, typed through the record's schema, and rewrites every other label
  that shows the field.
- When the value changed and the label did not, the run rewrites the label.
- When both changed and disagree, or two labels of one field changed to different
  text, the run names them and writes nothing.

The weakness of the git option, a commit that leaves label and value disagreeing,
can't arise on a branch that passes `ubiq check`. Where it does arise, the link has no
baseline and frontmatter wins, as it did before.
