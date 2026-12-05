# Checking agent instructions and Spec Kit artifacts

Two small repositories demonstrate the checks behind the [executable-prose goal](../goals/executable-prose-goal.md). Each pair of tools ran on the same working copy after Ubiq initialization. The comparison used Ubiq from the preset PRs, agnix 0.63.0, and the prerequisite script shipped with GitHub Spec Kit's specify-cli 1.4.8.

| Input | Ubiq finding | Other tool's finding |
| --- | --- | --- |
| [Agent configuration](../../tests/fixtures/executable-prose/agent/) | E002 on line 3 of memory.md. The linked memory uses an undefined vocabulary term. | agnix reports CUR-008 on line 3 of editing.mdc. Cursor expects a boolean for alwaysApply. It also reports XP-008 on the Claude import. It does not flag the vocabulary reference. |
| [Spec Kit feature](../../tests/fixtures/executable-prose/spec-kit/) | E006 on line 3 of tasks.md. The spec defines FR-001 and the task cites FR-002. | Spec Kit accepts the prerequisites for the feature. Its script checks the presence of the required artifacts. |
| Same Spec Kit feature after correcting the task ID and removing plan.md | Zero errors. Every remaining explicit reference resolves. | Spec Kit exits 1 with “plan.md not found” and directs the author to run /speckit.plan. |

The [replay test](../../tests/test_executable_prose_comparison.py) copies both inputs, asserts the exact Ubiq errors, and checks the repaired inputs. Adding the missing glossary record clears E002 even while the Cursor setting remains invalid. These observations cover the named commands and fixtures.

## Repeat the comparison

From this checkout in a Bash shell, use a fresh virtual environment with Ubiq installed from source.

```bash
python -m pip install -e . 'agnix==0.63.0' 'specify-cli==1.4.8'
fixtures=$PWD/tests/fixtures/executable-prose
work=$(mktemp -d)
cp -R "$fixtures/agent" "$fixtures/spec-kit" "$work/"
cd "$work/agent"
ubiq init --preset agent-config
ubiq check --json
agnix --format json .
```

The checks above report the seeded errors. Continue in the same shell to exercise the feature prerequisite check.

```bash
cd "$work/spec-kit"
git init -q -b 001-export
mkdir -p .specify
ubiq init --preset spec-kit
export SPECIFY_FEATURE_DIRECTORY="$PWD/specs/001-export"
checker=$(python -c 'import pathlib, specify_cli; print(pathlib.Path(specify_cli.__file__).parent / "core_pack/scripts/bash/check-prerequisites.sh")')
ubiq check --json
bash "$checker" --json --require-spec --require-tasks
sed -i.bak 's/FR-002/FR-001/' "$SPECIFY_FEATURE_DIRECTORY/tasks.md"
mv "$SPECIFY_FEATURE_DIRECTORY/plan.md" "$work/saved-plan.md"
ubiq check --json
bash "$checker" --json --require-spec --require-tasks
```
