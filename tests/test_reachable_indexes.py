"""Every decision and plan record can be reached from README.md by relative Markdown links."""
import re
from pathlib import Path

from test_decision_records import repo, text

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")


def reachable(start: Path) -> set[Path]:
    seen, todo = {start}, [start]
    while todo:
        page = todo.pop()
        for target in LINK.findall(page.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("mailto:"):
                continue
            found = (page.parent / target).resolve()
            found = found / "README.md" if found.is_dir() else found
            if found.suffix == ".md" and found.exists() and found not in seen:
                seen.add(found)
                todo.append(found)
    return seen


def test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links():
    seen = reachable(ROOT / "README.md")
    records = [*(ROOT / "docs/decisions").glob("[0-9]*.md"), *(ROOT / "docs/plans").rglob("[a-z]*.md")]
    assert sorted(p.name for p in records if p.resolve() not in seen) == []


def test_the_generated_decision_list_links_each_record_by_a_relative_path(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha")})
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    listed = (tmp_path / "d/README.md").read_text()
    assert "[alpha](0001-alpha.md)" in listed and "[[decision:" not in listed


def test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text("docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n"
                                        "    - {glob: 'plans/[a-z]*.md', kind: plan}\n")
    (tmp_path / "plans").mkdir()
    (tmp_path / "plans/alpha.md").write_text("---\nname: alpha\nstatus: active\nissue: 4\nsteps: {}\n---\n\n# A\n")
    (tmp_path / "plans/README.md").write_text("# Plans\n\n<!-- ubiq-plans:start -->\nold\n<!-- ubiq-plans:end -->\n")
    assert main(["check", "--root", str(tmp_path)]) == 1
    assert "the generated plan list is out of date" in capsys.readouterr().out
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert "| [alpha](alpha.md) | active | #4 |" in (tmp_path / "plans/README.md").read_text()
    assert "the generated plan list" not in (main(["check", "--root", str(tmp_path)]), capsys.readouterr().out)[1]
