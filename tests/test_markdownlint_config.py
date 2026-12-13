"""Markdownlint runs in CI and in the agent edit hooks, and each relaxed rule says why (human-agent-readability AC8).

The tests name the `markdownlint-cli2` command, not how it is installed, so CI can run it
through npx or through pre-commit.
"""

import fnmatch
import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".markdownlint-cli2.jsonc"
HOOK = ROOT / ".codex/hooks/markdownlint.sh"
KEY = re.compile(r'^\s*"([^"]+)"\s*:')
# Inline comments that turn rules off or reconfigure them; capture and restore only scope them.
INLINE = re.compile(r"<!--\s*markdownlint-(disable|disable-line|disable-next-line|disable-file|configure-file)\b")
COMMENT = re.compile(r"<!--(.*?)-->")
# A comment that is one token, or that starts with a `name:` prefix, is a directive to a tool
# (`<!-- ubiq:graph -->`, `<!-- ubiq-plan: demo first -->`, `<!-- prettier-ignore -->`), not a reason.
DIRECTIVE = re.compile(r"\s*(/?ubiq[\w.-]*:|prettier-|\S+\s*$)")
FENCE = re.compile(r"\s*(`{3,}|~{3,})")


def _outside_fences(lines: list[str]) -> list[bool]:
    """For each line, whether it is Markdown text rather than part of a fenced code block."""
    outside, fence = [], ""
    for line in lines:
        mark = FENCE.match(line)
        if not fence:
            outside.append(not mark)
            fence = mark.group(1) if mark else ""
        else:
            outside.append(False)
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) \
                    and not line[mark.end():].strip():
                fence = ""
    return outside


def _is_reason(comment: str) -> bool:
    return bool(comment.strip()) and "markdownlint-" not in comment and not DIRECTIVE.match(comment)


def _code(line: str) -> tuple[str, str]:
    """Split a JSONC line into its code and its `//` comment, ignoring `//` inside strings."""
    quoted = False
    i = 0
    while i < len(line):
        c = line[i]
        if quoted and c == "\\":
            i += 2
            continue
        if c == '"':
            quoted = not quoted
        elif not quoted and line.startswith("//", i):
            return line[:i], line[i + 2:].strip()
        i += 1
    return line, ""


def _parse(text: str) -> dict:
    return json.loads("\n".join(code for code, _ in map(_code, text.splitlines())))


def relaxed_settings(config: dict) -> list[str]:
    """Each setting that turns a rule off or changes it, in `config` and in each override.

    A key of a markdownlint `config` object is a rule name, an alias such as `no-inline-html`,
    a tag, `default`, or `extends`. Only `"default": true` and a setting of `true` keep the
    rules as markdownlint ships them; `$schema` sets nothing.
    """
    blocks = [config.get("config", {})] + [o.get("config", {}) for o in config.get("overrides", [])]
    return [key for block in blocks for key, value in block.items() if key != "$schema" and value is not True]


def unexplained_rules(text: str) -> list[str]:
    """Relaxed settings in a markdownlint-cli2 JSONC config with no comment on their line or the line above."""
    relaxed = relaxed_settings(_parse(text))
    lines = [_code(line) for line in text.splitlines()]
    seen, found = [], []
    for i, (code, comment) in enumerate(lines):
        key = KEY.match(code)
        if not key or key.group(1) not in relaxed:
            continue
        seen.append(key.group(1))
        above = lines[i - 1] if i else ("", "")
        if not comment and not (above[0].strip() == "" and above[1]):
            found.append(key.group(1))
    # Every setting the parsed configuration relaxes is one the line scan saw.
    assert sorted(seen) == sorted(relaxed), (seen, relaxed)
    return found


def unexplained_inline_disables(path: str, text: str) -> list[str]:
    """`path:line` of each inline markdownlint disable with no reason.

    The reason is another HTML comment in prose, on the same line or on the line above; a tool
    directive such as `<!-- ubiq:graph -->` is not one. Lines in fenced code blocks are examples,
    not disables, and are skipped.
    """
    lines = text.splitlines()
    outside = _outside_fences(lines)
    found = []
    for i, line in enumerate(lines):
        if not outside[i] or not INLINE.search(line):
            continue
        nearby = COMMENT.findall(line) + (COMMENT.findall(lines[i - 1]) if i and outside[i - 1] else [])
        if not any(_is_reason(c) for c in nearby):
            found.append(f"{path}:{i + 1}")
    return found


@pytest.mark.repo
def test_every_relaxed_markdownlint_rule_states_its_reason():
    text = CONFIG.read_text()
    assert relaxed_settings(_parse(text)), "the configuration relaxes no rule, so this test checks nothing"
    assert unexplained_rules(text) == []
    config = _parse(text)
    tracked = subprocess.run(["git", "ls-files", "-z", "--", "*.md"], cwd=ROOT, check=True, capture_output=True,
                             text=True, env=_env(os.environ["PATH"])).stdout.split("\0")
    linted = [p for p in tracked if p and not any(fnmatch.fnmatch(p, g) for g in config["ignores"])]
    assert len(linted) > 100, "git listed too few Markdown files to check"
    assert [f for p in linted for f in unexplained_inline_disables(p, (ROOT / p).read_text())] == []


@pytest.mark.parametrize("setting", ['"MD033": false', '"no-inline-html": false', '"default": false',
                                     '"MD013": { "line_length": 200 }', '"extends": "base.jsonc"'])
def test_a_relaxed_rule_without_a_reason_is_reported(setting):
    name = setting.split('"')[1]
    text = ('{\n  "config": {\n    // MD041: no title\n    "MD041": false,\n'
            f'    {setting}\n  }},\n  "globs": ["**/*.md"],\n  "overrides": [{{"filter": ["a.md"], "config": {{\n'
            '    "MD018": false // a wrapped line starts with #1\n  }}]\n}\n')
    assert unexplained_rules(text) == [name]


def test_a_rule_set_to_its_default_needs_no_reason():
    assert unexplained_rules('{\n  "config": {\n    "default": true,\n    "MD001": true\n  }\n}\n') == []


@pytest.mark.parametrize("text, found", [
    ("# T\n\n<!-- markdownlint-disable MD033 -->\n<b>x</b>\n", ["a.md:3"]),
    ("# T\n\n<b>x</b> <!-- markdownlint-disable-line no-inline-html -->\n", ["a.md:3"]),
    ("<!-- markdownlint-disable-file -->\n# T\n", ["a.md:1"]),
    ("# T\n\n<!-- a badge needs an image tag -->\n<!-- markdownlint-disable-next-line MD033 -->\n<b>x</b>\n", []),
    ("# T\n\n<b>x</b> <!-- markdownlint-disable-line MD033 --> <!-- the badge needs a tag -->\n", []),
    ("# T\n\n<!-- markdownlint-capture -->\n<!-- markdownlint-restore -->\n", []),
    ("# T\n\n<!-- ubiq:graph -->\n<!-- markdownlint-disable-next-line MD033 -->\n<b>x</b>\n", ["a.md:4"]),
    ("# T\n\n<b>x</b> <!-- markdownlint-disable-line MD033 --> <!-- ubiq-plan: demo first -->\n", ["a.md:3"]),
    ("# T\n\n<b>x</b> <!-- markdownlint-disable-line MD033 --> <!-- prettier-ignore -->\n", ["a.md:3"]),
    ("# T\n\n```md\n<!-- markdownlint-disable MD033 -->\n```\n", []),
    ("# T\n\n<!-- Reason: the badge needs an image tag -->\n<!-- markdownlint-disable-next-line MD033 -->\n", []),
    ("- item\n\n    ```md\n    <!-- markdownlint-disable MD033 -->\n    ```\n", []),
    ("# T\n\n~~~~\n```\n<!-- markdownlint-disable MD033 -->\n~~~~\n<!-- markdownlint-disable-file -->\n", ["a.md:7"]),
])
def test_an_inline_disable_needs_a_reason_in_a_comment_beside_it(text, found):
    assert unexplained_inline_disables("a.md", text) == found


def _commands(job: dict) -> str:
    return "\n".join(step.get("run", "") for step in job.get("steps", []))


def _lints_every_markdown_file(command: str) -> bool:
    """Whether a CI command that runs markdownlint-cli2 lints every Markdown file in the repository.

    Run directly without --no-globs or file arguments, it lints the configured globs. Run through
    `pre-commit run --all-files`, pre-commit passes every tracked Markdown file to the hook, so the
    hook's own args (such as --no-globs) only stop it adding the globs.
    """
    if "pre-commit run" in command:
        hooks = [h for repo in yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())["repos"]
                 for h in repo["hooks"] if h["id"] == "markdownlint-cli2"]
        return "--all-files" in command and len(hooks) == 1 and hooks[0].get("pass_filenames", True) is not False
    return "--no-globs" not in command and _parse(CONFIG.read_text())["globs"] == ["**/*.md"]


@pytest.mark.parametrize("job, fails", [
    ({"steps": [{"run": "npx --yes markdownlint-cli2"}]}, True),
    ({"steps": [{"run": "npx --yes markdownlint-cli2 || true"}]}, False),
    ({"steps": [{"run": "npx --yes markdownlint-cli2 || echo lint failed"}]}, False),
    ({"steps": [{"run": "test -f .markdownlint-cli2.jsonc || exit 1\nnpx --yes markdownlint-cli2"}]}, True),
    ({"steps": [{"run": "set +e\nnpx --yes markdownlint-cli2\nexit 0"}]}, False),
    ({"steps": [{"run": "npx --yes markdownlint-cli2", "continue-on-error": True}]}, False),
    ({"continue-on-error": True, "steps": [{"run": "npx --yes markdownlint-cli2"}]}, False),
    ({"continue-on-error": "${{ matrix.experimental }}", "steps": [{"run": "npx --yes markdownlint-cli2"}]}, False),
])
def test_a_lint_step_that_cannot_fail_its_job_is_reported(job, fails):
    assert _lint_failure_fails_the_job(job) is fails


def _lint_failure_fails_the_job(job: dict) -> bool:
    """Whether a markdownlint finding fails the CI job: no `||` swallows the lint command's exit
    status, and neither the job nor the lint step sets `continue-on-error`."""
    steps = [step for step in job.get("steps", []) if "markdownlint-cli2" in step.get("run", "")]
    return (job.get("continue-on-error", False) is False
            and all(step.get("continue-on-error", False) is False and "set +e" not in step["run"]
                and not any("||" in line for line in step["run"].splitlines() if re.search(r"markdownlint-cli2(?![.\w])", line))
                for step in steps))


@pytest.mark.repo
def test_ci_lints_all_markdown_on_main_and_at_the_top_of_each_pull_request_stack():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert {"push", "pull_request"} <= set(triggers)
    linting = [job for job in workflow["jobs"].values() if "markdownlint-cli2" in _commands(job)]
    assert linting, "no CI job runs markdownlint-cli2"
    assert all(_lints_every_markdown_file(_commands(job)) for job in linting)
    assert all(_lint_failure_fails_the_job(job) for job in linting)
    # The job runs only at the top of a pull request stack, whose branch holds every lower layer,
    # and on every push to main: the stack gate counts a pull request as lower only when another
    # open pull request targets its head branch.
    for job in linting:
        assert job.get("needs") == "stack" and job.get("if") == "needs.stack.outputs.top == 'true'", job
    assert workflow["jobs"]["stack"]["uses"] == "./.github/workflows/stack-top.yml"
    gate = (ROOT / ".github/workflows/stack-top.yml").read_text()
    assert 'if [ "$GITHUB_EVENT_NAME" = pull_request ]' in gate
    assert 'gh pr list --base "$HEAD_REF" --state open' in gate
    assert 'if [ "$above" = 0 ]; then top=true; else top=false; fi' in gate


@pytest.mark.repo
@pytest.mark.parametrize("settings, matcher", [(".claude/settings.json", "Edit"), (".codex/hooks.json", "apply_patch")])
def test_the_agent_edit_hooks_run_the_markdownlint_hook(settings, matcher):
    hooks = json.loads((ROOT / settings).read_text())["hooks"]["PostToolUse"]
    commands = [h["command"] for entry in hooks if matcher in entry["matcher"].split("|") for h in entry["hooks"]]
    assert any(command.endswith(('/.codex/hooks/markdownlint.sh"', "/.codex/hooks/markdownlint.sh"))
               for command in commands), commands


def _env(path: str) -> dict[str, str]:
    """The test's environment without GIT_* variables or the user's and system git config, so git
    acts on the fixture repository only. Git reads $XDG_CONFIG_HOME/git/ignore even without a global
    config, so the excludes file is set to nothing too: a user ignore of *.md must not hide notes.md."""
    return {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "PATH": path,
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile", "GIT_CONFIG_VALUE_0": os.devnull}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                    "-c", "core.hooksPath=/dev/null", *args], cwd=repo, check=True, capture_output=True,
                   env=_env(os.environ["PATH"]))


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "init")
    shutil.copy(HOOK, tmp_path / "hook.sh")
    (tmp_path / "notes.md").write_text("# Notes\n")
    return tmp_path


def _run_hook(repo: Path, lint_status: int | None,
              output: str = "MD001 stub finding") -> tuple[subprocess.CompletedProcess, str]:
    """Run the hook with a stub `.venv/bin/pre-commit` that exits `lint_status`, or with none.

    A markdownlint-cli2 on PATH records `unpinned` if the hook calls it instead of the pinned hook."""
    bin_dir = repo / "bin"
    bin_dir.mkdir(exist_ok=True)
    for tool in ("bash", "git", "cat", "env"):
        if not (bin_dir / tool).exists():
            (bin_dir / tool).symlink_to(shutil.which(tool))
    unpinned = bin_dir / "markdownlint-cli2"
    unpinned.write_text(f'#!/usr/bin/env bash\necho unpinned > "{repo}/args"\n')
    unpinned.chmod(unpinned.stat().st_mode | stat.S_IEXEC)
    stub = repo / ".venv/bin/pre-commit"
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.unlink(missing_ok=True)
    if lint_status is not None:
        stub.write_text(f'#!/usr/bin/env bash\necho "$@" > "{repo}/args"\nprintf \'%s\\n\' "{output}"\n'
                        f"exit {lint_status}\n")
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    (repo / "args").unlink(missing_ok=True)
    result = subprocess.run([str(bin_dir / "bash"), str(repo / "hook.sh")], cwd=repo, input="{}", text=True,
                            capture_output=True, env=_env(str(bin_dir)), check=False)
    args = repo / "args"
    return result, args.read_text() if args.exists() else ""


needs_tools = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("git") is None,
                                 reason="needs bash and git")


@needs_tools
def test_the_hook_lints_changed_markdown_through_the_pinned_pre_commit_hook_and_blocks_on_a_finding(tmp_path):
    repo = _repo(tmp_path)
    result, args = _run_hook(repo, 1)
    assert result.returncode == 2 and "MD001 stub finding" in result.stderr
    assert args.split() == ["run", "markdownlint-cli2", "--files", "notes.md"]

    result, _ = _run_hook(repo, 0)
    assert result.returncode == 0


@needs_tools
def test_the_hook_says_how_to_set_up_when_pre_commit_is_not_installed_and_lets_the_edit_stand(tmp_path):
    result, args = _run_hook(_repo(tmp_path), None)
    assert result.returncode == 0 and args == ""
    assert "not linted" in result.stderr and "scripts/dev-env.sh" in result.stderr


@needs_tools
def test_the_hook_lets_the_edit_stand_when_pre_commit_itself_fails(tmp_path):
    # pre-commit exits 1 when a hook fails and 3 on its own error, such as a failed linter install.
    result, _ = _run_hook(_repo(tmp_path), 3)
    assert result.returncode == 0
    assert "MD001 stub finding" in result.stderr and "not linted" in result.stderr


@needs_tools
def test_the_hook_does_not_ask_for_markdown_fixes_when_markdownlint_itself_fails(tmp_path):
    # markdownlint-cli2 exits 2 on its own failure, such as an unreadable config; pre-commit still exits 1.
    result, _ = _run_hook(_repo(tmp_path), 1, "Error: bad config\n- exit code: 2")
    assert result.returncode == 0
    assert "bad config" in result.stderr and "not linted" in result.stderr and "Fix these" not in result.stderr


@needs_tools
def test_the_hook_test_ignores_the_user_git_config(tmp_path, monkeypatch):
    xdg = tmp_path / "xdg"
    (xdg / "git").mkdir(parents=True)
    (xdg / "git/ignore").write_text("*.md\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    repo = tmp_path / "repo"
    repo.mkdir()
    _, args = _run_hook(_repo(repo), 1)
    assert "notes.md" in args


@needs_tools
def test_the_hook_says_nothing_when_no_markdown_changed(tmp_path):
    repo = _repo(tmp_path)
    (repo / "notes.md").unlink()
    (repo / "tool.py").write_text("x = 1\n")
    for lint_status in (None, 1):
        result, args = _run_hook(repo, lint_status)
        assert (result.returncode, result.stderr, args) == (0, "", "")
