"""The plan list is written beside the plans, whatever subfolders hold some of them."""
from ubiq.cli import main

PLAN = "---\nname: {name}\nstatus: {status}\nissue: 4\nsteps: {{}}\n---\n\n# {name}\n"


def test_the_plan_list_stays_in_the_folder_above_every_plan_when_a_done_folder_sorts_first(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text("docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n"
                                        "    - {glob: 'plans/**/[a-z]*.md', kind: plan}\n")
    (tmp_path / "plans/done").mkdir(parents=True)
    (tmp_path / "plans/done/old.md").write_text(PLAN.format(name="old", status="done"))
    (tmp_path / "plans/zeta.md").write_text(PLAN.format(name="zeta", status="active"))
    (tmp_path / "plans/README.md").write_text("# Plans\n\n<!-- ubiq-plans:start -->\nold\n<!-- ubiq-plans:end -->\n")
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    listed = (tmp_path / "plans/README.md").read_text()
    assert "| [old](done/old.md) | done | #4 |" in listed and "| [zeta](zeta.md) | active | #4 |" in listed
    assert not (tmp_path / "plans/done/README.md").exists()
